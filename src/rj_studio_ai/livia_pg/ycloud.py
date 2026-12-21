"""PostgreSQL storage for the exact YCloudStore accepted by the strict transport."""

from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256

import psycopg
from psycopg import sql

from rj_studio_ai.application import MessageResponder
from rj_studio_ai.channel_lifecycle import apply_pending_lifecycle
from rj_studio_ai.generation_pause import apply_pending_human_pauses
from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_persona import institution
from rj_studio_ai.waha_safety import WahaSafetyError

from . import pilot
from .driver import Transaction, migrate, open_store_session


def migrate_channel(db):
    """Provision a separate channel database. Never convert an existing simulator."""
    with db.transaction():
        migrate(db, ycloud=True)
        db.execute(
            "CREATE TABLE IF NOT EXISTS livia_channel ("
            "singleton int PRIMARY KEY CHECK(singleton=1), binding text NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS livia_channel_traces ("
            "inbound_id bigint PRIMARY KEY REFERENCES messages(id), payload text NOT NULL)"
        )


def seal_query(db):
    # Deterministic full-content digest, including multiplicity and table boundaries.
    # Compute hashes in the server to keep customer text out of diagnostic output.
    tables = db.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
    ).fetchall()
    fragments = [
        sql.SQL(
            "SELECT {}::text AS relation, count(*) AS rows, "
            "sha256(convert_to(COALESCE(string_agg(h,'' ORDER BY h),''),'UTF8')) AS signature "
            "FROM (SELECT encode(sha256(convert_to(row_to_json(t)::text,'UTF8')),'hex') "
            "AS h FROM {} AS t) AS parts"
        ).format(sql.Literal(table), sql.Identifier(table))
        for (table,) in tables
    ]
    # SQLite's iterdump also sealed its DDL. Check the PG trigger bodies, constraints,
    # views and columns in the same snapshot. Sequence gaps on rollback are legitimate.
    fragments.append(
        sql.SQL("""
        SELECT '#ddl', 0, sha256(convert_to(string_agg(item, chr(10) ORDER BY item),'UTF8'))
        FROM (
            SELECT pg_get_triggerdef(t.oid) || t.tgenabled::text || pg_get_functiondef(t.tgfoid)
            FROM pg_trigger t JOIN pg_class c ON t.tgrelid=c.oid
            WHERE c.relnamespace='public'::regnamespace AND NOT t.tgisinternal
            UNION ALL SELECT conrelid::regclass::text || pg_get_constraintdef(oid)
            FROM pg_constraint WHERE connamespace='public'::regnamespace
            UNION ALL SELECT indexdef FROM pg_indexes WHERE schemaname='public'
            UNION ALL SELECT viewname || definition FROM pg_views WHERE schemaname='public'
            UNION ALL SELECT c.relname || ':' || a.attname || ':' || a.atttypid::regtype::text
                || a.attnotnull::text || a.attidentity::text
                || COALESCE(pg_get_expr(d.adbin,d.adrelid),'')
            FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
            LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
            WHERE c.relnamespace='public'::regnamespace AND c.relkind='r'
                AND a.attnum > 0 AND NOT a.attisdropped
        ) AS definitions(item)
    """)
    )
    return sql.SQL(" UNION ALL ").join(fragments) + sql.SQL(" ORDER BY relation")


class SealedChannel:
    def __init__(self, dsn, journal, settings, profile, gate):
        from .gateway import require_gate

        require_gate(profile, gate)
        self.gate = gate
        self.allow_native = gate.restricted and getattr(settings, "allow_native_replies", False)
        self.journal = journal
        self.profile = profile
        self.db = open_store_session(dsn, ycloud=True)
        self.binding = sha256(
            canonical(
                [
                    journal.scope,
                    settings.ycloud_phone,
                    settings.ycloud_waba_id,
                    self.db.info.dbname,
                    gate.binding,
                ]
            ).encode()
        ).hexdigest()

    def permitted(self, *, audio=False):
        return self.gate.permitted(audio=audio)

    def fence(self):
        return self.gate.lock

    def _seal(self):
        digest = sha256()
        counts = {}
        for name, n, signature in self.db.execute(self._query):
            counts[name] = n
            digest.update(name.encode() + b"\x00" + signature)
        return digest.hexdigest(), counts

    def initialize(self):
        with self.journal.lock:
            self.journal.refresh()
            self._query = seal_query(self.db)
            with self.connect(boot=True) as db:
                now = datetime.now(UTC).isoformat()
                apply_pending_human_pauses(db, timestamp=now)
                apply_pending_lifecycle(db, now)
            self.journal.change("boot")

    @contextmanager
    def connect(self, timeout_seconds=None, *, boot=False):
        # Same prepare/commit/checkpoint ordering as WahaConversationStore. The
        # journal is kept outside PostgreSQL. A missing checkpoint blocks boot.
        with self.journal.lock:
            self.journal.refresh()
            after = None
            try:
                with self.db.transaction():
                    self.db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                    if timeout_seconds is not None:
                        ms = max(1, min(5000, int(timeout_seconds * 1000)))
                        self.db.execute("SELECT set_config('lock_timeout',%s,true)", (str(ms),))
                    tx = Transaction(self.db)
                    before, counts = self._seal()
                    if boot and self.journal.db_digest is None:
                        if any(n for name, n in counts.items() if name != "livia_schema"):
                            raise WahaSafetyError("unsealed_existing_database")
                        tx.execute("INSERT INTO livia_channel VALUES (1,?)", (self.binding,))
                    elif before != self.journal.db_digest or tx.execute(
                        "SELECT binding FROM livia_channel"
                    ).fetchall() != [(self.binding,)]:
                        raise WahaSafetyError("database_restore_or_tamper")
                    yield tx
                    if tx.aborted:
                        raise psycopg.Rollback()
                    if tx.changed:
                        after, _ = self._seal()
                        self.journal.append({"kind": "prepare", "digest": after})
                if after is not None:
                    self.journal.append({"kind": "checkpoint", "digest": after})
                    self.journal._state()
            except (psycopg.Error, OSError):
                raise WahaSafetyError("ycloud_storage_unavailable") from None

    def get(self):
        return self.profile.snapshot(allow_native=self.allow_native)

    def trace(self, scope, inbound_id, data):
        if scope != self.journal.scope:
            raise WahaSafetyError("trace_scope_mismatch")
        with self.connect() as db:
            db.execute(
                "INSERT INTO livia_channel_traces VALUES (?,?)",
                (inbound_id, canonical(data)),
            )

    def close(self):
        self.db.close()


class ChannelResponder(MessageResponder):
    def process_persisted(self, message, **kwargs):
        # Recheck durable work before loading the profile or calling a model.
        settings = self._store.settings
        if (settings.ycloud_operation_mode == "private" or self._store.pg.gate.restricted) and (
            message.provider != "ycloud"
            or message.recipient_address != settings.ycloud_phone
            or not pilot.includes(settings, message.customer_address)
            or (
                pilot.supervised(settings)
                and not self._store.journal.permits_generation(message.customer_address)
            )
            or (
                settings.ycloud_operation_mode == "private"
                and not settings.ycloud_authorized_at
                <= datetime.now(UTC)
                < settings.ycloud_authorized_until
            )
            or (settings.ycloud_operation_mode == "continuous" and not self._store.active())
        ):
            return None
        token = institution.set(self._store.pg.profile.name)
        try:
            return super().process_persisted(message, **kwargs)
        finally:
            institution.reset(token)
