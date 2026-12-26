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

from .driver import Transaction, current_schema, open_store_session


class PgStore(CompanyStore):
    native_conversation = True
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
        self._db = open_store_session(dsn)
        try:
            self.initialize()
        except BaseException:
            self.close()
            raise

    def _delivery_blocks_successor(self):
        # Only CompanyCapture can prove a terminal refusal without any remote side
        # effect. Never retry that message. A later inbound gets a fresh turn.
        gate = super()._delivery_blocks_successor()
        if not getattr(self, "local_capture", False) or not self.channel.startswith("simulation-"):
            return gate
        return f"""({gate}) AND NOT coalesce((
            predecessor_delivery.state='failed' AND predecessor_delivery.status_conflict=0
            AND predecessor_delivery.safe_error_code='provider_permanent'
            AND predecessor_delivery.accepted_at IS NULL
            AND predecessor_delivery.provider_message_id IS NULL
            AND predecessor_delivery.provider_channel_id=(SELECT channel FROM local_company)
            AND EXISTS (SELECT 1 FROM delivery_attempts da
                WHERE da.outbound_delivery_id=predecessor_delivery.id
                AND da.outcome='failed' AND da.safe_error_code='provider_permanent')
        ),false)"""

    def load_recent_context_history(self, **kwargs):
        from .history import visible_history

        return visible_history(self, **kwargs)

    def initialize(self):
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
        return current_schema(self._db)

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

    def _get_or_create_inbound(self, connection, message, timestamp):
        inbound = super()._get_or_create_inbound(connection, message, timestamp)
        if getattr(self, "local_capture", False):
            from . import crm

            crm.observe(self, connection, inbound)
        return inbound

    def finalize_delivery(self, **kwargs):
        if not getattr(self, "local_capture", False):
            return super().finalize_delivery(**kwargs)
        from . import crm_leads
        from .agenda_catalog import offers

        with self._connect() as db:
            applied = super().finalize_delivery(**kwargs)
            if applied:
                crm_leads.accepted(
                    db, kwargs["delivery_id"], offers(self.profile.edition), self.profile.version
                )
            return applied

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

    def reserve(self):
        if not hasattr(self, "interactive") or self.interactive:
            return super().reserve()
        with self.journal.lock, self._connect() as db:
            super().reserve()
            db.execute("UPDATE private_usage SET simulated=simulated+1")

    def attach_diagnoses(self, chats):
        with self._connect() as db:
            drafts = dict(
                db.execute(
                    "SELECT opaque_id,d.revision FROM private_drafts d "
                    "JOIN conversation_operation_ids i "
                    "ON i.conversation_id=d.conversation"
                ).fetchall()
            )
            for chat in chats:
                if chat["id"] in drafts:
                    chat["draft_revision"] = drafts[chat["id"]]
            tickets = dict(
                db.execute("""
                SELECT m.id,t.ticket FROM private_turns t JOIN messages m
                ON m.id=t.inbound OR m.in_reply_to_message_id=t.inbound
                """).fetchall()
            )
            if not tickets:
                return
            for chat in chats:
                rows = db.execute(
                    """
                    SELECT m.id FROM messages m JOIN conversation_operation_ids ids
                    ON ids.conversation_id=m.conversation_id
                    LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id
                    WHERE ids.opaque_id=? AND (m.direction='inbound' OR d.state='accepted')
                    ORDER BY m.created_at,m.id""",
                    (chat["id"],),
                ).fetchall()
                messages = [m for m in chat["messages"] if m["author"] != "Você"]
                for m, (key,) in zip(messages, rows, strict=True):
                    if key in tickets:
                        m["diagnosis"] = tickets[key]

    def authorize_delivery_submission(self, **kwargs):
        with self.journal.lock:
            if hasattr(self, "interactive"):
                with self._connect() as db:
                    row = db.execute(
                        """
                        SELECT t.version,t.control,m.in_reply_to_message_id
                        FROM outbound_deliveries d
                        JOIN messages m ON m.id=d.outbound_message_id
                        LEFT JOIN private_turns t ON t.inbound=m.in_reply_to_message_id
                        WHERE d.id=? AND d.owner_token=? AND d.state='sending'
                        AND d.submission_started_at IS NULL""",
                        (kwargs["delivery_id"], kwargs["owner_token"]),
                    ).fetchone()
                    stale = (
                        row
                        and row[0] is not None
                        and row[:2]
                        != (
                            self.profile.version if row[0] > 0 else -self.profile.revision,
                            self.revision,
                        )
                    )
                    if row and getattr(self, "local_capture", False):
                        from .agenda_chat import current_delivery

                        stale = (
                            stale
                            or row[0] is None
                            or (row[0] > 0 and not current_delivery(db, row[2]))
                        )
                    if stale:
                        db.execute(
                            """
                            UPDATE outbound_deliveries SET state='cancelled',
                            owner_token=NULL,lease_expires_at=NULL,updated_at=?,
                            safe_error_code='superseded_before_submission' WHERE id=?
                            """,
                            (datetime.now(UTC).isoformat(), kwargs["delivery_id"]),
                        )
                        return False
            return super().authorize_delivery_submission(**kwargs)
