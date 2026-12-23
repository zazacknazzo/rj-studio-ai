"""A prior sealed channel, an interrupted upgrade and an additive rollback."""

import json
import os
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_luna_desk49 import api
from test_pg_pilot import A, B, drain, post
from test_pg_pilot import salon as base

from rj_studio_ai.livia_pg import desk, maintenance, recovery

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated PG and workerd only",
)


def test_upgrade_preserves_both_sides(salon, monkeypatch):
    lab = salon
    old = lab.config.read_bytes()

    def reboot(settings):
        for resource in (lab.state.store, lab.state.journal, lab.state.lease):
            resource.close()
        lab.config.write_bytes(settings)
        lab.boot()
        assert lab.state.journal.paused
        store = lab.state.store
        assert recovery.reconciled(store, store.witness.command("status"), activating=True)
        return store

    store = lab.state.store
    with pytest.raises(ValueError):
        maintenance.upgrade(store)
    assert post(lab, A, "before", "Escova") == 204
    drain(lab, 1)
    assert len(lab.sent) == 1
    assert lab.ops.post("/ops/pause").status_code == 200
    ledger = store.journal.monthly_budget_status()
    assert ledger["reserved_microbrl"] > 0
    before = store.journal.db_digest
    original = desk.migrate

    def broken(db):
        original(db)
        raise RuntimeError("interrupted before prepare")

    with monkeypatch.context() as patch:
        patch.setattr(desk, "migrate", broken)
        with pytest.raises(RuntimeError):
            maintenance.upgrade(store)
    with store._connect() as db:
        assert db.execute("SELECT to_regclass('public.care_tasks')").fetchone() == (None,)
    assert store.journal.db_digest == before
    assert maintenance.upgrade(store)
    assert not maintenance.upgrade(store)
    config = json.dumps(dict(json.loads(old), v2_manager="ana@aurora.test")).encode()
    store = reboot(config)
    assert store.journal.monthly_budget_status()["reserved_microbrl"] == ledger["reserved_microbrl"]
    state = api(lab)
    (prior,) = state["queue"]["crm"]["customers"]
    assert state["connectedCare"] and prior["conversation"] == state["chats"][0]["id"]
    assert lab.ops.post("/ops/activate").status_code == 200
    assert post(lab, A, "before", "Escova") == 204
    assert post(lab, B, "after", "Quero falar com uma pessoa") == 204
    drain(lab, 1)
    assert len(api(lab)["chats"]) == 2
    assert any(c["pending"] for c in api(lab)["chats"]) and len(lab.sent) == 1
    api(
        lab,
        "agenda",
        op="grant",
        key=uuid4().hex,
        email="bia@aurora.test",
        reception=True,
        rights=[],
    )
    assert lab.ops.post("/ops/pause").status_code == 200
    store = reboot(old)
    assert store.pg.desk is None
    # Removing the v2_manager switch must not grant legacy control to the new operators.
    assert lab.panel.get("/api/state").status_code == 503
    assert (
        lab.panel.post(
            "/api/action", json=dict(action="customer", text="Oi", operation=uuid4().hex)
        ).status_code
        == 503
    )
    with store._connect() as db:
        assert db.execute("SELECT count(*) FROM crm_contacts").fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM agenda_receipts").fetchone() == (1,)
        assert sorted(
            row[0]
            for row in db.execute(
                "SELECT recipient_address FROM outbound_deliveries WHERE state='accepted'"
            ).fetchall()
        ) == [A]
    reboot(config)
    assert len(api(lab)["queue"]["crm"]["customers"]) == 2 and len(lab.sent) == 1
