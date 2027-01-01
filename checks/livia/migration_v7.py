"""Cold migration of synthetic connected access, a published profile and two visits."""

import pytest
from fastapi.testclient import TestClient
from test_agenda_online54 import HEADERS, ORIGIN, configuration, enrolled, start
from test_agenda_online54 import fresh as fresh
from test_agenda_online54 import mailbox as mailbox
from test_luna87_channel import (
    book,
)
from test_luna87_channel import (
    offer as offer,
)
from test_luna87_channel import (
    pytestmark as marks,
)
from test_luna87_channel import (
    salon as salon,
)
from test_luna87_channel import (
    sessions as sessions,
)
from test_luna_team54 import DESK, PRO
from tribel_lab import platform

from rj_studio_ai.livia_pg import cluster, linked_online
from rj_studio_ai.tribel import costs, migration
from rj_studio_ai.tribel import legacy_source as legacy
from rj_studio_ai.tribel.archive_data import write

pytestmark = marks
STOP = "+15550009001"


@pytest.fixture
def source(salon, sessions, offer, fresh, mailbox, tmp_path):
    assert book(salon, offer)["completed"] == "book"
    company = salon.state.store.pg.desk.company
    key = salon.state.store.pg.desk.company_key
    settings = salon.state.store.settings
    cfg = linked_online.LinkedConfig(
        **dict(configuration().model_dump(), company=company.profile.name),
        company_key=key,
        installation_id=settings.installation_id,
        co_manager="outra@agenda.test",
    )
    root = fresh("access")
    app = linked_online.staff(root, cfg, company, initialize=True)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as c:
        admin = start(c, mailbox)
        for email in (settings.v2_manager, cfg.co_manager, DESK, PRO, "semdireitos@agenda.test"):
            c.headers["Authorization"] = "Bearer " + admin
            data = dict(email=email, company=key, role="operator", active=True)
            assert c.post("/api/admin/user", json=data).json()["invited"]
            enrolled(c, email, mailbox[email][0])
    salon.state.journal.change("revoke", participant=STOP)
    (root / "FREEZE").touch(mode=0o600)
    assert salon.ops.post("/ops/pause").status_code == 200
    salon.close()
    return legacy.Origin(root, tmp_path / "accounts", tmp_path / "channels", cfg)


def test_cold_source(source):
    with legacy.open_source(source) as snap:
        assert snap.key == source.config.company_key
        assert snap.counts["agenda_records"] >= 2
        assert snap.linked.execute(
            "SELECT count(*) FROM agenda_records WHERE kind='visits'"
        ).fetchone() == (2,)
        assert snap.members["semdireitos@agenda.test"]["enabled"] is False
        assert snap.members[DESK]["role"] == "agenda"
        assert snap.members[source.config.co_manager]["role"] == "manager"
        for conn in (snap.linked, snap.access, snap.profile):
            assert conn.execute("SHOW transaction_read_only").fetchone() == ("on",)


def test_freeze_and_authenticated_sources_are_mandatory(source):
    from dataclasses import replace

    from rj_studio_ai.waha_safety import WahaSafetyError

    freeze = source.access / "FREEZE"
    freeze.unlink()
    with pytest.raises(ValueError), legacy.open_source(source):
        pytest.fail("Missing freeze was ignored")
    freeze.touch(mode=0o600)
    other = source.config.model_copy(update={"co_manager": None})
    with (
        pytest.raises((ValueError, RuntimeError)),
        legacy.open_source(replace(source, config=other)),
    ):
        pytest.fail("Incorrect roster was accepted")
    channel = source.channels / source.config.company_key
    journal = channel / "state/control/safety.jsonl"
    initial = journal.read_bytes()
    with legacy.open_source(source) as snap:
        assert snap.month and snap.cap > 0 and snap.used >= snap.estimated
    assert journal.read_bytes() == initial
    with journal.open("ab") as out:
        out.write(b"{}\n")
    with pytest.raises(WahaSafetyError), legacy.open_source(source):
        pytest.fail("Journal mismatch was ignored")
    assert journal.read_bytes() == initial + b"{}\n"


def test_stage(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        with pytest.raises((ValueError, FileNotFoundError)):
            migration.stage(store, source)
        write(store.root / "FREEZE", b"maintenance\n")
        result = migration.stage(store, source)
        assert result["counts"]["visits"] == 2
        assert migration.stage(store, source) == result
        import psycopg

        assert result["counts"]["blocks"] == 1
        assert result["counts"]["messages"] == 4
        assert result["counts"]["revocations"] == 1
        assert result["counts"]["active"] == 4
        assert result["used"] >= result["estimated"] > 0
        tenant = result["tenant"]
        (store.root / "FREEZE").unlink()
        with store.control() as control:
            assert control.execute("SELECT state FROM tenants").fetchone()["state"] == "quarantine"
            for table in ("channels", "sessions", "challenges", "model_costs"):
                assert control.execute("SELECT count(*) FROM " + table).fetchone()["count"] == 0
            assert not control.execute(
                "SELECT 1 FROM principals WHERE verified_at IS NOT NULL"
            ).fetchall()
            stats = costs.stats(control, tenant)
            assert stats[0]["committed_microbrl"] == result["used"]
            assert stats[0]["settled_microbrl"] == result["estimated"]
            with pytest.raises(psycopg.errors.InsufficientPrivilege), control.transaction():
                control.execute("DELETE FROM origin_imports")
        with store.company(tenant, write=True) as db:
            assert db.execute(
                "SELECT mode,last_inbound,pending FROM whatsapp_threads"
            ).fetchall() == [("human", None, None)]
            assert db.execute("SELECT count(*) FROM whatsapp_entries").fetchone() == (4,)
            assert not db.execute("SELECT 1 FROM whatsapp_jobs").fetchone()
            with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
                db.execute("DELETE FROM inherited_revocations")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
                db.execute("TRUNCATE inherited_calendar")
        assert (source.access / "FREEZE").exists()


def test_interrupted_between_databases_and_changed_target(source, tmp_path, monkeypatch):
    def outage(*_):
        raise ConnectionError()

    with platform(tmp_path, samples=False) as store:
        write(store.root / "FREEZE", b"maintenance\n")
        with monkeypatch.context() as m:
            m.setattr(migration, "register", outage)
            with pytest.raises(ConnectionError):
                migration.stage(store, source)
        key = source.config.company_key
        name, _ = cluster.credentials(*store.location(key))
        with cluster.owner(name) as db:
            previous = db.execute("SELECT source,channel FROM origin_proof").fetchone()
        result = migration.stage(store, source)
        assert result["origin"] == previous[0]
        with cluster.owner(name) as db:
            assert db.execute("SELECT source,channel FROM origin_proof").fetchone() == previous
            db.execute("UPDATE agenda_control SET revision=revision+1")
        with pytest.raises(ValueError):
            migration.stage(store, source)
        with cluster.owner(name) as db:
            assert db.execute("SELECT source,channel FROM origin_proof").fetchone() == previous


def test_no_overwrite_of_other_business(source, tmp_path):
    from tribel_lab import request_company

    with platform(tmp_path, samples=False) as store:
        unrelated, _ = request_company(store)
        write(store.root / "FREEZE", b"maintenance\n")
        with pytest.raises(ValueError):
            migration.stage(store, source)
        (store.root / "FREEZE").unlink()
        with store.control() as db:
            assert db.execute("SELECT id FROM tenants").fetchall() == [{"id": unrelated}]
        assert not store.location(source.config.company_key)[0].exists()
