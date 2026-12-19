"""Dedicated PostgreSQL session per company with the S3 witness and processing core."""

import re
from contextlib import contextmanager
from datetime import UTC, datetime
from itertools import count
from threading import RLock
from types import SimpleNamespace

import psycopg

from rj_studio_ai.channel_lifecycle import apply_pending_lifecycle
from rj_studio_ai.generation_pause import apply_pending_human_pauses
from rj_studio_ai.livia_local.companies import private, private_file
from rj_studio_ai.livia_local.company_store import CompanyProfile, CompanyStore
from rj_studio_ai.persistence import PersistenceUnavailable

from .driver import Transaction, revisions


class PgStore(CompanyStore):
    _telnyx_egress_quarantined = True
    _telnyx_request_signer = None
    _active = None

    def __init__(self, dsn, folder, key, channel, settings):
        if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", key) or not channel:
            raise ValueError("Escopo obrigatório")
        private(folder)
        self.witness = folder.parent / f"witness-{key}"
        self.pause_file = folder / "PAUSA"
        self.journal = SimpleNamespace(lock=RLock())
        self.running = False
        self.channel = channel
        self.operator = f"{key}-operator"
        self.settings = settings
        self.profile = CompanyProfile(key, settings)
        self.nonce = None
        if self.witness.exists() or self.witness.is_symlink():
            private_file(self.witness)
            self.nonce = self.read_witness()
        try:
            self._db = psycopg.connect(
                dsn,
                autocommit=True,
                options="-c search_path=public -c lock_timeout=5000 -c statement_timeout=10000",
            )
        except psycopg.Error:
            raise PersistenceUnavailable("PostgreSQL indisponível") from None
        try:
            self.initialize()
        except BaseException:
            self.close()
            raise

    def initialize(self):
        with self._db.transaction():
            self._initialize()

    def _initialize(self):
        scope = self._db.execute(
            "SELECT current_user=current_database() AND current_user ~ '^lv_[a-f0-9]{24}$' "
            "AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb) "
            "AND NOT has_schema_privilege('public', 'CREATE') "
            "AND NOT EXISTS (SELECT 1 FROM pg_class WHERE relnamespace='public'::regnamespace "
            "AND relowner=pg_roles.oid) FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        if scope != (True,) or not self.migrations_are_current():
            raise PersistenceUnavailable("Papel ou revisão incompatível")
        if not self._db.execute("SELECT pg_try_advisory_lock(405261)").fetchone()[0]:
            raise PersistenceUnavailable("Empresa em uso")
        with self._connect() as db:
            if self.nonce is None:
                if db.execute(
                    "SELECT 1 FROM local_company UNION ALL SELECT 1 FROM conversations "
                    "UNION ALL SELECT 1 FROM inbound_event_receipts LIMIT 1"
                ).fetchone():
                    raise PersistenceUnavailable("Sem testemunha local")
                db.execute("INSERT INTO local_company VALUES (?,0,0,0,'')", (self.channel,))
            now = datetime.now(UTC).isoformat()
            apply_pending_human_pauses(db, timestamp=now)
            apply_pending_lifecycle(db, now)
            self.paused, self.revision, self.used = db.execute(
                "SELECT paused,revision,used FROM local_company"
            ).fetchone()
            if self.used >= self.settings.limit:
                self.suppress_waiting(db)

    def migrations_are_current(self):
        applied = self._db.execute("SELECT version,digest FROM livia_schema ORDER BY version")
        return applied.fetchall() == [item[:2] for item in revisions()]

    def is_writable(self):
        try:
            with self._connect() as db:
                db.execute("UPDATE local_company SET used=used")
                db.rollback()
        except PersistenceUnavailable:
            return False
        return True

    def close(self):
        with self.journal.lock:
            self.running = False
            self.permit = None
            self._db.close()

    @contextmanager
    def _connect(self, timeout_seconds=None):
        # One RLock serializes the pump and UI. The session advisory lock excludes a
        # second store process. A lost session is never transparently reconnected.
        with self.journal.lock:
            if self._active is not None:
                yield self._active
                return
            try:
                with self._db.transaction():
                    db = self._active = Transaction(self._db)
                    if timeout_seconds is not None:
                        ms = max(1, min(5000, int(timeout_seconds * 1000)))
                        self._db.execute("SELECT set_config('lock_timeout', %s, true)", (str(ms),))
                    if self.nonce is not None:
                        self.verify(db)
                    yield db
                    if db.aborted:
                        raise psycopg.Rollback()
                    if db.changed:
                        if self.nonce is not None:
                            self.verify(db)
                        self.advance(db)
            except (OSError, psycopg.Error):
                raise PersistenceUnavailable("Transação PostgreSQL indisponível") from None
            finally:
                self._active = None

    def _contact_number(self, address):
        if re.fullmatch(r"\+00000000[0-9]{3,}", address):
            number = int(address[9:])
            if number > 0 and address == f"+00000000{number:03d}":
                return number
        return None

    def _can_start(self, count):
        return True

    def _new_contact(self, known):
        for number in count(1):
            address = f"+00000000{number:03d}"
            if address not in known:
                return address
