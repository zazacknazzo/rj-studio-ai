"""Rebuild a whole snapshot or one business in a new, socket-only PG17 cluster."""

import os
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from psycopg import sql
from psycopg.rows import tuple_row

from rj_studio_ai.livia_pg import cluster

from . import archive, archive_data, inbox, provision
from .archive_data import check, write
from .storage import CONTROL, Storage, directory, stamp


def empty_cluster():
    check(Path(cluster.LOCAL["host"]).is_absolute())
    with cluster.owner() as db:
        check(
            db.execute("SELECT inet_server_addr(),current_setting('listen_addresses')").fetchone()
            == (None, "")
        )
        check(
            not db.execute("""SELECT 1 FROM pg_database WHERE NOT datistemplate
             AND datname<>'postgres' UNION ALL SELECT 1 FROM pg_roles
             WHERE rolname LIKE 'lv\\_%' LIMIT 1""").fetchone()
        )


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
    db.execute("UPDATE company_settings SET simulation_revision=NULL")
    db.execute("""INSERT INTO company_events(actor,event)
                  VALUES('restore','recovery.quarantine')""")


def rebuild(store, key, folder, meta):
    def restore(db):
        with db.cursor(row_factory=tuple_row) as c:
            archive_data.load(c, folder, meta)
            kind = CONTROL if key == CONTROL else "company"
            check(
                c.execute("""SELECT version,digest,installation,tenant FROM tribel_schema
                       ORDER BY version""").fetchall()
                == [(v, h, store.instance, key) for v, h in stamp(kind)]
            )
            contain(db, key)

    provision.prepare(store, key, "recovery@invalid.test", initial=True, restore=restore)
    name, _ = cluster.credentials(*store.location(key))
    with cluster.owner() as db:
        # Even if somebody copies the connection file away from FREEZE, its
        # ordinary application role cannot log in to the recovered database.
        db.execute(sql.SQL("ALTER ROLE {} NOLOGIN").format(sql.Identifier(name)))
    return sum(t["rows"] for t in meta["tables"].values())


def restore(vault, snapshot_id, escrow, spool, target, *, tenant=None):
    tick = monotonic()
    target = Path(target)
    check(target.is_absolute() and target == target.resolve() and not os.path.lexists(target))
    directory(target.parent)
    empty_cluster()
    with archive.download(vault, snapshot_id, escrow, spool, tenant=tenant) as (
        folder,
        key,
        index,
        plan,
    ):
        target.mkdir(mode=0o700)
        write(target / "FREEZE", b"restore\n")
        write(target / "QUARANTINE", b"reconciliation required\n")
        write(target / "key", key)
        (target / "companies").mkdir(mode=0o700)
        store = Storage(target)
        check(index["instance"] == store.instance)
        rows = 0
        with provision.operator(store.root):
            empty_cluster()
            for part, meta in sorted(plan.items(), key=lambda item: item[0] == CONTROL):
                rows += rebuild(store, part, folder / part / "data", meta)
        result = dict(
            format=archive.FORMAT,
            instance=store.instance,
            snapshot=snapshot_id,
            partial=tenant is not None,
            schema=archive.schema_id(),
            companies=len(plan) - int(CONTROL in plan),
            started=index["started"],
            verified_at=datetime.now(UTC).isoformat(),
            seconds=round(monotonic() - tick, 3),
            rows=rows,
            quarantined=True,
        )
        write(target / "proof.json", archive.signed(key, "restore", result))
        return result
