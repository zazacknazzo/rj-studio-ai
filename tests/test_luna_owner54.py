"""Disposable Postgres + local signed Worker. Network limited to loopback by salon."""

import json
import os
from time import time
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from fastapi.testclient import TestClient
from test_luna_channel52 import ask
from test_pg_pilot import A, B, drain, post
from test_pg_pilot import salon as pilot_salon

from rj_studio_ai.livia_pg import (
    app,
    maintenance,
    owner_control,
    owner_session,
    owner_workspace,
    pilot,
    recovery,
)

salon = pilot_salon
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


def release(lab):
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()


def window(lab, **changes):
    now = int(time() * 1000)
    limits = dict(
        id=uuid4().hex, until_ms=now + 300000, max_calls=10, max_submissions=5, max_microbrl=1044480
    )
    proof = dict(
        audience_scope=lab.digest,
        persona=lab.state.store.settings.owner_persona,
        price_reviewed_ms=now - 1000,
        owner_session=limits | changes,
    )
    lab.confirmation.write_text(json.dumps(proof))
    lab.confirmation.chmod(0o600)


def setup(lab, tmp_path, monkeypatch):
    from test_luna_channel52 import configure

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab.original = lab.state.store.pg.gate.store
    lab.scope = lab.state.journal.scope
    # Legacy activation cannot be reused while the owner binding is present.
    store = lab.state.store
    request = lab.config.with_name("audience.next")
    request.write_text(
        json.dumps(
            dict(
                audience_epoch=1,
                supervised_pilot=True,
                general_inbound=False,
                ycloud_participants=[A],
            )
        )
    )
    request.chmod(0o600)
    candidate, data = maintenance.prepare(lab.config)
    revision = pilot.transition(store, candidate)
    release(lab)
    lab.config.write_text(json.dumps(data))
    lab.boot()
    lab.digest = revision["digest"]
    proof = lab.proof.parent / lab.digest
    channels = lab.config.parent.parent
    owner_control.run("pin", channels, proof.parent, verified=True)
    assert (proof.parent / "OWNER_PARTICIPANT").read_text() == pilot.participant(lab.scope, A)
    owner_control.run("approve-list", channels, proof.parent, verified=True)
    lab.confirmation = proof.with_name(proof.name + ".owner.json")
    monkeypatch.setattr(owner_session, "APPROVALS", proof.parent)
    owner = tmp_path / "owner"
    key = lab.config.parent.name
    owner_workspace.setup(owner, key, 30)
    lab.private = app.create_app(owner, channels=lab.config.parent.parent)
    lab.stack.enter_context(TestClient(lab.private, base_url=app.ORIGIN))
    lab.company = lab.private.state.pumps[key].store
    lab.original_digest = lab.state.journal.db_digest
    owner_workspace.transfer(lab.state.store, lab.config, lab.company)
    release(lab)
    from rj_studio_ai.livia_pg.__main__ import panel_folder

    with pytest.raises(ValueError):
        panel_folder(tmp_path, channels, False)
    assert panel_folder(tmp_path, channels, True) == owner
    lab.boot(lab.company)
    assert lab.state.journal.paused and lab.state.journal.scope == lab.scope
    assert lab.ops.post("/ops/activate").status_code == 409
    owner_control.run(
        "window",
        channels,
        proof.parent,
        verified=True,
        minutes=5,
        calls=10,
        sends=5,
        microbrl=1044480,
        clock=lambda: int(time() * 1000) - 1000,
    )
    assert lab.ops.post("/ops/activate").status_code == 200
    configure(lab, publish=False)
    return lab


def test_bound_owner(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch)
    assert post(lab, B, "other", "Consegue marcar?") == 204
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM care_tasks").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM agenda_records WHERE kind='staff'").fetchone() == (
            2,
        )
    ask(lab, "Bom dia!", "Bom dia! Como posso ajudar?")
    assert len(lab.calls) == 2 and len(lab.sent) == 1
    status = lab.state.store.witness.command("status")
    assert status["owner_usage"]["calls"] == 2 and status["owner_usage"]["submissions"] == 1
    assert lab.ops.post("/ops/pause").status_code == 200
    assert post(lab, A, "paused", "Pausa") == 204
    assert lab.ops.post("/ops/resume").status_code == 409
    window(lab)
    assert lab.ops.post("/ops/resume").status_code == 200
    assert post(lab, A, "paused", "Pausa") == 204
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM messages WHERE direction='inbound'").fetchone() == (
            1,
        )


