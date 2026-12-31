"""Disposable Postgres + local signed Worker. Network limited to loopback by salon."""

import json
import os
from time import time
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from fastapi.testclient import TestClient
from test_luna_channel52 import ask
from test_luna_team54 import sessions as staff_clients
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
clients = staff_clients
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


def setup(lab, tmp_path, monkeypatch, *, operator_replies=False, max_calls=10):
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
    lab.operator = lab.stack.enter_context(
        TestClient(lab.private, base_url=app.ORIGIN, headers={"Origin": app.ORIGIN})
    )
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
        operator_replies=operator_replies,
        minutes=5,
        calls=max_calls,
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
    assert post(lab, A, "group", "Amanhã?", groupId="synthetic") == 204
    assert post(lab, A, "voice", "ignored", type="audio") == 204
    assert post(lab, A, "picture", "ignored", type="image") == 204
    assert post(lab, A, "wrong", "Oi", to=B) == 204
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


def test_text_memory_and_paused_inspection(salon, tmp_path, monkeypatch, capsys):
    import sys
    from types import SimpleNamespace

    from inbox_lab import login
    from test_crm52 import change
    from test_memory_pg import visit

    from rj_studio_ai.livia_pg import embeddings, memory

    lab = setup(salon, tmp_path, monkeypatch)
    monkeypatch.setattr(embeddings, "encode", lambda query: None)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())
    ask(
        lab,
        "Adoro goiaba",
        "Que cor linda!",
        events=[change("preference", field="tom", value="goiaba")],
    )
    with lab.state.store._connect() as db:
        (person,) = db.execute("SELECT customer FROM crm_turns").fetchone()
        memory.seed(db, person, "Festa", "Esmalte pêssego", visit=visit(db, person, "Manicure"))
        memory.seed(
            db, person, "Festa", "Segredo", visit=visit(db, person, "Manicure"), allowed=False
        )
    calls = ask(lab, "Qual foi a cor da festa?", "Usei esmalte pêssego.")
    context = json.loads(calls[0]["input"][0]["content"])["care_context"]
    assert "goiaba" in str(context) and "Esmalte pêssego" in str(context)
    assert "Segredo" not in str(calls) and "ANOTAÇÃO RESTRITA" not in str(calls)
    assert lab.operator.get("/api/memory/" + person).status_code == 200
    assert lab.operator.get("/api/agenda").status_code == 200
    assert lab.ops.post("/ops/pause").status_code == 200
    release(lab)
    lab.operator.__exit__(None, None, None)
    # Boot the actual maintenance entry point with no HTTP service or pump running.
    original = app.create_app

    def build(*args, **kwargs):
        local = original(*args, **kwargs)
        for pump in local.state.pumps.values():
            assert not pump.store.running
            lab.stack.callback(pump.store.close)
        return local

    monkeypatch.setattr(maintenance, "cluster", SimpleNamespace(ROOT=tmp_path))
    monkeypatch.setattr(app, "create_app", build)
    monkeypatch.setattr(sys, "argv", ["maintenance", "inspect"])
    maintenance.main()
    assert "Reconciled True" in capsys.readouterr().out


