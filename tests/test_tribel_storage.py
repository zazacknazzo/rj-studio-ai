"""Private cluster, same IDs, distinct database roles and fail-closed dispatch."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi import HTTPException
from nacl.exceptions import CryptoError

pytest.importorskip("psycopg")
import psycopg
from psycopg.conninfo import make_conninfo
from tribel_lab import isolated, platform, platform_fixture, request_company  # noqa: F401

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import provision
from rj_studio_ai.tribel.storage import Storage

pytestmark = isolated


def test_two_companies_and_misrouted_directory(store):
    a, email = request_company(store)
    b, _ = request_company(store, "agencia")
    assert provision.provision_one(store) and provision.provision_one(store)
    assert not provision.provision_one(store)
    with store.company(a, write=True) as db:
        db.execute("INSERT INTO company_events(actor,event) VALUES('a','visible')")
    with store.company(b, write=True) as db:
        assert db.execute("SELECT count(*) FROM company_events").fetchone() == (0,)
        db.execute("INSERT INTO company_events(actor,event) VALUES('b','visible')")
    with store.company(a) as db:
        assert db.execute("SELECT seq,actor FROM company_events").fetchall() == [(1, "a")]
        assert db.execute("SHOW transaction_read_only").fetchone() == ("on",)
    with store.control() as db:
        assert (
            db.execute("SELECT count(*) AS n FROM tenants WHERE state='trial'").fetchone()["n"] == 2
        )
    for key in ["../../", "control", "", "x" * 32, None]:
        with pytest.raises(HTTPException), store.company(key):
            pytest.fail()
    pa, pb = [store.location(k)[0] / "db-company" for k in (a, b)]
    original = pa.read_bytes()
    try:
        pa.write_bytes(pb.read_bytes())
        with pytest.raises(HTTPException), store.company(a):
            pytest.fail()
        with pytest.raises(ValueError, match="Outra plataforma"):
            provision.prepare(store, a, email)
    finally:
        pa.write_bytes(original)
    name, pwd = cluster.credentials(pa.parent, "company")
    other, _ = cluster.credentials(pb.parent, "company")
    with pytest.raises(psycopg.OperationalError):
        psycopg.connect(make_conninfo(**cluster.LOCAL, user=name, password=pwd, dbname=other))
    sealed = store.seal("channel:" + a, "fixture")
    assert store.unseal("channel:" + a, sealed) == "fixture"
    with pytest.raises(CryptoError):
        store.unseal("channel:" + b, sealed)
    assert not any(store.active.values())


def test_migrations_dont_grant_overwrites(store):
    key, email = request_company(store)
    provision.prepare(store, key, email, initial=True)
    # Prior crash before status update, rerun against exactly the same database.
    assert provision.provision_one(provision.bootstrap(store.root))
    for query in (
        "DELETE FROM company_events",
        "UPDATE tribel_schema SET digest='x'",
        "DELETE FROM publications",
        "CREATE TABLE leak(id text)",
    ):
        with (
            pytest.raises(psycopg.errors.InsufficientPrivilege),
            store.company(key, write=True) as db,
        ):
            db.execute(query)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), store.control() as db:
        db.execute("DELETE FROM admin_events")
    (store.root / "FREEZE").touch()
    with pytest.raises(HTTPException), store.company(key):
        pytest.fail()
    with pytest.raises(HTTPException), store.control():
        pytest.fail()


def test_missing_secret_and_failed_provision(store, monkeypatch):
    key, _ = request_company(store)
    with monkeypatch.context() as m:
        m.setattr(provision, "prepare", lambda *_, **kw: 1 / 0)
        assert not provision.provision_one(store)
    assert not provision.provision_one(store)
    with store.control() as db:
        assert db.execute("SELECT state,failures FROM tenants").fetchone() == {
            "state": "pending",
            "failures": 1,
        }
        db.execute("UPDATE tenants SET blocked_until=NULL WHERE id=%s", (key,))
    assert provision.provision_one(store)
    path = store.root / "key"
    path.unlink()
    with pytest.raises(ValueError):
        provision.bootstrap(store.root)


def test_parallel_writers_and_capacity(tmp_path):
    with platform(tmp_path, slots=3) as storage:
        key, _ = request_company(storage)
        assert provision.provision_one(storage)
        group = Barrier(9)

        def increment(_):
            group.wait()
            with storage.control(), storage.company(key, write=True) as db:
                rev = db.execute("SELECT revision FROM company_settings").fetchone()[0]
                db.execute("UPDATE company_settings SET revision=%s", (rev + 1,))
                return rev

        with ThreadPoolExecutor(9) as pool:
            assert sorted(pool.map(increment, range(9))) == list(range(1, 10))
        assert max(storage.peak.values()) <= 3 and not any(storage.active.values())
        with Storage(storage.root).company(key) as db:
            assert db.execute("SELECT revision FROM company_settings").fetchone() == (10,)


@pytest.mark.parametrize("control", [True, False])
def test_resuming_never_recreates_a_missing_database(store, control):
    from psycopg import sql

    key, email = request_company(store)
    assert provision.provision_one(store)
    target = "control" if control else key
    folder, kind = store.location(target)
    name, _ = cluster.credentials(folder, kind)

    def resume():
        if control:
            provision.bootstrap(store.root)
        else:
            provision.prepare(store, key, email)

    for file in (folder / ("db-" + kind), folder / "initialized"):
        tmp = file.with_name(".unavailable")
        file.rename(tmp)
        try:
            with pytest.raises(FileNotFoundError):
                resume()
            assert not file.exists()
        finally:
            tmp.rename(file)
    resume()
    with cluster.owner() as db:
        db.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
        with pytest.raises(ValueError, match="Banco ausente"):
            resume()
        assert db.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone() is None
        db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        with pytest.raises(ValueError, match="Identidade anterior ausente"):
            resume()
        with cluster.owner(name) as empty:
            assert not empty.execute("SELECT FROM pg_tables WHERE schemaname='public'").fetchall()


def test_core_migration_drift_and_disabled_trigger(store):
    from psycopg import sql

    key, email = request_company(store)
    assert provision.provision_one(store)
    name, _ = cluster.credentials(*store.location(key))
    with cluster.owner(name) as db:
        table, trigger = db.execute("""SELECT relname,tgname FROM pg_trigger JOIN pg_class
             ON pg_class.oid=tgrelid WHERE NOT tgisinternal AND tgenabled='O'
             AND relnamespace='public'::regnamespace ORDER BY tgname LIMIT 1""").fetchone()
        db.execute(
            sql.SQL("ALTER TABLE {} DISABLE TRIGGER {}").format(
                sql.Identifier(table), sql.Identifier(trigger)
            )
        )
        with pytest.raises(HTTPException), store.company(key):
            pytest.fail()
        with pytest.raises(ValueError, match="Estrutura"):
            provision.prepare(store, key, email)
        db.execute(
            sql.SQL("ALTER TABLE {} ENABLE TRIGGER {}").format(
                sql.Identifier(table), sql.Identifier(trigger)
            )
        )
        db.execute("UPDATE livia_schema SET digest='unknown' WHERE version=1")
    with pytest.raises(HTTPException), store.company(key):
        pytest.fail()


def test_freeze_while_waiting_for_slot(tmp_path, monkeypatch):
    from threading import Event

    with platform(tmp_path, slots=1) as app:
        key, _ = request_company(app)
        assert provision.provision_one(app)
        ready = Event()

        def attempt():
            with pytest.raises(HTTPException), app.company(key, write=True):
                pytest.fail()

        semaphore = app._capacity["company"]
        acquire = semaphore.acquire

        def wait(*a, **kw):
            ready.set()
            return acquire(*a, **kw)

        with ThreadPoolExecutor(1) as pool:
            with app.company(key):
                monkeypatch.setattr(semaphore, "acquire", wait)
                task = pool.submit(attempt)
                assert ready.wait(2)
                (app.root / "FREEZE").touch()
            task.result(timeout=4)


def test_cannot_bootstrap_into_an_occupied_unmarked_database(store):
    key, email = request_company(store)
    folder, kind = store.location(key)
    cluster.provision_db(folder, kind, lambda db: db.execute("CREATE TABLE former_service(i int)"))
    with pytest.raises(ValueError, match="Banco ocupado"):
        provision.prepare(store, key, email, initial=True)
    assert not (folder / "initialized").exists()
    with cluster.owner(cluster.credentials(folder, kind)[0]) as db:
        assert db.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"
        ).fetchall() == [("former_service",)]


def test_idle_connections_cannot_pass_state_or_change_database(tmp_path):
    with platform(tmp_path, slots=1, samples=False) as store:
        keys = []
        for _ in range(2):
            keys.append(request_company(store)[0])
            assert provision.provision_one(store)
        one, two = keys
        with store.reuse() as ledgers:
            with store.company(one, write=True) as db:
                pid = db.info.backend_pid
                db.execute("SET SESSION tribel.effect_thread='leak'")
                db.execute("SELECT pg_advisory_lock(913215)")
                db.execute("SET SESSION search_path='pg_catalog'")
            assert store.active == {"control": 0, "company": 0}
            with cluster.owner() as observer:
                assert observer.execute(
                    "SELECT state,xact_start FROM pg_stat_activity WHERE pid=%s", (pid,)
                ).fetchone() == ("idle", None)
                assert observer.execute(
                    "SELECT count(*) FROM pg_locks WHERE pid=%s AND locktype='advisory'", (pid,)
                ).fetchone() == (0,)
            with store.company(one) as db:
                assert db.info.backend_pid == pid
                assert db.execute("SHOW search_path").fetchone() == ("public",)
                assert not db.execute(
                    "SELECT current_setting('tribel.effect_thread',true)"
                ).fetchone()[0]
            with store.company(two) as db:
                assert db.info.backend_pid != pid
                assert db.execute("SELECT DISTINCT tenant FROM tribel_schema").fetchall() == [
                    (two,)
                ]
            ledger = ledgers["company"]
            assert ledger.created == 2 and ledger.reused == 1 and ledger.live == ledger.peak == 1
            with pytest.raises(HTTPException), store.reuse():
                pytest.fail("Cannot replace an active pool")
            with pytest.raises(ZeroDivisionError), store.company(two, write=True) as db:
                db.execute("INSERT INTO company_events(actor,event) VALUES ('example','rollback')")
                raise ZeroDivisionError
            assert ledger.live == 0
            with store.company(two) as db:
                assert not db.execute(
                    "SELECT 1 FROM company_events WHERE event='rollback'"
                ).fetchone()
        assert ledger.live == 0 and not ledger.idle and not any(store.active.values())


def test_session_revalidates_database_and_role_after_revocation(store):
    key, _ = request_company(store)
    assert provision.provision_one(store)
    name, _ = cluster.credentials(*store.location(key))
    role = psycopg.sql.Identifier(name)
    with store.reuse() as ledgers, cluster.owner() as owner:
        with store.company(key) as db:
            assert db.execute("SELECT 1").fetchone() == (1,)
        owner.execute(psycopg.sql.SQL("ALTER ROLE {} NOLOGIN").format(role))
        with pytest.raises(HTTPException), store.company(key):
            pytest.fail("Previous connection session is not a new business authorization")
        assert ledgers["company"].live == 0
        owner.execute(psycopg.sql.SQL("ALTER ROLE {} LOGIN").format(role))
        with store.company(key) as db:
            assert db.execute("SELECT 1").fetchone() == (1,)
        owner.execute(psycopg.sql.SQL("REVOKE CONNECT ON DATABASE {} FROM {}").format(role, role))
        with pytest.raises(HTTPException), store.company(key):
            pytest.fail("Revoked database permission was ignored")
        assert ledgers["company"].live == 0
        owner.execute(psycopg.sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(role, role))
        with store.company(key):
            pass
        (store.root / "FREEZE").touch()
        with pytest.raises(HTTPException), store.company(key):
            pytest.fail("Reuse ignored a maintenance freeze")


def test_connections_bound_under_parallel_rotation(tmp_path):
    with platform(tmp_path, slots=3, samples=False) as store:
        keys = []
        for _ in range(6):
            keys.append(request_company(store)[0])
            assert provision.provision_one(store)

        def check(i):
            key = keys[i % len(keys)]
            with store.control() as control, store.company(key) as db:
                assert control.execute("SELECT count(*) n FROM tenants").fetchone()["n"] == len(
                    keys
                )
                assert db.execute("SELECT DISTINCT tenant FROM tribel_schema").fetchall() == [
                    (key,)
                ]
                return key

        with store.reuse() as ledgers, ThreadPoolExecutor(8) as pool:
            assert len(list(pool.map(check, range(60)))) == 60
        assert all(
            not ledger.live and not ledger.idle and 0 < ledger.peak <= 3
            for ledger in ledgers.values()
        )


def test_stale_sockets_replaced_only_before_begin_and_expired_logins_fail(store):
    key, _ = request_company(store)
    assert provision.provision_one(store)
    name, _ = cluster.credentials(*store.location(key))
    role = psycopg.sql.Identifier(name)
    with store.reuse() as ledgers, cluster.owner() as owner:
        with store.company(key) as company, store.control() as db:
            ids = [c.info.backend_pid for c in (company, db)]
        for pid in ids:
            assert owner.execute("SELECT pg_terminate_backend(%s,3000)", (pid,)).fetchone() == (
                True,
            )
        with store.company(key) as company, store.control() as db:
            assert all(c.info.backend_pid not in ids for c in (company, db))
        assert all(lg.created == 2 and lg.live == 1 for lg in ledgers.values())
        ledger = ledgers["company"]
        with ledger.mutex:
            for item in ledger.opened:
                ledger.opened[item] -= 301
        with store.company(key):
            pass
        assert ledger.created == 3
        owner.execute(psycopg.sql.SQL("ALTER ROLE {} VALID UNTIL '2000-01-01'").format(role))
        with pytest.raises(HTTPException), store.company(key):
            pytest.fail("Expired role remained usable on an existing connection")
        assert ledger.live == 0
        owner.execute(psycopg.sql.SQL("ALTER ROLE {} VALID UNTIL 'infinity'").format(role))
        attempts = []
        with pytest.raises(psycopg.Error), store.company(key, write=True) as db:
            attempts.append(1)
            db.execute("INSERT INTO company_events(actor,event) VALUES ('lab','interrupted')")
            assert owner.execute(
                "SELECT pg_terminate_backend(%s,3000)", (db.info.backend_pid,)
            ).fetchone() == (True,)
        assert attempts == [1] and ledger.live == 0
        with store.company(key) as db:
            assert not db.execute(
                "SELECT 1 FROM company_events WHERE event='interrupted'"
            ).fetchone()
