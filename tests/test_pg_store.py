"""S3 behavioural contracts on dedicated, disposable real PostgreSQL databases."""

import os
from datetime import UTC, datetime
from functools import partial
from inspect import signature
from uuid import uuid4

import pytest
import test_livia_companies as s3
from fastapi.testclient import TestClient

from rj_studio_ai.livia_local.companies import ORIGIN, create_companies
from rj_studio_ai.livia_local.company_store import Settings, configuration
from rj_studio_ai.livia_local.pipeline import Command, execute
from rj_studio_ai.persistence import PersistenceUnavailable

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.fixture
def stores(tmp_path):
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.driver import migrate
    from rj_studio_ai.livia_pg.store import PgStore

    root = tmp_path / "credentials"
    created = set()

    def factory(folder, key, channel, settings):
        dsn = provision_db(root, key, migrate)
        created.add(key)
        return PgStore(dsn, folder, key, channel, settings)

    yield factory

    # Only the test's own isolated identities. No force-disconnect of other sessions.
    with owner() as db:
        for key in created:
            name, _ = credentials(root, key)
            ident = psycopg.sql.Identifier(name)
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))


@pytest.mark.parametrize(
    "scenario",
    [
        s3.test_membership_and_expiry,
        s3.test_shared_phone_repeated_operation_and_private_destinations,
        s3.test_config_change_reversal_pause_quota_and_restart,
        s3.test_lost_confirmation_does_not_retry_unknown,
        s3.test_pause_in_flight_concurrent_replay_and_late_admission,
        s3.test_failed_write_and_model_timeout_do_not_block_peers,
        s3.test_exhaustion_suppresses_waiting_turns_across_quota_increase,
        s3.test_isolate_invalid_store_and_executor_write_failure,
        s3.test_capture_refuses_foreign_permit_and_lost_witness,
        s3.test_revoked_membership_after_middleware_and_no_reader_mutation,
    ],
    ids=lambda fn: fn.__name__,
)
def test_s3_contract(stores, scenario, monkeypatch, request):
    monkeypatch.setattr(s3, "create_companies", partial(create_companies, store_factory=stores))
    scenario(**{name: request.getfixturevalue(name) for name in signature(scenario).parameters})


def test_queue_restart_stale_restore_and_missing_witness(stores, tmp_path):
    from rj_studio_ai.livia_pg.cluster import credentials, owner

    root = tmp_path / "demo"

    def application():
        return TestClient(create_companies(root, store_factory=stores), base_url=ORIGIN)

    with application() as client:
        first = s3.incoming(client, "A", "fila")
        s3.api(client, "A", "action", first)
        old = s3.headers(client.app, "A-operator")
    nonce = (root / "witness-A").read_text()
    with application() as client:
        assert client.get("/api/state", headers=old).status_code == 401
        s3.wait_for(client, "A", 2)
        s3.api(client, "A", "action", first, 409)
        assert s3.api(client, "A", "summary") == {"received": 1, "captured": 1}
        s3.switch(client, "A", True)
    # Simulate the old database side only. Full pg_dump restore has a separate test.
    with owner(credentials(tmp_path / "credentials", "A")[0]) as db:
        db.execute("UPDATE local_company SET nonce=%s", (nonce,))
    with application() as client:
        assert "A" not in client.app.state.pumps
        s3.api(client, "A", status=503)
        s3.api(client, "A", "action", first, 503)
        for k in "BC":
            s3.api(client, k, "action", s3.incoming(client, k, "continua"))
        for k in "BC":
            s3.wait_for(client, k, 2)
    (root / "witness-B").unlink()
    with application() as client:
        s3.api(client, "B", status=503)
        assert s3.api(client, "C")["ready"]


def test_writer_lease_scope_constraints_and_rollback(stores, tmp_path):
    from rj_studio_ai.livia_pg.cluster import credentials, dsn_for
    from rj_studio_ai.livia_pg.store import PgStore

    a_args = (tmp_path / "A", "A", "simulation-A", Settings(**configuration()["A"]))
    a = stores(*a_args)
    b = stores(tmp_path / "B", "B", "simulation-B", Settings(**configuration()["B"]))
    try:
        folder = tmp_path / "credentials"
        dsn = dsn_for(folder, "A")
        with pytest.raises(PersistenceUnavailable):
            PgStore(dsn, *a_args)
        with pytest.raises(psycopg.OperationalError):
            psycopg.connect(dsn, dbname=credentials(folder, "B")[0])
        assert a.migrations_are_current() and a.is_writable()
        saved = a.read_witness()
        with a._connect() as db:
            db.execute("UPDATE local_company SET used=1")
            db.rollback()
        for invalid in (
            "ALTER TABLE local_company ADD COLUMN bad text",
            "UPDATE local_company SET paused=5",
            "INSERT INTO local_company VALUES ('bad',0,0,0,'bad')",
            "INSERT INTO conversation_operation_ids VALUES (5,repeat('a',32))",
            "ALTER TABLE messages DISABLE TRIGGER USER",
        ):
            with pytest.raises(PersistenceUnavailable), a._connect() as db:
                db.execute(invalid)
        for store in (a, b):
            with store._connect() as db:
                assert db.execute("SELECT channel,used FROM local_company").fetchall() == [
                    (store.channel, 0)
                ]
                assert db.execute(
                    "SELECT count(*) FROM pg_trigger WHERE NOT tgisinternal AND tgenabled='O'"
                ).fetchone() == (88,)
        assert a.read_witness() == saved
        a.running = True
        for _ in range(13):
            cmd = Command(
                operation=uuid4().hex, action="customer", text="teste", admission=a.admission()
            )
            state = execute(a, cmd, datetime.now(UTC))
        assert state["canStart"] and len(state["chats"]) == 13
        assert a.customer(state["chats"][-1]["id"]) == "+00000000013"
        assert b.view()["chats"] == []
        with a._connect() as db:
            assert db.execute("SELECT id FROM conversations ORDER BY id").fetchall() == [
                (i,) for i in range(1, 14)
            ]
        with pytest.raises(PersistenceUnavailable), a._connect() as db:
            db.execute("UPDATE conversation_operation_ids SET opaque_id=repeat('b',32)")
    finally:
        a.close()
        b.close()