def test_stopped_maintenance_does_not_enable_or_boot(salon, tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    lab = setup(salon, tmp_path, monkeypatch)
    j = lab.state.journal
    witness = lab.state.store.witness
    with pytest.raises(BlockingIOError):
        maintenance.disable_continuity(lab.config)
    assert lab.ops.post("/ops/pause").status_code == 200
    j.set_continuity(enabled=True, desired=True)
    j.refresh()
    assert j.paused and j.continuity_enabled and j.continuity_desired
    before = list(j.entries)
    revision = j.control_revision
    status = witness.command("status")
    release(lab)
    monkeypatch.setattr(maintenance, "cluster", SimpleNamespace(ROOT=tmp_path))
    monkeypatch.setattr(app, "create_app", lambda *a, **k: pytest.fail("opened panel"))
    monkeypatch.setattr(sys, "argv", ["maintenance", "disable-continuity"])
    maintenance.main()
    maintenance.main()
    with lab.state.journal.path.open() as file:
        entries = [json.loads(line)["entry"] for line in file]
    assert entries == before + [
        dict(kind="ycloud_continuity", enabled=False, desired=False, control_revision=revision)
    ]
    current = witness.command("status")
    assert not current["active"]
    assert all(
        current[k] == status[k] for k in ("revision", "models", "submissions", "monthly_ai_budget")
    )


def test_switch_with_inbound_history(salon, tmp_path, monkeypatch):
    from test_luna_channel52 import configure

    lab = salon
    lab.rebind(None)
    source = lab.state.store
    channels = lab.config.parent.parent
    proofs = lab.proof.parent
    request = lab.config.with_name("audience.next")
    request.write_text(
        json.dumps(
            dict(
                audience_epoch=1,
                general_inbound=True,
                supervised_pilot=False,
                ycloud_participants=[A],
            )
        )
    )
    request.chmod(0o600)
    candidate, data = maintenance.prepare(lab.config)
    revision = pilot.transition(source, candidate)
    release(lab)
    lab.config.write_text(json.dumps(data))
    request.rename(request.with_suffix(".previous"))
    proof = proofs / revision["digest"]
    proof.write_text(lab.proof.read_text())
    proof.chmod(0o600)
    lab.boot()
    assert lab.ops.post("/ops/activate").status_code == 200
    for person, key in [(B, "old-other"), (A, "old-holder")]:
        assert post(lab, person, key, "Corte") == 204
        drain(lab, 1)
        assert lab.sent[-1]["to"] == person
        assert (
            post(
                lab,
                person,
                "out-" + str(len(lab.sent)),
                lab.sent[-1]["text"]["body"],
                "message.updated",
            )
            == 204
        )
    assert lab.ops.post("/ops/pause").status_code == 200
    j = lab.state.journal
    j.set_continuity(enabled=True, desired=True)
    j.refresh()
    release(lab)
    maintenance.disable_continuity(lab.config)
    lab.boot()
    before = lab.state.store.witness.command("status")
    owner_control.run("pin", channels, proofs, verified=True)
    lab.rebind((proofs / "OWNER_PARTICIPANT").read_text())
    assert lab.ops.post("/ops/activate").status_code == 503
    assert lab.state.journal.paused and not lab.state.store.witness.command("status")["active"]
    owner_control.run("plan", channels, proofs, verified=True)
    candidate, data = maintenance.prepare(lab.config)
    revision = pilot.transition(lab.state.store, candidate)
    release(lab)
    lab.config.write_text(json.dumps(data))
    owner_control.run("approve-list", channels, proofs, verified=True)
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab.boot()
    owner = tmp_path / "owner"
    key = lab.config.parent.name
    owner_workspace.setup(owner, key, 30)
    ui = app.create_app(owner, channels=channels)
    lab.stack.enter_context(TestClient(ui, base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}))
    target = ui.state.pumps[key].store
    owner_workspace.transfer(lab.state.store, lab.config, target)
    release(lab)
    lab.boot(target)
    after = lab.state.store.witness.command("status")
    for field in ("policy", "models", "submissions", "service", "monthly_ai_budget"):
        assert after[field] == before[field]
    assert not after["active"] and after["audience_revision"]["mode"] == "list"
    lab.confirmation = proofs / (revision["digest"] + ".owner.json")
    lab.digest = revision["digest"]
    monkeypatch.setattr(owner_session, "APPROVALS", proofs)
    window(lab)
    assert lab.ops.post("/ops/activate").status_code == 200
    configure(lab, publish=False)
    assert post(lab, B, "other", "Escova?") == 204
    assert post(lab, A, "old-holder", "Cotação") == 204
    drain(lab, 2)
    assert not lab.calls and len(lab.sent) == 2
    with lab.state.store._connect() as db:
        for table in (
            "conversations",
            "messages",
            "crm_contacts",
            "care_tasks",
            "outbound_deliveries",
        ):
            assert db.execute("SELECT count(*) FROM " + table).fetchone() == (0,)
    assert lab.ops.post("/ops/pause").status_code == 200
    owner_workspace.transfer(lab.state.store, lab.config, source.pg.gate.store, returning=True)
    release(lab)
    lab.boot()
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM conversations").fetchone() == (2,)


def test_accepted_quote_followup(salon, tmp_path, monkeypatch):
    from test_crm52 import change

    lab = setup(salon, tmp_path, monkeypatch)
    pair = ["s81", "s25"]
    ask(
        lab,
        "Quanto fica mão e pé?",
        "Juntos saem por R$ 99.",
        events=[change("query", k) for k in pair],
        groups=[pair],
        repair="Fica R$ 90 pelos dois.",
    )
    accepted = "Fica R$ 90 pelos dois."
    assert post(lab, A, "out-1", accepted, "message.updated") == 204
    calls = ask(
        lab,
        "E se eu incluir uma escova?",
        "Aí fica R$ 160.",
        events=[change("query", "escova")],
        groups=[["@0", "escova"]],
        refs=["h0", "h1"],
    )
    assert json.loads(calls[0]["input"][0]["content"])["baskets"] == {"@0": pair}
    assert json.loads(calls[1]["input"][0]["content"])["prices"][0]["total_cents"] == 16000
    assert "R$ 99" not in str(calls) and calls[0]["input"][2]["content"] == accepted
    assert [m["text"]["body"] for m in lab.sent] == [accepted, "Aí fica R$ 160."]
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT count(*) FROM crm_receipts WHERE actor='system:quote'"
        ).fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM agenda_records WHERE kind='visits'").fetchone() == (
            0,
        )
    assert lab.ops.post("/ops/pause").status_code == 200
    window(lab)
    assert lab.ops.post("/ops/activate").status_code == 200
    after = ask(lab, "Voltei!", "Oi!")
    assert "baskets" not in json.loads(after[0]["input"][0]["content"])


