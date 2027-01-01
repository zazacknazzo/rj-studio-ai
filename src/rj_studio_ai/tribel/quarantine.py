"""Rebuild a whole snapshot or one business in a new, socket-only PG17 cluster."""

import os
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from psycopg.rows import tuple_row

from rj_studio_ai.livia_pg import cluster, driver

from . import archive, archive_data, inbox, provision
from .archive_data import check, write
from .storage import CONTROL, Storage, directory, identity_guard, stamp


def inventory(db, names):
    check(
        db.execute("SELECT inet_server_addr(),current_setting('listen_addresses')").fetchone()
        == (None, "")
    )
    databases = {
        name
        for (name,) in db.execute(
            "SELECT datname FROM pg_database WHERE NOT datistemplate AND datname<>'postgres'"
        )
    }
    roles = dict(
        db.execute("""SELECT rolname,rolcanlogin FROM pg_roles
           WHERE rolname<>'postgres' AND left(rolname,3)<>'pg_'""").fetchall()
    )
    check(databases == names and roles == dict.fromkeys(names, False))


def contain(db, key):
    if key == CONTROL:
        # Preserve financial history, original grants and verification evidence.
        # Kill live credentials, pending challenges and all dispatch authority.
        db.execute("DELETE FROM sessions")
        db.execute("DELETE FROM challenges")
        db.execute("DELETE FROM dispatch_boot")
        db.execute("DELETE FROM heartbeat")
        db.execute("""UPDATE channels SET revision=revision+1,state=CASE
                WHEN state IN ('awaiting','retired') THEN 'retired' ELSE 'paused' END,
            challenge=NULL,challenge_until=NULL,wake_at=NULL,worker=NULL,expires_at=now()""")
        db.execute("""UPDATE tenants SET state='quarantine',revision=revision+1,
                   effective_revision=revision+1""")
        db.execute("UPDATE memberships SET revision=revision+1")
        db.execute("""INSERT INTO admin_events(actor,event)
                  VALUES('restore','recovery.quarantine')""")
        return
    for (channel,) in db.execute("SELECT DISTINCT channel FROM whatsapp_threads").fetchall():
        inbox.hold_queue(db, dict(id=channel), "recovery.review", recover=True)
    db.execute("""UPDATE whatsapp_threads SET pending=NULL,revision=revision+1,history_after=
        coalesce((SELECT max(id) FROM whatsapp_entries WHERE thread=whatsapp_threads.id),0)""")
    db.execute("""UPDATE company_settings SET revision=revision+1,simulation_revision=NULL,
           simulation_policy=NULL,reviewed_by=NULL,reviewed_at=NULL""")
    db.execute("""INSERT INTO company_events(actor,event)
                  VALUES('restore','recovery.quarantine')""")


def rebuild(store, key, folder, meta, reservation, *, containment=contain):
    def restore(db):
        with db.cursor(row_factory=tuple_row) as c:
            archive_data.load(c, folder, meta)
            kind = CONTROL if key == CONTROL else "company"
            check(
                c.execute("""SELECT version,digest,installation,tenant FROM tribel_schema
                       ORDER BY version""").fetchall()
                == [(v, h, store.instance, key) for v, h in stamp(kind)]
            )
            if key != CONTROL:
                check(driver.current_schema(db) and identity_guard(db))
            containment(db, key)

    provision.prepare(
        store, key, "recovery@invalid.test", initial=True, restore=restore, quarantine=reservation
    )
    return sum(t["rows"] for t in meta["tables"].values())


def destination(target):
    from .archive_data import outside

    target = Path(target)
    outside(target)
    check(target.is_absolute() and target == target.resolve() and not os.path.lexists(target))
    directory(target.parent)
    check(Path(cluster.LOCAL["host"]).is_absolute())
    with cluster.owner() as probe:
        inventory(probe, set())
    return target


def restore(vault, snapshot_id, escrow, spool, target, *, tenant=None):
    """Compatibility entry for the local lab. Remote storage must pass through handover."""
    check(not vault.external)
    tick = monotonic()
    target = destination(target)
    vault.separate(target)
    with archive.download(vault, snapshot_id, escrow, spool, tenant=tenant) as (
        folder,
        key,
        index,
        plan,
    ):
        repository = archive.repository_seal(key, vault, folder)
        return rebuild_cluster(
            target,
            folder,
            key,
            index,
            plan,
            dict(
                snapshot=snapshot_id,
                partial=tenant is not None,
                repository=repository,
                external=False,
            ),
            tick,
        )


def rebuild_cluster(target, folder, key, index, plan, source, tick):
    with cluster.owner() as reservation:
        check(reservation.execute("SELECT pg_try_advisory_lock(261725)").fetchone()[0])
        inventory(reservation, set())
        target.mkdir(mode=0o700)
        write(target / "FREEZE", b"restore\n")
        write(target / "QUARANTINE", b"reconciliation required\n")
        (target / "companies").mkdir(mode=0o700)
        store = Storage(target, quarantine_key=key)
        check(index["instance"] == store.instance)
        rows = 0
        with provision.operator(store.root):
            for part, meta in sorted(plan.items(), key=lambda item: item[0] == CONTROL):
                rows += rebuild(store, part, folder / part / "data", meta, reservation)
        names = {cluster.credentials(*store.location(part))[0] for part in plan}
        check(len(names) == len(plan))
        inventory(reservation, names)
        result = dict(
            format=archive.FORMAT,
            instance=store.instance,
            snapshot=source["snapshot"],
            partial=source["partial"],
            schema=archive.schema_id(),
            repository=source["repository"],
            external=source["external"],
            companies=len(plan) - int(CONTROL in plan),
            coverage=archive.coverage(store, plan),
            started=index["started"],
            verified_at=datetime.now(UTC).isoformat(),
            seconds=round(monotonic() - tick, 3),
            rows=rows,
            quarantined=True,
        )
        archive_data.durable(target / "proof.json", archive.signed(key, "restore", result))
        return result
