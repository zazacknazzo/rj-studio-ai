"""Coordinated V7 maintenance. No application connection or implicit downgrade."""

import fcntl
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from rj_studio_ai.livia_pg import cluster, driver

from . import archive, archive_data, observe, privileges, provision
from .archive_data import check
from .storage import CONTROL, directory, identity_guard, private, stamp


def sync(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def fresh_cluster(expected):
    """A newly packaged deployment may resume only its own empty PostgreSQL."""
    check(expected and re.fullmatch("tribel-[a-f0-9]{24}", expected))
    with cluster.owner() as db:
        check(
            db.execute(
                """SELECT current_setting('server_version_num')::int / 10000=17
                  AND current_setting('cluster_name')=%s
                  AND NOT EXISTS(SELECT FROM pg_database WHERE datname NOT IN
                      ('postgres','template0','template1'))
                  AND NOT EXISTS(SELECT FROM pg_roles WHERE rolname<>'postgres'
                      AND left(rolname,3)<>'pg_')
                  AND NOT EXISTS(SELECT FROM pg_class WHERE relnamespace='public'::regnamespace)
                  """,
                (expected,),
            ).fetchone()
            == (True,)
        )


def initialize(root: Path):
    # An already initialized home must use the explicit cold upgrade.
    check(root.is_absolute() and root.resolve() == root)
    if os.path.lexists(root):
        directory(root)
        check(not any(root.iterdir()))
    return provision.bootstrap(root, fresh=True)


@contextmanager
def lease(store, *, exclusive=False):
    """Every packaged process holds a shared lease until its last request finishes."""
    marker = store.root / "initialized"
    store.verify(CONTROL)
    with marker.open("rb") as handle:
        mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        fcntl.flock(handle, mode | fcntl.LOCK_NB)
        check(os.path.samestat(os.fstat(handle.fileno()), marker.stat()))
        check(exclusive or store.available())
        yield handle


@contextmanager
def inspect(store, key, *, source=None, advanced=None):
    """Open with the local *application* role, read-only even behind the barrier."""
    store.verify(key)
    folder, kind = store.location(key)
    with psycopg.connect(
        cluster.dsn_for(folder, kind),
        options="-c default_transaction_read_only=on -c search_path=public "
        "-c lock_timeout=4000 -c statement_timeout=30000",
        row_factory=dict_row if key == CONTROL else psycopg.rows.tuple_row,
    ) as db:
        archive_data.idle(db, wait=True)
        db.rollback()
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        with db.cursor(row_factory=psycopg.rows.tuple_row) as cur:
            check(
                cur.execute("""SELECT current_user=current_database() AND rolcanlogin
                AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls)
                AND NOT has_schema_privilege('public','CREATE')
                AND pg_try_advisory_xact_lock(405261)
                FROM pg_roles WHERE rolname=current_user""").fetchone()
                == (True,)
            )
            privileges.verify(cur, kind)
            rows = cur.execute("""SELECT version,digest,installation,tenant
                       FROM tribel_schema ORDER BY version""").fetchall()
            expected = [(n, d, store.instance, key) for n, d in stamp(kind)]
            old = source[kind] if source else len(expected)
            check(rows and len(rows) in (old, len(expected)) and rows == expected[: len(rows)])
            versions = [(len(rows), old, len(expected))]
            if key != CONTROL:
                applied = cur.execute(
                    "SELECT version,digest FROM livia_schema ORDER BY version"
                ).fetchall()
                plan = [r[:2] for r in driver.revisions()]
                old = source["core"] if source else len(plan)
                check(
                    applied and len(applied) in (old, len(plan)) and applied == plan[: len(applied)]
                )
                versions.append((len(applied), old, len(plan)))
                check(identity_guard(db))
                if not source or len(applied) == len(plan):
                    check(driver.current_schema(db))
            if any(n != old for n, old, _ in versions):
                check(advanced is not None and all(n == last for n, _, last in versions))
                advanced.append(key)
        yield db
        archive_data.idle(db)


def quiet(db):
    check(
        not db.execute("""SELECT 1 FROM channels WHERE state IN ('active','requested')
            UNION ALL SELECT 1 FROM revocations WHERE handled_at IS NULL
            UNION ALL SELECT 1 FROM tenants WHERE state='pending'
            UNION ALL SELECT 1 FROM model_costs WHERE settled IS NULL
            LIMIT 1""").fetchone()
    )


def covered(store, db, *, backup=None):
    rows = {
        r["component"]: r
        for r in observe.snapshot(db, store, attestation=True)
        if r["component"] in ("backup", "restore") and r["health"] == "ok"
    }
    check(not db.execute("SELECT 1 FROM pending_imports LIMIT 1").fetchone())
    if backup is not None:
        check(len(rows) == 2)
        meta = dict(rows["backup"]["metrics"])
        meta.pop("auth")
        check(meta == backup)
        at = rows["backup"]["observed_at"]
        started = min(at, datetime.fromisoformat(rows["restore"]["metrics"]["started"]))
        keys = [item["id"] for item in db.execute("SELECT id FROM tenants")]
        expected = archive.coverage(store, keys)
        check(all(r["metrics"]["coverage"] == expected for r in rows.values()))
        check(
            not db.execute(
                "SELECT 1 FROM tenants WHERE provisioned_at IS NULL OR provisioned_at>%s LIMIT 1",
                (started,),
            ).fetchone()
        )
        return min(at + timedelta(minutes=15), rows["restore"]["observed_at"] + timedelta(days=7))


def quiet_company(db):
    check(
        not db.execute("""SELECT 1 FROM whatsapp_jobs WHERE state IN
            ('working','prepared','submitting','unknown')
          UNION ALL SELECT 1 FROM whatsapp_attempts WHERE settled_at IS NULL
          UNION ALL SELECT 1 FROM whatsapp_entries WHERE state IN
              ('queued','working','prepared','submitting','unknown') LIMIT 1""").fetchone()
    )


def inventory(store, *, source=None, advanced=None, target=None):
    with inspect(store, CONTROL, source=source, advanced=advanced) as db:
        quiet(db)
        if target:
            covered(store, db)
        members = db.execute("""SELECT t.id,p.email FROM tenants t JOIN principals p
             ON p.id=t.creator ORDER BY t.id""").fetchall()
        keys = {r["id"] for r in members}
        check(keys == {p.name for p in (store.root / "companies").iterdir()})
        names = {cluster.credentials(*store.location(part))[0] for part in [CONTROL, *keys]}
        check(len(names) == len(keys) + 1)
        privileges.databases(db, names)
        if not source:
            check(
                not db.execute("""SELECT 1 FROM transition_events WHERE state='reverted'
                   LIMIT 1""").fetchone()
            )
    for row in members:
        with inspect(store, row["id"], source=source, advanced=advanced) as db:
            check(db.execute("SELECT manager FROM agenda_control").fetchall() == [(row["email"],)])
            quiet_company(db)
    return sorted(keys)


def barrier(store):
    from .migration import frozen

    frozen(store)
    info = (store.root / "FREEZE").stat()
    return [info.st_ino, info.st_ctime_ns]


def drain(store):
    """Close owner requests first. Keep the worker alive to retire the old epochs."""
    from . import channels

    with lease(store):
        mark = store.root / "DRAIN"
        if not os.path.lexists(mark):
            archive_data.durable(mark, b"pausing\n")
            sync(store.root)
        check(private(mark) == b"pausing\n")
        with store.control() as db:
            # Let any signup that already passed the second DRAIN check commit
            # before reporting pending accounts. Later signups see the barrier.
            db.execute("SELECT pg_advisory_xact_lock(722106)")
            # Wait for in-flight activation transactions, including on a verified line.
            db.execute("SELECT id FROM channels ORDER BY id FOR UPDATE").fetchall()
            changed = db.execute("""UPDATE channels SET state='paused',wake_at=NULL,
                revision=revision+1 WHERE state IN ('requested','active') RETURNING *""").fetchall()
            for row in changed:
                channels.audit(db, "maintenance", row, "pause")
            pending = db.execute("""SELECT
                (SELECT count(*) FROM revocations WHERE handled_at IS NULL) AS retirements,
                (SELECT count(*) FROM model_costs WHERE settled IS NULL) AS open_costs,
                (SELECT count(*) FROM tenants WHERE state='pending') AS signups""").fetchone()
            return dict(paused=len(changed), **pending)


def editions():
    return {
        CONTROL: stamp(CONTROL),
        "company": stamp("company"),
        "core": [r[:2] for r in driver.revisions()],
    }


def freeze(store, *, target=None, vault=None, spool=None):
    with lease(store, exclusive=True) as handle:
        check(store.available())
        if target is not None:
            check(re.fullmatch(r"[0-9a-f]{64}", target) and target != archive.schema_id())
            check(vault is not None and spool is not None and vault.external)
            public = private(store.root / "transition.pub").decode("ascii")
            check(re.fullmatch(r"[0-9a-f]{64}", public))
        permit = store.root / "upgrade.json"
        check(not os.path.lexists(permit))
        with provision.operator(store.root):
            keys = inventory(store, target=target)
        if target:
            # A prior heartbeat is not enough. The entire backup must run while
            # no service can acquire a lease, after the final app transaction.
            store._thread.capture = handle
            try:
                proof = archive.backup(store, vault, spool)
            finally:
                del store._thread.capture
        with provision.operator(store.root):
            if target:
                check(keys == inventory(store, target=target))
                with inspect(store, CONTROL) as db:
                    until = covered(store, db, backup=proof)
                check(proof["companies"] == len(keys))
            archive_data.durable(store.root / "FREEZE", b"maintenance\n")
            if target:
                acceptance = dict(
                    instance=store.instance,
                    source=archive.schema_id(),
                    target=target,
                    sizes={k: len(rows) for k, rows in editions().items()},
                    companies=keys,
                    barrier=barrier(store),
                    at=datetime.now(UTC).isoformat(),
                    snapshot=proof["snapshot"],
                    repository=proof["repository"],
                    operator=public,
                    until=until.isoformat(),
                )
                archive_data.durable(
                    permit, archive.signed(private(store.root / "key"), "maintenance", acceptance)
                )
            sync(store.root)
            return dict(frozen=True, companies=len(keys), schema=archive.schema_id())


def prefix(ticket):
    import hashlib

    sizes = ticket["sizes"]
    history = []
    for kind, rows in editions().items():
        check(0 < sizes[kind] <= len(rows))
        history.append(rows[: sizes[kind]])
    check(hashlib.sha256(archive.canonical(history)).hexdigest() == ticket["source"])
    return sizes


def upgrade(store):
    with lease(store, exclusive=True) as handle, provision.operator(store.root):
        snapshot = barrier(store)
        ticket = archive.verify(
            private(store.root / "key"), "maintenance", store.root / "upgrade.json"
        )
        check(
            ticket["instance"] == store.instance
            and ticket["barrier"] == snapshot
            and ticket["target"] == archive.schema_id()
            and ticket["operator"] == private(store.root / "transition.pub").decode("ascii")
        )
        changed = []
        keys = inventory(store, source=prefix(ticket), advanced=changed)
        check(ticket["companies"] == keys)
        now = datetime.now(UTC)
        check(datetime.fromisoformat(ticket["at"]) <= now)
        # Expiry blocks a first migration. A partially committed upgrade can
        # still finish behind exactly the same barrier after an interruption.
        check(changed or now < datetime.fromisoformat(ticket["until"]))
        # The identity and revision of *every* database have passed preflight.
        # Individual migrations are atomic. An interruption leaves the barrier intact.
        for key in [CONTROL, *keys]:
            check(barrier(store) == snapshot)
            provision.prepare(store, key, upgrade=handle)
        check(inventory(store) == keys and barrier(store) == snapshot)
        return dict(frozen=True, companies=len(keys), schema=archive.schema_id())


def thaw(store):
    with lease(store, exclusive=True), provision.operator(store.root):
        snapshot = barrier(store)
        keys = inventory(store)
        check(barrier(store) == snapshot)
        permit = store.root / "upgrade.json"
        if os.path.lexists(permit):
            ticket = archive.verify(private(store.root / "key"), "maintenance", permit)
            check(
                ticket["instance"] == store.instance
                and ticket["barrier"] == snapshot
                and archive.schema_id() in (ticket["source"], ticket["target"])
            )
            check(ticket["companies"] == keys)
            permit.unlink()
        if store.draining():
            check(private(store.root / "DRAIN") == b"pausing\n")
            (store.root / "DRAIN").unlink()
        (store.root / "FREEZE").unlink()
        sync(store.root)
        return dict(frozen=False, companies=len(keys), schema=archive.schema_id())
