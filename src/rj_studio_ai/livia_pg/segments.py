"""PostgreSQL simulation only. One canonical reply, append-only capture journal.

The normal runner claims and submits the first bubble. The remaining bubbles
exist only here. They are never eligible for any production transport.
"""

from datetime import UTC, datetime, timedelta
from hashlib import sha256

from rj_studio_ai.automation_operations import automation_state
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_local.company_store import CompanyCapture
from rj_studio_ai.persistence import DeliveryState, PersistenceUnavailable
from rj_studio_ai.providers.base import OutboundPermanentError
from rj_studio_ai.providers.waha import is_waha_opt_out


def install_segments(db):
    """Only in a dedicated, offline simulation, before granting DML to the app."""
    if db.execute("SELECT to_regclass('public.livia_channel')").fetchone()[0]:
        raise PersistenceUnavailable("Canal real incompatível com captura")
    db.execute("""
        CREATE TABLE IF NOT EXISTS capture_segments (
            delivery bigint REFERENCES outbound_deliveries(id), position int,
            inbound bigint NOT NULL REFERENCES messages(id), segment_id text UNIQUE NOT NULL,
            body text NOT NULL CHECK(length(trim(body))>0), total int NOT NULL,
            editorial bigint NOT NULL, revision bigint NOT NULL,
            PRIMARY KEY(delivery,position), UNIQUE(inbound,position),
            CHECK(total BETWEEN 1 AND 3 AND position BETWEEN 1 AND total)
        );
        CREATE TABLE IF NOT EXISTS capture_submissions (
            segment_id text PRIMARY KEY REFERENCES capture_segments(segment_id), at text NOT NULL
        );
        CREATE TABLE IF NOT EXISTS capture_results (
            segment_id text PRIMARY KEY REFERENCES capture_segments(segment_id), at text NOT NULL,
            state text NOT NULL CHECK(state IN ('accepted','failed','unknown','cancelled')),
            receipt text UNIQUE, reason text,
            CHECK((receipt IS NOT NULL)=(state='accepted'))
        );
        CREATE OR REPLACE FUNCTION immutable_capture() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'immutable synthetic capture';
        END;
        $$;
    """)
    for table in ("capture_segments", "capture_submissions", "capture_results"):
        db.execute(
            f"CREATE OR REPLACE TRIGGER immutable_capture BEFORE UPDATE OR DELETE "
            f"ON {table} FOR EACH ROW EXECUTE FUNCTION immutable_capture()"
        )


def _finish(db, segment_id, state, now, receipt=None, reason=None):
    db.execute(
        "INSERT INTO capture_results VALUES (?,?,?,?,?)",
        (segment_id, now.isoformat(), state, receipt, reason),
    )


def _cancel(db, delivery, reason, now):
    # No attempt to recall an already marked submission.
    db.execute(
        """
        INSERT INTO capture_results
        SELECT s.segment_id,?,'cancelled',NULL,? FROM capture_segments s
        LEFT JOIN capture_submissions a USING(segment_id)
        LEFT JOIN capture_results r USING(segment_id)
        WHERE s.delivery=? AND a.at IS NULL AND r.at IS NULL
    """,
        (now.isoformat(), reason, delivery),
    )


def _block(db, delivery):
    # Core ordering and operator controls already understand unresolved conflicts.
    db.execute("UPDATE outbound_deliveries SET status_conflict=1 WHERE id=?", (delivery,))


def _recover(db, now):
    for delivery, segment_id in db.execute("""
        SELECT s.delivery,s.segment_id FROM capture_submissions a
        JOIN capture_segments s USING(segment_id) LEFT JOIN capture_results r USING(segment_id)
        WHERE r.at IS NULL
    """).fetchall():
        _finish(db, segment_id, "unknown", now, reason="restart_after_marker")
        _block(db, delivery)
    for (delivery,) in db.execute("""
        SELECT DISTINCT s.delivery FROM capture_segments s
        LEFT JOIN capture_results r USING(segment_id) WHERE r.at IS NULL
    """).fetchall():
        _cancel(db, delivery, "restart", now)
        _cancel_first(db, delivery, now)


