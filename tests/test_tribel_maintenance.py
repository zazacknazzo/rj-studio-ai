"""Old and future revisions on disposable installations. There is no external repository."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from fastapi import HTTPException
from tribel_lab import (  # noqa: F401
    custody_reports,
    isolated,
    line_fixture,
    operating,
    platform_fixture,
    profile,
    request_company,
    staff,
    switch,
    visit,
    web_fixture,
)

from rj_studio_ai.tribel import archive, observe, provision, storage, transition
from rj_studio_ai.tribel import maintenance as cold

pytestmark = isolated


def advance(patch, *, fail=False):
    before = storage.revisions

    def newer(kind):
        prev = before(kind)
        sql = "CREATE TABLE rehearsal_edition (id int PRIMARY KEY)"
        if fail and kind == "company":
            sql += "; SELECT 1/0"
        return (*prev, (len(prev) + 1, sha256(sql.encode()).hexdigest(), sql))

    patch.setattr(storage, "revisions", newer)
    patch.setattr(provision, "revisions", newer)
    return archive.schema_id()


def anchor(store):
    from nacl.signing import SigningKey

    if not (store.root / "transition.pub").exists():
        cold.freeze(store)
        transition.pin(store, SigningKey.generate().verify_key.encode().hex())
        cold.thaw(store)


def sealed(store, monkeypatch, *, fail=False):
    anchor(store)
    with monkeypatch.context() as future:
        target = advance(future, fail=fail)

    def capture(subject, repository, dir):
        assert subject is store and repository.external
        with pytest.raises(BlockingIOError), cold.lease(store):
            pass
        # An unwrapped writer in an unrelated application must be fenced too.
        with pytest.raises(HTTPException), storage.Storage(store.root).control():
            pass
        with store.control() as db:
            custody_reports(store, db)
            data = db.execute("SELECT metrics FROM heartbeat WHERE component='backup'").fetchone()[
                "metrics"
            ]
            data.pop("auth")
            return data

    with monkeypatch.context() as p:
        p.setattr(archive, "backup", capture)
        return cold.freeze(
            store, target=target, vault=SimpleNamespace(external=True), spool=store.root.parent
        )


def test_barrier_excludes_packages_and_refuses_an_unready_database(store):
    with pytest.raises(ValueError):
        cold.initialize(store.root)
    with cold.lease(store), cold.lease(store), pytest.raises(BlockingIOError):
        cold.freeze(store)
    key, _ = request_company(store)
    with pytest.raises(ValueError):
        cold.freeze(store)
    assert provision.provision_one(store)
    with store.company(key), pytest.raises(BlockingIOError):
        cold.freeze(store)
    assert cold.freeze(store)["companies"] == 1 and not store.available()
    with pytest.raises(ValueError), cold.lease(store):
        pass
    with pytest.raises(HTTPException), store.company(key):
        pass
    with pytest.raises(FileNotFoundError):
        cold.upgrade(store)
    assert cold.thaw(store)["frozen"] is False
    assert store.available()


def test_upgrade_requires_a_new_capture_under_lease_and_a_full_drill(web, monkeypatch):
    store = web.store
    web.signup()
    with store.control() as db:
        custody_reports(store, db)
    with pytest.raises(ValueError):
        cold.freeze(store, target=archive.schema_id())
    with pytest.raises(ValueError):
        cold.freeze(store, target="1" * 64)
    with pytest.raises(ValueError):
        cold.freeze(
            store, target="1" * 64, vault=SimpleNamespace(external=False), spool=store.root.parent
        )

    def broken(*_):
        raise OSError

    with pytest.raises(FileNotFoundError):
        cold.freeze(
            store, target="1" * 64, vault=SimpleNamespace(external=True), spool=store.root.parent
        )
    anchor(store)
    monkeypatch.setattr(archive, "backup", broken)
    with pytest.raises(IOError):
        cold.freeze(
            store, target="1" * 64, vault=SimpleNamespace(external=True), spool=store.root.parent
        )
    monkeypatch.setattr(archive, "backup", lambda *_: {})
    with pytest.raises(ValueError):
        cold.freeze(
            store, target="1" * 64, vault=SimpleNamespace(external=True), spool=store.root.parent
        )
    assert store.available()
    assert sealed(store, monkeypatch)["frozen"]
    # Old build may return before any schema change.
    assert not cold.thaw(store)["frozen"]


def test_partial_upgrade_cannot_open_on_either_build_and_resumes_exactly_once(web, monkeypatch):
    key, owner = web.signup()
    store = web.store
    profile(web, owner)
    form = visit(owner, web, staff(web, owner))
    original = web.request("agenda", owner, form)
    old = archive.schema_id()
    assert sealed(store, monkeypatch)["schema"] == old
    first = provision.prepare
    seen = []

    def interrupt(subject, member, **kw):
        seen.append(member)
        if member == key:
            raise OSError
        return first(subject, member, **kw)

    with monkeypatch.context() as future:
        new = advance(future)
        assert new != old
        with monkeypatch.context() as p:
            p.setattr(provision, "prepare", interrupt)
            with pytest.raises(IOError):
                cold.upgrade(store)
        assert seen == ["control", key]
        with pytest.raises(ValueError):
            cold.thaw(store)
    with pytest.raises(ValueError):
        cold.thaw(store)
    assert not store.available()
    assert advance(monkeypatch) == new
    assert cold.upgrade(store)["frozen"]
    assert cold.upgrade(store)["schema"] == new
    assert cold.thaw(store)["companies"] == 1
    with store.control() as db:
        proof = [
            r["health"]
            for r in observe.snapshot(db, store)
            if r["component"] in ("backup", "restore")
        ]
        assert proof == ["degraded", "degraded"]
    replay = web.request("agenda", owner, form)
    assert replay["result"] == original["result"] and replay["visits"] == original["visits"]
    with store.company(key) as db:
        assert db.execute("SELECT count(*) FROM rehearsal_edition").fetchone() == (0,)


def test_signed_target_refuses_another_edition_or_a_late_start(web, monkeypatch):
    web.signup()
    store = web.store
    assert sealed(store, monkeypatch)
    with monkeypatch.context() as other:
        advance(other, fail=True)
        with pytest.raises(ValueError):
            cold.upgrade(store)

    class Later(datetime):
        @classmethod
        def now(cls, zone):
            return datetime.now(UTC) + timedelta(minutes=16)

    with monkeypatch.context() as future:
        advance(future)
        future.setattr(cold, "datetime", Later)
        with pytest.raises(ValueError):
            cold.upgrade(store)
    assert not cold.thaw(store)["frozen"]


def test_drain_preserves_ingress_without_reopening_or_sending_old_jobs(line):
    store = line.store
    with operating(line) as (key, owner, _, service, run):
        line.emit(key)
        assert cold.drain(store) == dict(paused=1, retirements=1, signups=0, open_costs=0)
        assert not cold.drain(store)["paused"]
        switch(line, owner, status=409)
        user = line.web.login("empresa@registro.test")
        line.web.request(
            "account/signup",
            user,
            dict(name="Reserva", vertical="beleza", operation=uuid4().hex),
            403,
        )
        line.emit(key, text="Segunda mensagem")
        with pytest.raises(BlockingIOError):
            cold.freeze(store)
        assert run.flush_revocations() == 1
        assert cold.drain(store)["retirements"] == 0
        assert not service.runtime.command(key, "status")["active"]
    assert cold.freeze(store)["companies"] == 1
    assert cold.thaw(store)["frozen"] is False and not store.draining()
    assert line.web.request("channel", owner)["state"] == "paused"
    thread = line.web.request("inbox", owner)[0]["id"]
    messages = line.web.request("inbox/" + thread, owner)["messages"]
    assert len(messages) == 2 and {r["state"] for r in messages} == {"held"}
    assert not line.sent


def test_guard_rejects_replaced_target_and_a_recreated_barrier(web, monkeypatch):
    web.signup()
    store = web.store
    sealed(store, monkeypatch)
    ticket = store.root / "upgrade.json"
    original = ticket.read_bytes()
    ticket.write_bytes(original.replace(b'"companies":', b'"unexpected":'))
    with pytest.raises(ValueError):
        cold.thaw(store)
    ticket.write_bytes(original)
    marker = store.root / "FREEZE"
    marker.rename(store.root / "old")
    assert not store.available()
    with pytest.raises(ValueError), cold.lease(store):
        pass
    marker.write_bytes(b"maintenance\n")
    marker.chmod(0o600)
    advance(monkeypatch)
    with pytest.raises(ValueError):
        cold.upgrade(store)
    with pytest.raises(ValueError):
        cold.thaw(store)
    assert not store.available()


def test_a_fault_in_one_migration_rolls_back_the_whole_business_transaction(web, monkeypatch):
    from psycopg.errors import DivisionByZero

    key, _ = web.signup()
    store = web.store
    original = storage.stamp("company")
    sealed(store, monkeypatch, fail=True)
    advance(monkeypatch, fail=True)
    for _ in range(2):
        with pytest.raises(DivisionByZero):
            cold.upgrade(store)
        with cold.inspect(
            store, key, source={"company": len(original), "core": len(cold.editions()["core"])}
        ) as db:
            assert db.execute("SELECT to_regclass('public.rehearsal_edition')").fetchone() == (
                None,
            )
            assert (
                db.execute("SELECT version,digest FROM tribel_schema ORDER BY version").fetchall()
                == original
            )
        with pytest.raises(ValueError):
            cold.thaw(store)


def test_service_locks_use_read_only_state(line):
    with operating(line) as (key, _, _, _, _):
        folder, _ = line.store.location(key)
        with (
            line.store.effect_fence(key),
            pytest.raises(BlockingIOError),
            line.store.effect_fence(key),
        ):
            pytest.fail("Uma segunda operação simultânea entrou na mesma empresa")
        assert not (folder / "effect.lock").exists()
        assert not (line.store.root / "dispatch.lock").exists()


def test_bootstrap_is_not_an_upgrade_even_with_operator_access(web, monkeypatch):
    key, _ = web.signup()
    store = web.store
    before = archive.schema_id()
    with monkeypatch.context() as future:
        advance(future)
        with pytest.raises(ValueError):
            provision.bootstrap(store.root)
        with pytest.raises(ValueError):
            provision.prepare(store, key)
    assert cold.freeze(store)["schema"] == before
    with pytest.raises(ValueError):
        provision.bootstrap(store.root)
    assert cold.thaw(store)["schema"] == before


def test_failed_publication_does_not_leave_an_empty_or_replaceable_barrier(store, monkeypatch):
    from rj_studio_ai.tribel import archive_data

    barrier = store.root / "FREEZE"

    def fail(source, target):
        assert source.read_bytes() == b"maintenance\n" and not target.exists()
        raise InterruptedError

    with monkeypatch.context() as p:
        p.setattr(archive_data, "publish", fail)
        with pytest.raises(InterruptedError):
            cold.freeze(store)
    assert not barrier.exists() and store.available()
    assert cold.freeze(store)["frozen"]
    with pytest.raises(FileExistsError):
        archive_data.durable(barrier, b"replacement")
    assert barrier.read_bytes() == b"maintenance\n"
    assert not cold.thaw(store)["frozen"]


def test_failed_permission_publication_can_thaw_the_unmodified_build(web, monkeypatch):
    from rj_studio_ai.tribel import archive_data

    web.signup()
    original = archive_data.publish

    def fail(source, target):
        if target.name == "upgrade.json":
            raise InterruptedError
        return original(source, target)

    monkeypatch.setattr(archive_data, "publish", fail)
    with pytest.raises(InterruptedError):
        sealed(web.store, monkeypatch)
    assert not web.store.available() and not (web.store.root / "upgrade.json").exists()
    assert cold.thaw(web.store)["companies"] == 1


def test_permissions_are_checked_again_on_both_sides_of_the_barrier(web):
    from psycopg import sql

    from rj_studio_ai.livia_pg import cluster

    a, _ = web.signup()
    b, _ = web.signup("outra@exemplo.test")
    store = web.store
    first, second = [sql.Identifier(cluster.credentials(*store.location(k))[0]) for k in (a, b)]
    with cluster.owner() as db:
        db.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(first, second))
        try:
            with pytest.raises(ValueError):
                cold.freeze(store)
        finally:
            db.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM {}").format(first, second))
    assert store.available() and cold.freeze(store)["frozen"]
    name, _ = cluster.credentials(*store.location(b))
    with cluster.owner(name) as db:
        db.execute(sql.SQL("GRANT UPDATE ON whatsapp_accounts TO {}").format(second))
    with pytest.raises(ValueError):
        cold.thaw(store)
    assert not store.available()
    with cluster.owner(name) as db:
        db.execute(sql.SQL("REVOKE UPDATE ON whatsapp_accounts FROM {}").format(second))
    assert not cold.thaw(store)["frozen"]


def test_cold_inventory_checks_roles_outside_the_local_installation(store, tmp_path):
    from psycopg import sql
    from tribel_lab import platform

    from rj_studio_ai.livia_pg import cluster

    protected = cluster.credentials(*store.location("control"))[0]
    with platform(tmp_path) as other, cluster.owner() as db:
        role = sql.Identifier(cluster.credentials(*other.location("control"))[0])
        name = sql.Identifier(protected)
        db.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(name, role))
        try:
            with pytest.raises(ValueError):
                cold.freeze(store)
        finally:
            db.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM {}").format(name, role))
        assert store.available() and cold.freeze(store)["frozen"]
        with cluster.owner(protected) as protected_db:
            protected_db.execute(sql.SQL("GRANT SELECT ON tenants TO {}").format(role))
        try:
            with pytest.raises(ValueError):
                cold.thaw(store)
        finally:
            with cluster.owner(protected) as protected_db:
                protected_db.execute(sql.SQL("REVOKE SELECT ON tenants FROM {}").format(role))
        assert not store.available() and not cold.thaw(store)["frozen"]


def test_drain_waits_for_a_signup_that_passed_its_last_guard(web, monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from rj_studio_ai.tribel import directory

    entered, release = Event(), Event()

    def suspended():
        entered.set()
        assert release.wait(5)
        return uuid4()

    user = web.login("recepcao@somente.test")
    form = dict(name="Atelie", vertical="beleza", operation=uuid4().hex)
    monkeypatch.setattr(directory, "uuid4", suspended)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(web.request, "account/signup", user, form)
        try:
            assert entered.wait(3)
            second = pool.submit(cold.drain, web.store)
            end = time.monotonic() + 3
            while time.monotonic() < end:
                with web.store.control() as db:
                    waiting = db.execute("""SELECT 1 FROM pg_locks
                         WHERE database=(SELECT oid FROM pg_database
                            WHERE datname=current_database())
                         AND locktype='advisory' AND objid=722106 AND NOT granted""").fetchone()
                if waiting or second.done():
                    break
                time.sleep(0.01)
            assert waiting and not second.done() and web.store.draining()
        finally:
            release.set()
        assert first.result()["state"] == "pending"
        assert second.result()["signups"] == 1
    with pytest.raises(ValueError):
        cold.freeze(web.store)
    assert provision.provision_one(web.store)
    assert cold.drain(web.store)["signups"] == 0
    assert cold.freeze(web.store)["frozen"]
    assert not cold.thaw(web.store)["frozen"]


def test_complete_lost_retirement_after_all_services_stopped(line, monkeypatch, capsys):
    import json

    from tribel_lab import authority, permit, signed_business

    from rj_studio_ai.tribel import activation, command, runtime

    store = line.store
    key, owner, _ = signed_business(line)
    argv = ["--root", str(store.root), "retire-drain"]
    with authority(store.instance) as service:
        with pytest.raises(activation.Blocked):
            activation.finish_drain(store, service.runtime)
        with activation.Run(store, service.runtime, client=line.client) as run:
            switch(line, owner)
            permit(line, key, service)
            assert run.activate(key)
            line.emit(key, text="Mensagem que deve permanecer retida")
            assert cold.drain(store)["retirements"] == 1
            with pytest.raises(BlockingIOError):
                activation.finish_drain(store, service.runtime)
            service.fail = "retire"
            assert run.flush_revocations() == 0
        with pytest.raises(ValueError):
            cold.freeze(store)
        count = service.count
        with monkeypatch.context() as m:

            def prohibited(*args, **kwargs):
                pytest.fail("A retirement started a dispatcher")

            m.setattr(activation.Run, "__enter__", prohibited)
            m.setattr(runtime, "remote", lambda *args: service.runtime)
            m.setattr(service.runtime, "close", lambda: None)
            capsys.readouterr()
            assert command.main(argv) == 1
            assert json.loads(capsys.readouterr().out) == dict(
                retired=0, retirements=1, unavailable=0
            )
            assert cold.drain(store)["retirements"] == 1
            service.fail = None
            assert command.main(argv) == 0
            assert json.loads(capsys.readouterr().out) == dict(
                retired=1, retirements=0, unavailable=0
            )
            assert command.main(argv) == 0
            assert json.loads(capsys.readouterr().out) == dict(
                retired=0, retirements=0, unavailable=0
            )
        assert service.count == count + 2
        assert not service.runtime.command(key, "status")["active"]
        with store.control() as db:
            assert not db.execute("SELECT 1 FROM dispatch_boot").fetchone()
            assert not db.execute("SELECT 1 FROM revocations WHERE handled_at IS NULL").fetchone()
        with store.company(key) as db:
            assert db.execute("SELECT state FROM whatsapp_entries").fetchall() == [("held",)]
            assert not db.execute("SELECT 1 FROM whatsapp_attempts").fetchone()
        assert store.draining() and not line.sent
        assert cold.freeze(store)["companies"] == 1
        with pytest.raises(HTTPException):
            activation.finish_drain(store, service.runtime)
        assert not cold.thaw(store)["frozen"] and not store.draining()
        assert line.web.request("channel", owner)["state"] == "paused"
        assert not line.sent
