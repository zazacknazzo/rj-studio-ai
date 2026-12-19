"""PostgreSQL migrations and the small SQL dialect boundary used by the S3 core."""

import re
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files
from types import SimpleNamespace

import psycopg

from rj_studio_ai.persistence import PersistenceUnavailable

MIGRATIONS = ("schema001.sql",)


def revisions():
    for number, filename in enumerate(MIGRATIONS, 1):
        script = files(__package__).joinpath(filename).read_text(encoding="utf8")
        yield number, sha256(script.encode()).hexdigest(), script


def migrate(db: psycopg.Connection, *, ycloud=False):
    """Owner only. Apply the entire revision or leave the previous version untouched."""
    with db.transaction():
        if not db.execute("SELECT pg_try_advisory_xact_lock(405261)").fetchone()[0]:
            raise PersistenceUnavailable("Empresa em uso")
        tables = {
            row[0]
            for row in db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        }
        if tables and (
            "livia_schema" not in tables
            or "accounts" in tables
            or ("livia_channel" in tables) != ycloud
        ):
            raise PersistenceUnavailable("Banco dedicado obrigatório")
        db.execute("SET LOCAL search_path = public")
        db.execute(
            "CREATE TABLE IF NOT EXISTS livia_schema "
            "(version integer PRIMARY KEY, digest text NOT NULL)"
        )
        applied = db.execute("SELECT version, digest FROM livia_schema ORDER BY version").fetchall()
        plan = list(revisions())
        if applied != [v[:2] for v in plan[: len(applied)]]:
            raise PersistenceUnavailable("Revisão PostgreSQL divergente")
        for number, digest, script in plan[len(applied) :]:
            db.execute(script)
            db.execute("INSERT INTO livia_schema VALUES (%s,%s)", (number, digest))


def current_schema(db):
    applied = db.execute("SELECT version,digest FROM livia_schema ORDER BY version")
    plan = list(revisions())
    if applied.fetchall() != [item[:2] for item in plan]:
        return False
    required = set(re.findall(r"^CREATE TRIGGER (\w+)", plan[0][2], re.MULTILINE))
    enabled = {
        row[0]
        for row in db.execute(
            "SELECT tgname FROM pg_trigger JOIN pg_class ON tgrelid=pg_class.oid "
            "WHERE NOT tgisinternal AND tgenabled='O' "
            "AND relnamespace='public'::regnamespace"
        )
    }
    return bool(required) and required <= enabled


def open_store_session(dsn, *, ycloud=False):
    """Acquire exactly one long-lived writer per dedicated database, never a pool."""
    db = None
    try:
        db = psycopg.connect(
            dsn,
            autocommit=True,
            options="-c search_path=public -c lock_timeout=5000 -c statement_timeout=10000",
        )
        scope = db.execute(
            "SELECT current_user=current_database() AND current_user ~ '^lv_[a-f0-9]{24}$' "
            "AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb) "
            "AND NOT has_schema_privilege('public', 'CREATE') "
            "AND NOT EXISTS (SELECT 1 FROM pg_class WHERE relnamespace='public'::regnamespace "
            "AND relowner=pg_roles.oid) FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if scope != (True,) or not current_schema(db):
            raise PersistenceUnavailable("Papel ou revisão incompatível")
        if not db.execute("SELECT pg_try_advisory_lock(405261)").fetchone()[0]:
            raise PersistenceUnavailable("Empresa em uso")
        if db.execute("SELECT to_regclass('public.livia_channel') IS NOT NULL").fetchone() != (
            ycloud,
        ):
            raise PersistenceUnavailable("Canal incompatível")
        return db
    except (psycopg.Error, PersistenceUnavailable):
        if db is not None:
            db.close()
        raise PersistenceUnavailable("PostgreSQL indisponível ou escopo incorreto") from None


@lru_cache(maxsize=256)
def statement(source: str):
    # Only internal SQL templates cross this boundary. Values stay bound, never interpolated.
    query = source.strip()
    if query.startswith("INSERT OR IGNORE INTO "):
        query = query.replace("INSERT OR IGNORE", "INSERT", 1) + " ON CONFLICT DO NOTHING"
    if query.startswith("INSERT INTO operational_events "):
        query += " RETURNING id"
    if query == "SELECT conversation_id,opaque_id FROM conversation_operation_ids":
        query += " ORDER BY conversation_id"
    query = (
        query.replace("? IS NULL", "?::text IS NULL")
        .replace("IS NOT ?", "IS DISTINCT FROM ?")
        .replace(
            "submission_started_at IS NOT NULL)=?", "submission_started_at IS NOT NULL)::int=?"
        )
        .replace(
            "revision = revision + 1,", "revision = conversation_automation_controls.revision + 1,"
        )
        .replace(
            "MAX(updated_at, excluded.updated_at)",
            "GREATEST(conversation_automation_controls.updated_at, excluded.updated_at)",
        )
        .replace("MAX(updated_at,?)", "GREATEST(updated_at,?)")
        .replace("MIN(observations,", "LEAST(telnyx_ingress_rejections.observations,")
        .replace("%", "%%")
        .replace("?", "%s")
    )
    return query


class Transaction:
    """One store transaction. Its caller owns the lock, rollback and witness publication."""

    def __init__(self, db):
        self._db = db
        self.changed = False
        self.aborted = False

    def execute(self, query, params=()):
        if self.aborted:
            raise PersistenceUnavailable("Transação encerrada")
        if query in ("BEGIN IMMEDIATE", "BEGIN"):
            # PgStore already acquired exclusive writer ownership and started the transaction.
            return
        sql = statement(query)
        cursor = self._db.execute(sql, tuple(int(v) if type(v) is bool else v for v in params))
        if cursor.rowcount > 0 and cursor.statusmessage.startswith(("UPDATE", "INSERT", "DELETE")):
            self.changed = True
        if sql.startswith("INSERT INTO operational_events "):
            return SimpleNamespace(lastrowid=cursor.fetchone()[0])
        return cursor

    def executemany(self, query, params):
        for row in params:
            self.execute(query, row)

    def rollback(self):
        self.aborted = True
