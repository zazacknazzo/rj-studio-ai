"""Provision only the private local pilot cluster. Never accept a DSN over HTTP."""

import os
import re
import secrets
from contextlib import nullcontext
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[3] / ".local"
LOCAL = dict(
    host="127.0.0.1",
    port=int(os.getenv("LIVIA_PG_PORT", "55432")),
    connect_timeout=4,
    sslmode="disable",
)
if os.getenv("LIVIA_COMPOSE") == "1":
    LOCAL.update(host="postgres", port=5432)


def owner(database="postgres"):
    path = ROOT / "pg-owner"
    if path.is_symlink() or path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid():
        raise PermissionError()
    return psycopg.connect(
        **LOCAL,
        dbname=database,
        user="postgres",
        password=path.read_text().strip(),
        autocommit=True,
    )


def credentials(folder, key, create=False):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", key):
        raise ValueError()
    folder.mkdir(exist_ok=True, mode=0o700, parents=True)
    if folder.is_symlink() or folder.stat().st_mode & 0o077:
        raise PermissionError()
    path = folder / ("db-" + key)
    if create and not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "w") as f:
            f.write("lv_" + secrets.token_hex(12) + "\n" + secrets.token_hex(32))
    if path.is_symlink() or path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid():
        raise PermissionError()
    name, password = path.read_text().splitlines()
    if not re.fullmatch("lv_[a-f0-9]{24}", name):
        raise ValueError()
    return name, password


def dsn_for(folder, key):
    name, password = credentials(folder, key)
    return make_conninfo(**LOCAL, dbname=name, user=name, password=password)


def provision_db(folder, key, migrate, *, permissions=None, create=True, quarantine=None):
    name, password = credentials(folder, key, create=create)
    role = sql.Identifier(name)
    with owner() if quarantine is None else nullcontext(quarantine) as db:
        if quarantine is None:
            db.execute("SET lock_timeout='5s'")
            db.execute("SELECT pg_advisory_lock(261725)")
        elif (
            not create
            or not db.execute("""SELECT 1 FROM pg_locks
             WHERE pid=pg_backend_pid() AND locktype='advisory' AND classid=0
               AND objid=261725 AND objsubid=1 AND granted AND mode='ExclusiveLock'
               AND current_database()='postgres' AND inet_server_addr() IS NULL
               AND current_setting('listen_addresses')=''""").fetchone()
        ):
            raise ValueError("Quarentena sem reserva exclusiva.")
        exists = db.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (name,)).fetchone()
        if quarantine is not None:
            if (
                exists
                or db.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone()
            ):
                raise ValueError("Conflito na quarentena.")
            db.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role))
        elif not exists:
            if not create:
                raise ValueError("Papel ausente. Recuperação necessária.")
            db.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(password))
            )
        if not db.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone():
            if not create:
                raise ValueError("Banco ausente. Recuperação necessária.")
            db.execute(sql.SQL("CREATE DATABASE {}").format(role))
        db.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(role))
        db.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(role, role))
        with owner(name) as local, local.transaction():
            local.execute("SET LOCAL lock_timeout='5s'")
            local.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            migrate(local)
            local.execute(
                sql.SQL(
                    "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO {}"
                ).format(role)
            )
            local.execute(
                sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(role)
            )
            if local.execute("SELECT to_regclass('public.publications')").fetchone()[0]:
                local.execute(sql.SQL("REVOKE UPDATE,DELETE ON publications FROM {}").format(role))
            for table in ("livia_schema", "alembic_version", "livia_import"):
                if local.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0]:
                    local.execute(
                        sql.SQL("REVOKE INSERT,UPDATE,DELETE ON {} FROM {}").format(
                            sql.Identifier(table), role
                        )
                    )
            if permissions is not None:
                permissions(local, role)
    return dsn_for(folder, key)