def test_revocation_time_and_intervention(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch)
    store = lab.state.store
    j = lab.state.journal
    w = store.owner_window
    assert not pilot.valid(store.settings.model_copy(update={"general_inbound": True}))
    assert not pilot.valid(store.settings.model_copy(update={"ycloud_participants": [A, B]}))
    assert not pilot.valid(store.settings.model_copy(update={"ycloud_participants": [B]}))
    assert post(lab, A, "stale", "Oi", sendTime="2026-12-01T10:00:00Z") == 204
    assert post(lab, A, "out-1", "Oi", "message.updated") == 503
    assert post(lab, A, "wait", "Oi") == 204
    with monkeypatch.context() as clock:
        clock.setattr(owner_session, "monotonic", lambda: w.deadline)
        assert not store.active()
        lab.state.continuity.tick()
    assert not store.active() and j.paused and not store.witness.command("status")["active"]
    drain(lab, 1)
    assert not lab.sent and not lab.calls
    window(lab)
    assert lab.ops.post("/ops/activate").status_code == 200
    assert post(lab, A, "phone", "Eu respondo", "smb.message.echoes") == 204
    assert j.paused and not store.active()
    assert post(lab, A, "stop", "PARE") == 204
    assert j.revoked and not store.witness.command("status")["active"]
    window(lab)
    assert lab.ops.post("/ops/activate").status_code == 409
    drain(lab, 1)
    assert not lab.sent and not lab.calls


def test_reset_and_return(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch)
    ask(lab, "Olá", "Como posso ajudar?")
    assert post(lab, A, "out-1", "Como posso ajudar?", "message.updated") == 204
    assert lab.ops.post("/ops/pause").status_code == 200
    first = lab.state.store.settings.owner_persona
    owner_workspace.transfer(lab.state.store, lab.config, lab.company)
    release(lab)
    lab.boot(lab.company)
    store = lab.state.store
    j = lab.state.journal
    assert j.paused and j.calls == 2 and j.owner_persona != first
    assert recovery.reconciled(store, store.witness.command("status"), activating=True)
    assert lab.ops.post("/ops/activate").status_code == 409
    window(lab)
    assert lab.ops.post("/ops/activate").status_code == 200
    _, identity, _ = next(iter(lab.events))
    assert post(lab, A, identity, "Outro conteúdo") == 204
    with store._connect() as db:
        for table in (
            "conversations",
            "messages",
            "crm_contacts",
            "care_tasks",
            "outbound_deliveries",
        ):
            assert db.execute("SELECT count(*) FROM " + table).fetchone() == (0,)
    assert lab.ops.post("/ops/pause").status_code == 200
    owner_workspace.transfer(store, lab.config, lab.original, returning=True)
    release(lab)
    lab.boot()
    store = lab.state.store
    j = lab.state.journal
    assert j.paused and j.calls == 2 and j.owner_persona is None
    assert j.db_digest == lab.original_digest
    assert recovery.reconciled(store, store.witness.command("status"), activating=True)


def test_budget_and_boot(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch)
    store = lab.state.store
    owner_control.run("stop", lab.config.parent.parent, lab.confirmation.parent)
    assert not store.active()
    assert not store.witness.command("status")["active"]
    lab.state.continuity.tick()
    assert lab.state.journal.paused
    window(lab, max_microbrl=1)
    assert lab.ops.post("/ops/activate").status_code == 409
    window(lab, max_calls=2)
    assert lab.ops.post("/ops/activate").status_code == 200
    ask(lab, "Olá", "Como posso ajudar?")
    assert post(lab, A, "one", "Bom dia") == 204
    drain(lab, 1)
    assert len(lab.calls) == 2 and len(lab.sent) == 1
    release(lab)
    lab.boot(lab.company)
    assert lab.state.journal.paused and not lab.state.store.active()
    assert post(lab, A, "after", "Teste") == 204
    drain(lab, 1)
    assert len(lab.calls) == 2 and len(lab.sent) == 1
    assert lab.ops.post("/ops/activate").status_code == 409
    assert lab.ops.post("/ops/pause").status_code == 200


def test_stop_in_flight(salon, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    lab = setup(salon, tmp_path, monkeypatch)
    started, release_io = Event(), Event()
    infer = lab.model.infer

    def blocked(*args, **kwargs):
        started.set()
        assert release_io.wait(10)
        return infer(*args, **kwargs)

    lab.answers = [
        (
            "reading52",
            dict(refs=["customer"], events=[], message="Olá!", shown=[], groups=[], agenda=None),
        )
    ]
    monkeypatch.setattr(lab.model, "infer", blocked)
    assert post(lab, A, "one", "Oi") == 204
    with ThreadPoolExecutor(2) as workers:
        work = workers.submit(drain, lab, 1)
        try:
            assert started.wait(10)
            assert workers.submit(post, lab, A, "interrupt", "PARE").result(5) == 204
            assert lab.state.journal.paused
        finally:
            release_io.set()
        work.result(15)
    assert len(lab.calls) == 1 and not lab.sent
    assert not lab.state.store.witness.command("status")["active"]