def _cancel_first(db, delivery, now):
    stamp = now.isoformat()
    db.execute(
        """
        UPDATE delivery_attempts SET outcome='failed',safe_error_code='capture_cancelled',
        completed_at=? WHERE outbound_delivery_id=? AND outcome='started' AND EXISTS (
          SELECT 1 FROM outbound_deliveries WHERE id=? AND submission_started_at IS NULL)
    """,
        (stamp, delivery, delivery),
    )
    db.execute(
        """
        UPDATE outbound_deliveries SET state='cancelled',owner_token=NULL,
        lease_expires_at=NULL,next_attempt_at=NULL,updated_at=?,safe_error_code='capture_cancelled'
        WHERE id=? AND state IN ('sending','pending','retryable') AND submission_started_at IS NULL
    """,
        (stamp, delivery),
    )


def _turn(db, delivery):
    return db.execute(
        """
        SELECT i.id,i.provider_message_id,i.conversation_id,i.recipient_address,
               v.customer_address,p.automation_revision,ids.opaque_id,d.state,
               o.body
        FROM outbound_deliveries d JOIN messages o ON o.id=d.outbound_message_id
        JOIN messages i ON i.id=o.in_reply_to_message_id
        JOIN conversations v ON v.id=i.conversation_id
        JOIN conversation_operation_ids ids ON ids.conversation_id=v.id
        JOIN message_processing p ON p.inbound_message_id=i.id
        WHERE d.id=? AND d.provider='synthetic' AND d.handoff_token IS NULL
        AND i.provider='synthetic' AND o.provider='synthetic' AND v.provider='synthetic'
        AND o.conversation_id=v.id AND p.state='completed' AND d.status_conflict=0
        AND i.recipient_address=d.provider_channel_id AND v.customer_address=d.recipient_address
    """,
        (delivery,),
    ).fetchone()


def _identity(store, turn, bodies, position):
    # Committing the entire ordered plan also binds the suffix to the prefix.
    payload = [store.operator, store.revision, store.profile.version, turn[:7], bodies, position]
    return sha256(canonical(payload).encode()).hexdigest()


def _batch(db, inbound):
    return db.execute(
        """
        SELECT body,created_at FROM messages WHERE id=? OR id IN (
          SELECT member_id FROM waha_message_batches WHERE leader_id=?)
    """,
        (inbound, inbound),
    ).fetchall()


def _reserved(db):
    # Count legacy replies once. Retain consumed and cancelled reservations conservatively.
    return db.execute("""
        SELECT COUNT(*) FROM outbound_deliveries d
        LEFT JOIN capture_segments s ON s.delivery=d.id WHERE d.provider='synthetic'
    """).fetchone()[0]