def test_personal_chat_returns_only_for_new_messages(salon, tmp_path, monkeypatch):
    from inbox_lab import login
    from test_crm52 import change

    lab = setup(salon, tmp_path, monkeypatch)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())
    ask(lab, "Olá", "Como posso ajudar?")

    def chat():
        response = lab.operator.get("/api/state")
        assert response.status_code == 200
        (row,) = response.json()["chats"]
        assert not row["can_reply"] and not row["transferable"] and not row["suggestion"]
        return row

    def action(row, verb, confirmed=True, status=200):
        result = lab.operator.post(
            "/api/real/inbox/action",
            json=dict(
                conversation=row["id"],
                cursor=row["review"],
                operation=uuid4().hex,
                confirmed=confirmed,
                action=verb,
            ),
        )
        assert result.status_code == status

    first = chat()
    assert first["reply_mode"] == "personal" and first["action"] == "take"
    action(first, "take")
    held = chat()
    assert held["manual"] and held["action"] == "release"
    assert held["reply_mode"] == "personal"
    wire = dict(
        conversation=held["id"],
        cursor=held["review"],
        operation=uuid4().hex,
        confirmed=True,
        text="Resposta manual",
    )
    assert lab.operator.post("/api/real/inbox/reply", json=wire).status_code == 409
    action(held, "return", confirmed=False, status=409)
    with monkeypatch.context() as incident:
        incident.setattr(pilot, "blocked", lambda db, journal: True)
        blocked = chat()
        assert blocked["reply_mode"] == "blocked" and not blocked["action"]
        action(held, "return", status=409)
    with monkeypatch.context() as exhausted:
        exhausted.setattr(owner_session, "permits_call", lambda *args: False)
        offline = chat()
        assert offline["reply_mode"] == "offline" and not offline["action"]
        action(held, "return", status=409)
    assert post(lab, A, "paused", "Estou decidindo") == 204
    action(held, "return", status=409)
    current = chat()
    assert current["action"] == "release"
    action(current, "return")
    action(current, "return", status=409)
    assert post(lab, A, "paused", "Estou decidindo") == 204
    drain(lab, 1)
    assert len(lab.calls) == 2 and len(lab.sent) == 1
    back = chat()
    assert not back["manual"] and back["action"] == "take"
    assert [m["text"] for m in back["messages"]] == ["Olá", "Como posso ajudar?", "Estou decidindo"]
    ask(lab, "Voltei", "Quer ver algum horário?")
    assert len(lab.calls) == 4 and len(lab.sent) == 2
    transfer = "Quero falar com a equipe"
    lab.answers = [
        (
            "reading52",
            dict(
                refs=["customer"],
                events=[change("handoff", quote=transfer)],
                message="",
                shown=[],
                groups=[],
                agenda=None,
            ),
        )
    ]
    assert post(lab, A, "handoff", transfer) == 204
    drain(lab, 1)
    assert chat()["pending"] and len(lab.calls) == 5
    action(chat(), "take")
    review = chat()
    assert review["action"] == "resolve"
    action(review, "return", status=409)
    action(review, "resolve")
    prior = chat()
    assert prior["manual"] and prior["action"] == "release"
    assert len(lab.calls) == 5 and len(lab.sent) == 2
    assert lab.ops.post("/ops/pause").status_code == 200
    assert chat()["reply_mode"] == "offline" and not chat()["action"]
    action(prior, "return", status=409)
    assert not lab.state.store.active() and chat()["manual"]


