"""Privileged, out of the HTTP process. No request accepts a DSN or database name."""

import fcntl
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

from nacl.secret import Aead
from psycopg import sql

from rj_studio_ai.livia_pg import agenda, agenda_chat, cluster, crm, driver, memory, tasks, turn

from .archive_data import durable
from .policy import seed
from .storage import CONTROL, Storage, directory, event, revisions, stamp


@contextmanager
def operator(root):
    directory(root)
    path = root / "provision.lock"
    create = 0 if os.path.lexists(path) else os.O_CREAT | os.O_EXCL
    with os.fdopen(os.open(path, os.O_NOFOLLOW | os.O_RDONLY | create, 0o600), "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _schema(db, store, key, kind, email, create, upgrade):
    has_stamp = db.execute("SELECT to_regclass('public.tribel_schema')").fetchone()[0]
    if not has_stamp:
        if not create:
            raise ValueError("Identidade anterior ausente. Recuperação necessária.")
        if db.execute("SELECT 1 FROM pg_tables WHERE schemaname='public' LIMIT 1").fetchone():
            raise ValueError("Banco ocupado. A importação exige um destino V7 em quarentena.")
        if kind != "control":
            turn.migrate_private(db)
            agenda.migrate(db)
            agenda_chat.migrate(db)
            crm.migrate(db)
            memory.migrate(db)
            tasks.migrate(db)
            db.execute(
                """INSERT INTO agenda_control(singleton,manager,zone,revision)
                        VALUES(1,%s,'America/Sao_Paulo',1)""",
                (email,),
            )
        db.execute("""CREATE TABLE tribel_schema(
                     version int PRIMARY KEY, digest text NOT NULL, installation text NOT NULL,
                     tenant text NOT NULL)""")
    expected = stamp(kind)
    before = db.execute(
        "SELECT version,digest,installation,tenant FROM tribel_schema ORDER BY version"
    ).fetchall()
    if (not create and not before) or before != [
        (n, d, store.instance, key) for n, d in expected[: len(before)]
    ]:
        raise ValueError("Outra plataforma, empresa ou revisão.")
    if (
        has_stamp
        and not upgrade
        and (len(before) != len(expected) or (kind != CONTROL and not driver.current_schema(db)))
    ):
        raise ValueError("Estrutura divergente. Use a atualização em manutenção.")
    for number, digest, script in revisions(kind)[len(before) :]:
        db.execute(script)
        db.execute(
            "INSERT INTO tribel_schema VALUES(%s,%s,%s,%s)", (number, digest, store.instance, key)
        )
    if kind == CONTROL:
        seed(db)
    else:
        if has_stamp and upgrade:
            driver.migrate(db)
        if not driver.current_schema(db):
            raise ValueError("Estrutura de operação divergente. Recuperação necessária.")


def prepare(store, key, email=None, *, initial=False, restore=None, quarantine=None, upgrade=None):
    if upgrade is not None:
        from . import archive, maintenance
        from .archive_data import check
        from .storage import private

        check(
            not initial
            and not upgrade.closed
            and os.path.samestat(os.fstat(upgrade.fileno()), (store.root / "initialized").stat())
        )
        ticket = archive.verify(
            private(store.root / "key"), "maintenance", store.root / "upgrade.json"
        )
        check(
            ticket["instance"] == store.instance
            and ticket["barrier"] == maintenance.barrier(store)
            and ticket["target"] == archive.schema_id()
            and (key == CONTROL or key in ticket["companies"])
        )
    elif not initial and not store.available():
        raise ValueError("Instalação em manutenção.")
    if (restore is None) != (quarantine is None):
        raise ValueError("A restauração exige reserva do cluster.")
    folder, kind = store.location(key)
    if initial:
        folder.mkdir(mode=0o700, exist_ok=True)
    directory(folder)
    marker = folder / "initialized"
    create = initial and not marker.exists() and not marker.is_symlink()
    if not create:
        store.verify(key)

    def initialize(db):
        if restore is not None and (
            not create
            or not (store.root / "QUARANTINE").is_file()
            or db.execute(
                "SELECT 1 FROM pg_class WHERE relnamespace='public'::regnamespace LIMIT 1"
            ).fetchone()
        ):
            raise ValueError("A recuperação exige outro banco, vazio e em quarentena.")
        _schema(db, store, key, kind, email, create, upgrade is not None)
        if restore is not None:
            restore(db)

    def restrict(db, role):
        # In the same transaction as the GRANTs, on every migration.
        db.execute(sql.SQL("REVOKE INSERT, UPDATE, DELETE ON tribel_schema FROM {}").format(role))
        audit = sql.Identifier("admin_events" if kind == CONTROL else "company_events")
        db.execute(sql.SQL("REVOKE UPDATE, DELETE ON {} FROM {}").format(audit, role))
        if kind == CONTROL:
            # Historical import proofs can only be written by the cold operator.
            db.execute(
                sql.SQL(
                    "REVOKE INSERT, UPDATE, DELETE ON origin_imports, transition_events FROM {}"
                ).format(role)
            )
            db.execute(
                sql.SQL(
                    "REVOKE UPDATE, DELETE ON platform_receipts, reconciliations, "
                    "commercial_history, model_reservations, model_results, model_adjustments, "
                    "channel_audit "
                    "FROM {}"
                ).format(role)
            )
            db.execute(sql.SQL("REVOKE INSERT, UPDATE, DELETE ON model_costs FROM {}").format(role))
        else:
            db.execute(
                sql.SQL(
                    "REVOKE INSERT, UPDATE, DELETE ON inherited_calendar, "
                    "inherited_revocations, inherited_receipts, origin_proof FROM {}"
                ).format(role)
            )
            db.execute(
                sql.SQL(
                    "REVOKE UPDATE, DELETE ON case_proposals, case_decisions, "
                    "operation_receipts, whatsapp_events, whatsapp_receipts, "
                    "whatsapp_aliases, whatsapp_resolutions, whatsapp_accounts, "
                    "whatsapp_checks FROM {}"
                ).format(role)
            )

    cluster.provision_db(
        folder,
        kind,
        initialize,
        permissions=restrict,
        create=create,
        quarantine=quarantine,
    )
    if create:
        durable(marker, store.marker(key))
    store.verify(key)


def bootstrap(root: Path, slots=12, *, fresh=False):
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    with operator(root):
        initial = not (root / "key").exists()
        if fresh and not initial:
            raise ValueError("A pasta da plataforma já está ocupada.")
        if initial:
            if any(p.name != "provision.lock" for p in root.iterdir()):
                raise ValueError("Não recriar a chave sobre uma instalação.")
            durable(root / "key", secrets.token_bytes(Aead.KEY_SIZE))
            (root / "companies").mkdir(mode=0o700)
        store = Storage(root, slots)
        prepare(store, CONTROL, initial=initial)
        return store


def provision_one(store):
    """Pick a verified signup. A crash before commit leaves the same job pending."""
    with operator(store.root), store.control() as db:
        row = db.execute("""SELECT t.id,p.email FROM tenants t JOIN principals p ON p.id=t.creator
                JOIN memberships m ON m.principal=p.id AND m.tenant=t.id
                WHERE state='pending' AND p.enabled AND p.verified_at IS NOT NULL
                AND m.enabled AND m.role='owner'
                AND (t.blocked_until IS NULL OR t.blocked_until<now())
                ORDER BY t.created_at LIMIT 1 FOR UPDATE OF t SKIP LOCKED
                FOR SHARE OF m,p""").fetchone()
        if not row:
            return False
        key = row["id"]
        try:
            prepare(store, key, row["email"], initial=True)
            with store.company(key) as company:
                if company.execute("SELECT manager FROM agenda_control").fetchall() != [
                    (row["email"],)
                ]:
                    raise ValueError("Gerência divergente")
        except Exception:
            db.execute(
                """UPDATE tenants SET blocked_until=now()+interval '5 minutes',
                       failures=failures+1 WHERE id=%s""",
                (key,),
            )
            event(db, "provisioner", "provision.failed", tenant=key)
            return False
        db.execute(
            """UPDATE tenants SET state='trial',provisioned_at=now(),
                   revision=revision+1,blocked_until=NULL WHERE id=%s""",
            (key,),
        )
        event(db, "provisioner", "provision.completed", tenant=key)
        return True