class CapturePlans:
    submission_limit = None
    _plans_installed = False

    def open_captures(self, db):
        self._plans_installed = bool(
            db.execute("SELECT to_regclass('public.capture_segments')").fetchone()[0]
        )
        if self._plans_installed:
            self._capture_receipts = {}
            now = datetime.now(UTC)
            self._expire_ambiguous_delivery_claims(db, now.isoformat())
            _recover(db, now)

    def _funded(self, db, *, extra=0):
        limit = self.settings.limit if self.submission_limit is None else self.submission_limit
        return (
            type(limit) is int
            and self.used <= self.settings.limit
            and _reserved(db) + extra <= limit
        )

    def _forgotten(self, db, inbound):
        memory = getattr(self, "relationship_memory", None)
        return memory is not None and memory.forgotten(db, inbound)

    def _allows(self, count):
        return (
            self.commercial is True
            and type(self.segment_limit) is int
            and 1 <= count <= self.segment_limit <= 3
        )

    def complete_generation(self, *, segments=(), plan_version=None, **kwargs):
        if not self._plans_installed or kwargs.get("delivery_state") != DeliveryState.PENDING:
            return super().complete_generation(**kwargs)
        with self._connect(kwargs.get("lock_timeout")) as db:
            inbound = kwargs["inbound_message_id"]
            veto = (
                self._forgotten(db, inbound)
                or not self._funded(db, extra=1)
                or any(is_waha_opt_out(body) for body, _ in _batch(db, inbound))
                or (segments and plan_version != self.profile.version)
            )
            split = (
                not veto
                and self._allows(len(segments))
                and not kwargs.get("handoff_reason")
                and not kwargs.get("appointment_intake")
                and " ".join(segments) == kwargs["reply_body"]
                and self._funded(db, extra=len(segments))
            )
            if split:
                kwargs["reply_body"] = segments[0]
            if not super().complete_generation(**kwargs):
                return False
            if not split and not veto:
                if not segments or kwargs.get("handoff_reason") or kwargs.get("appointment_intake"):
                    return True
                segments = (kwargs["reply_body"],)
            delivery = db.execute(
                """
                SELECT d.id FROM outbound_deliveries d
                JOIN messages o ON o.id=d.outbound_message_id WHERE o.in_reply_to_message_id=?
            """,
                (inbound,),
            ).fetchone()[0]
            if veto:
                _cancel_first(db, delivery, datetime.now(UTC))
                return True
            turn = _turn(db, delivery)
            if not turn:
                raise PersistenceUnavailable("Plano sem vínculo")
            for i, body in enumerate(segments, 1):
                db.execute(
                    "INSERT INTO capture_segments VALUES (?,?,?,?,?,?,?,?)",
                    (
                        delivery,
                        i,
                        inbound,
                        _identity(self, turn, segments, i),
                        body,
                        len(segments),
                        plan_version,
                        turn[5],
                    ),
                )
            if turn[7] != "pending":
                _cancel(db, delivery, "superseded", datetime.now(UTC))
            return True

    def _eligible(self, db, delivery, position, segment_id):
        turn = _turn(db, delivery)
        if not turn or not self.delivery_enabled():
            return False
        rows = db.execute(
            """
            SELECT s.body,s.total,r.state FROM capture_segments s
            LEFT JOIN capture_results r USING(segment_id) WHERE s.delivery=? ORDER BY s.position
        """,
            (delivery,),
        ).fetchall()
        bodies = [row[0] for row in rows]
        control = automation_state(db, turn[6])
        return (
            turn[7] == ("sending" if position == 1 else "accepted")
            and not self._forgotten(db, turn[0])
            and turn[3] == self.channel
            and self._contact_number(turn[4])
            and turn[8] == bodies[0]
            and len(rows) == rows[0][1]
            and _identity(self, turn, bodies, position) == segment_id
            and all(r[2] == "accepted" for r in rows[: position - 1])
            and all(r[2] is None for r in rows[position - 1 :])
            and not any(
                control[k]
                for k in ("paused", "handoff_active", "unresolved_delivery", "in_flight_possible")
            )
            and control["revision"] == turn[5]
            and self._allows(len(rows))
            and self._funded(db)
            and not any(is_waha_opt_out(body) for body, _ in _batch(db, turn[0]))
            and not db.execute(
                """
                SELECT 1 FROM messages m WHERE m.direction='inbound' AND m.conversation_id=?
                AND m.id>? AND NOT EXISTS(SELECT 1 FROM waha_message_batches b
                                          WHERE b.leader_id=? AND b.member_id=m.id)
            """,
                (turn[2], turn[0], turn[0]),
            ).fetchone()
        )

    def authorize_delivery_submission(self, **kwargs):
        if not self._plans_installed:
            return super().authorize_delivery_submission(**kwargs)
        delivery = kwargs["delivery_id"]
        now = kwargs.get("now") or datetime.now(UTC)
        with self.journal.lock:
            with self._connect() as db:
                first = db.execute(
                    "SELECT segment_id FROM capture_segments WHERE delivery=? AND position=1",
                    (delivery,),
                ).fetchone()
                if not self._funded(db) or (
                    first and not self._eligible(db, delivery, 1, first[0])
                ):
                    _cancel(db, delivery, "invalidated", now)
                    _cancel_first(db, delivery, now)
                    return False
                if not super().authorize_delivery_submission(**kwargs):
                    return False
                if first:
                    db.execute(
                        "INSERT INTO capture_submissions VALUES (?,?)", (first[0], now.isoformat())
                    )
                self.permit = None
            self.permit = (kwargs["message"], self.nonce, first[0] if first else None)
            return True

    def finalize_delivery(self, **kwargs):
        if not self._plans_installed:
            return super().finalize_delivery(**kwargs)
        delivery = kwargs["delivery_id"]
        now = kwargs.get("now") or datetime.now(UTC)
        with self._connect() as db:
            first = db.execute(
                "SELECT segment_id FROM capture_segments WHERE delivery=? AND position=1",
                (delivery,),
            ).fetchone()
            if first:
                marked = db.execute(
                    "SELECT 1 FROM capture_submissions a JOIN capture_segments s USING(segment_id) "
                    "JOIN outbound_deliveries d ON d.id=s.delivery "
                    "WHERE a.segment_id=? AND d.submission_started_at IS NOT NULL "
                    "AND d.owner_token=? AND d.state='sending'",
                    (first[0], kwargs["owner_token"]),
                ).fetchone()
                if not marked:
                    return False
                if kwargs["outcome"] == DeliveryState.ACCEPTED and (
                    not kwargs.get("provider_message_id")
                    or self._capture_receipts.get(first[0]) != kwargs["provider_message_id"]
                ):
                    return False
                self._capture_receipts.pop(first[0], None)
                self.permit = None
            if first and kwargs["outcome"] == DeliveryState.RETRYABLE:
                kwargs.update(outcome=DeliveryState.UNKNOWN, retry_at=None, retry_exhausted=False)
            if not super().finalize_delivery(**kwargs):
                return False
            if first:
                state = kwargs["outcome"].value
                _finish(db, first[0], state, now, kwargs.get("provider_message_id"))
                if state != "accepted":
                    _cancel(db, delivery, state, now)
            return True

    def has_work(self):
        if super().has_work():
            return True
        if not self._plans_installed:
            return False
        with self._connect() as db:
            return bool(
                db.execute(
                    "SELECT 1 FROM capture_segments LEFT JOIN capture_results "
                    "USING(segment_id) WHERE state IS NULL LIMIT 1"
                ).fetchone()
            )

    def capture_next_segment(self, *, now=None):
        if not self._plans_installed:
            return
        from rj_studio_ai.rhythm import pause_seconds

        with self.journal.lock:
            now = now or datetime.now(UTC)
            with self._connect() as db:
                rows = db.execute("""
                    SELECT s.delivery,s.position,s.segment_id,s.body,d.state,prev.at,prev.state
                    FROM capture_segments s JOIN outbound_deliveries d ON d.id=s.delivery
                    LEFT JOIN capture_results result USING(segment_id)
                    LEFT JOIN capture_segments p ON s.delivery=p.delivery
                         AND p.position=s.position-1
                    LEFT JOIN capture_results prev ON p.segment_id=prev.segment_id
                    WHERE result.at IS NULL ORDER BY s.delivery,s.position
                """).fetchall()
                for delivery, pos, sid, body, state, accepted_at, previous in rows:
                    if state in ("unknown", "cancelled", "failed"):
                        _cancel(db, delivery, state, now)
                        continue
                    if pos == 1 or previous != "accepted":
                        continue
                    if not self._eligible(db, delivery, pos, sid):
                        _cancel(db, delivery, "invalidated", now)
                        continue
                    turn = _turn(db, delivery)
                    last = datetime.fromisoformat(accepted_at)
                    batch = _batch(db, turn[0])
                    since = (
                        max(at for _, at in batch)
                        if pos == 2
                        else db.execute(
                            """
                        SELECT r.at FROM capture_segments s JOIN capture_results r USING(segment_id)
                        WHERE s.delivery=? AND s.position=?
                    """,
                            (delivery, pos - 2),
                        ).fetchone()[0]
                    )
                    delay = pause_seconds(
                        elapsed=(last - datetime.fromisoformat(since)).total_seconds(),
                        urgent=any("urgente" in body.casefold() for body, _ in batch),
                    )
                    if now < last + timedelta(seconds=delay):
                        continue
                    message = OutboundMessage(self.channel, turn[4], body, submission_key=sid)
                    db.execute(
                        "INSERT INTO capture_submissions VALUES (?,?)", (sid, now.isoformat())
                    )
                    break
                else:
                    return
            self.permit = (message, self.nonce, sid)
            try:
                acceptance = CompanyCapture(self).send(message, timeout_seconds=2)
                receipt = acceptance.provider_message_id
                if not receipt or self._capture_receipts.get(sid) != receipt:
                    receipt = None
                outcome = "accepted" if receipt else "unknown"
            except OutboundPermanentError:
                outcome, receipt = "failed", None
            except Exception:
                outcome, receipt = "unknown", None
            finally:
                self._capture_receipts.pop(sid, None)
                self.permit = None
            with self._connect() as db:
                _finish(db, sid, outcome, now, receipt)
                if outcome != "accepted":
                    _block(db, delivery)
                    _cancel(db, delivery, outcome, now)
            return outcome

    def accepted_segments(self, db, conversation, *, before=None, cutoff=None, limit=None):
        if not self._plans_installed:
            return []
        return db.execute(
            """
            SELECT r.at,s.body,r.receipt,COALESCE((
                SELECT MAX(b.member_id) FROM waha_message_batches b WHERE b.leader_id=s.inbound
            ),s.inbound) FROM capture_segments s
            JOIN capture_results r USING(segment_id) JOIN messages i ON i.id=s.inbound
            WHERE i.conversation_id=? AND r.state='accepted' AND s.position>1
            AND s.inbound<? AND r.at>=? ORDER BY s.inbound DESC,s.position DESC LIMIT ?
        """,
            (conversation, before or 2**63 - 1, cutoff or "", limit),
        ).fetchall()