@pytest.mark.parametrize("guest", [None, B])
def test_owner_window_on_linked_internal_agenda(salon, tmp_path, monkeypatch, clients, guest):
    """Same ledger, one sender, a new sealed staff surface and no owner persona."""
    pytest.importorskip("pyotp")
    from test_agenda_online54 import configuration
    from test_agenda_pg import get
    from test_luna87_channel import book, configure, request, turn
    from test_luna_team54 import SERVICES, setup_book

    from rj_studio_ai.livia_pg import gateway, linked_online

    lab = salon
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    channels = lab.config.parent.parent
    approvals = lab.proof.parent
    monkeypatch.setattr(owner_session, "APPROVALS", approvals)
    request_file = lab.config.with_name("audience.next")
    request_file.write_text(
        json.dumps(
            dict(
                audience_epoch=1,
                supervised_pilot=True,
                general_inbound=False,
                ycloud_participants=[A],
            )
        )
    )
    request_file.chmod(0o600)
    candidate, raw = maintenance.prepare(lab.config)
    maintenance.upgrade(lab.state.store)
    revision = pilot.transition(lab.state.store, candidate)
    release(lab)
    raw.update(
        v2_manager="ana@aurora.test",
        v2_schedule="internal",
        v2_reply="free",
        linked_owner_only=True,
        llm_input_token_budget=49152,
    )
    lab.config.write_text(json.dumps(raw))
    lab.boot()
    s = lab.state.store.settings
    assert not s.owner_persona and gateway._valid(s)
    for changes in (
        dict(general_inbound=True),
        dict(ycloud_participants=[A, B]),
        dict(owner_persona="b" * 32),
        dict(v2_reply="legacy"),
        dict(recover_authorized=True),
    ):
        assert not gateway._valid(s.model_copy(update=changes))
    owner_control.run("approve-list", channels, approvals, verified=True)

    def permit(**kwargs):
        owner_control.run(
            "window",
            channels,
            approvals,
            verified=True,
            minutes=5,
            calls=10,
            sends=2,
            microbrl=2500000,
            clock=lambda: int(time() * 1000) - 1000,
            **kwargs,
        )

    with pytest.raises(ValueError):
        permit(operator_replies=True)
    configure(lab)
    from rj_studio_ai.livia_pg import studio

    # A full catalogue must fit the explicitly configured input envelope,
    # including the audit and the final response. Never drop evidence to fit.
    profile = lab.state.store.pg.profile
    doc = profile.edition.model_copy(deep=True)
    for index in range(45):
        doc.services.append(
            doc.services[0].model_copy(
                update=dict(
                    id=f"test-{index}",
                    name=f"Tratamento para cabelo de teste {index}",
                )
            )
        )
    profile.change(
        "synthetic", studio.Change(action="publish", revision=profile.revision, document=doc)
    )
    company = lab.state.store.pg.desk.company
    cfg = linked_online.LinkedConfig(
        **dict(configuration().model_dump(), company=company.profile.name),
        company_key=lab.config.parent.name,
        installation_id=s.installation_id,
    )
    for invalid in (A, s.ycloud_phone, "+5521999990000"):
        with pytest.raises(ValueError):
            permit(guest=invalid)
    permit(guest=guest)
    proof = approvals / (revision["digest"] + ".owner.json")
    assert lab.ops.post("/ops/activate").status_code == 409
    root = tmp_path / "staff_access"
    connected = linked_online.staff(root, cfg, company, initialize=True)
    try:
        original = proof.read_bytes()
        proof.write_text(json.dumps(dict(json.loads(original), persona="b" * 32)))
        assert lab.ops.post("/ops/activate").status_code == 409
        proof.write_bytes(original)
        (root / "FREEZE").touch()
        assert lab.ops.post("/ops/activate").status_code == 409
        (root / "FREEZE").unlink()
        assert lab.ops.post("/ops/activate").status_code == 200
        if guest:
            monkeypatch.setattr("test_luna87_channel.A", guest)
            assert owner_session.includes(lab.state.store, A)
            assert not pilot.includes(s, guest)
        outsider = "+5521999990000" if guest else B
        assert post(lab, outsider, "outsider", "Oi") == 204
        assert post(lab, guest or A, "group", "Oi", groupId="synthetic") == 204
        drain(lab, 1)
        assert not lab.calls and not lab.sent
        manager, desk, pro = clients
        _, day, _ = setup_book(manager, desk, pro)
        first = turn(
            lab,
            "search",
            "Tem pé e mão amanhã às 14h? Pode ser mais tarde.",
            dict(
                agenda=request("slots", services=SERVICES, day=day, start="14:00", earliest="14:00")
            ),
            "Com a Sol tenho às 15h. Quer marcar?",
        )["options"][0]
        assert book(lab, first)["completed"] == "book"
        assert len(get(desk)["visits"]) == 1
        assert len(lab.sent) == 2
        sizes = [len(json.dumps(w, ensure_ascii=False).encode()) + 1024 for w in lab.calls]
        assert 32768 < max(sizes) <= s.llm_input_token_budget
        assert lab.state.store.witness.command("status")["owner_usage"]["calls"] == 8
        proof.unlink()
        assert not owner_session.current(lab.state.store)
        assert not owner_session.includes(lab.state.store, B)
        assert post(lab, guest or A, "revoked", "Oi") == 204
        drain(lab, 1)
        assert len(lab.calls) == 8 and len(lab.sent) == 2
        assert lab.ops.post("/ops/pause").status_code == 200
    finally:
        connected.state.close_access()
