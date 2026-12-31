"""PostgreSQL storage for the exact YCloudStore accepted by the strict transport."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

import psycopg
from psycopg import sql

from rj_studio_ai.application import MessageResponder, RetryableWebhookError
from rj_studio_ai.channel_lifecycle import apply_pending_lifecycle
from rj_studio_ai.conversation_context import ConversationContextTooLarge
from rj_studio_ai.generation import GenerationFailure, GenerationTimeout
from rj_studio_ai.generation_pause import apply_pending_human_pauses
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.handoff import HandoffReason
from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_persona import institution
from rj_studio_ai.llm_decision import Intent, PlainReply
from rj_studio_ai.luna_finance import channel_request, paid_call
from rj_studio_ai.native_factual_guard import CORRECTIONS
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.waha_safety import WahaSafetyError
from rj_studio_ai.ycloud_policy import call_key, logical_identity

from . import interpret, owner_session, pilot
from .driver import Transaction, migrate, open_store_session
from .live_diagnosis import protect
from .luna import run_turn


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


def detach_delivered_appointment(db, customer, sender, now):
    """Upgrade a previously delivered C request under the sealed writer lock.

    Only detach the obsolete conversation stop. Keep the appointment, its proof,
    historical deliveries and every previous processing decision intact.
    """
    return db.execute(
        """
        UPDATE conversation_handoffs h SET active=0,released_at=?
        FROM appointment_intakes i JOIN conversations c ON c.id=i.conversation_id
        JOIN messages m ON m.id=i.last_inbound_message_id AND m.conversation_id=c.id
        JOIN livia_channel_traces t ON t.inbound_id=m.id
        JOIN messages o ON o.in_reply_to_message_id=m.id AND o.direction='outbound'
        JOIN outbound_deliveries d ON d.outbound_message_id=o.id
        WHERE h.conversation_id=c.id AND h.active=1
          AND h.reason_code='appointment_interest_collected'
          AND i.request_kind='interest' AND i.state='handoff'
          AND i.handoff_token=h.owner_token AND d.handoff_token=h.owner_token
          AND c.provider='ycloud' AND c.customer_address=? AND m.recipient_address=?
          AND d.provider_channel_id=m.recipient_address AND d.recipient_address=c.customer_address
          AND t.payload::jsonb->>'status'='approved'
          AND d.state IN ('delivered','read') AND d.status_conflict=0
          AND NOT EXISTS(SELECT 1 FROM conversation_automation_controls a
                         WHERE a.conversation_id=c.id AND a.paused=1)
        """,
        (now, customer, sender),
    ).rowcount


def seal(db, query):
    digest = sha256()
    counts = {}
    for name, n, signature in db.execute(query):
        counts[name] = n
        digest.update(name.encode() + b"\x00" + signature)
    return digest.hexdigest(), counts


class SealedChannel:
    def __init__(self, dsn, journal, settings, profile, gate):
        from .gateway import require_gate

        require_gate(profile, gate)
        self.desk = None
        self._active = None
        self.gate = gate
        self.settings = settings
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
        return seal(self.db, self._query)

    def initialize(self):
        with self.journal.lock:
            self.journal.refresh()
            if getattr(self.settings, "owner_persona", None) != self.journal.owner_persona or (
                self.journal.owner_binding and self.journal.owner_binding != self.binding
            ):
                raise WahaSafetyError("owner_workspace_mismatch")
            self._query = seal_query(self.db)
            with self.connect(boot=True) as db:
                now = datetime.now(UTC).isoformat()
                apply_pending_human_pauses(db, timestamp=now)
                apply_pending_lifecycle(db, now)
                s = self.settings
                # One-off migration, opt in to exactly the reviewed checkpoint.
                # Never release a future handoff on a routine restart.
                review = self.journal.path.with_name("reviewed-appointment.checkpoint")
                if (
                    self.journal.paused
                    and self.journal.db_digest
                    and review.is_file()
                    and review.read_text().strip() == self.journal.db_digest
                    and self.gate.restricted
                    and len(s.ycloud_participants) == 1
                    and not pilot.supervised(s)
                    and "catalog" in self.get()
                ):
                    detach_delivered_appointment(db, s.ycloud_participants[0], s.ycloud_phone, now)
            self.journal.change("boot")

    @contextmanager
    def connect(self, timeout_seconds=None, *, boot=False):
        # Same prepare/commit/checkpoint ordering as WahaConversationStore. The
        # journal is kept outside PostgreSQL. A missing checkpoint blocks boot.
        with self.journal.lock:
            if self._active is not None:
                # Only this lock holder can join the active transaction. Agenda
                # writes, CRM promotion and receipt have one journal checkpoint.
                yield self._active
                return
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
                    self._active = tx
                    try:
                        yield tx
                    finally:
                        self._active = None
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
        return self.profile.snapshot()

    def trace(self, scope, inbound_id, data):
        if scope != self.journal.scope:
            raise WahaSafetyError("trace_scope_mismatch")
        with self.connect() as db:
            db.execute(
                "INSERT INTO livia_channel_traces VALUES (?,?)",
                (inbound_id, canonical(data)),
            )
            if data.get("private_c"):
                db.execute("""UPDATE livia_channel_traces
                    SET payload=(payload::jsonb - 'private_c')::text WHERE inbound_id IN (
                    SELECT inbound_id FROM livia_channel_traces
                    WHERE payload::jsonb->>'private_c' IS NOT NULL
                    ORDER BY inbound_id DESC OFFSET 50)""")

    def close(self):
        self.db.close()


_correction = ContextVar("pending_correction", default=None)


def current_turn(
    store, claim, message, version, *, reserved=False, allow_initial=False, interrupted=False
):
    from .recovery import installation_matches

    journal = store.journal
    with journal.lock:
        journal.refresh()
        first = journal.model_reservations.get(logical_identity(message.provider_message_id))
        if (
            (not first and (not allow_initial or reserved))
            or (first and first["revision"] != journal.control_revision)
            or journal.paused
            or journal.manual_only
            or journal.policy_revoked
            or not store.pg.permitted()
            or journal.unresolved != reserved
            or not journal.policy_current()
            or not installation_matches(store)
            or store.pg.profile.version != version
            or not owner_session.includes(store, message.customer_address)
            or sha256(message.customer_address.encode()).hexdigest() in journal.revoked
        ):
            return False
        with store._connect() as db:
            return (
                owner_session.in_window(store, db, message.provider_message_id)
                and not pilot.blocked(db, journal)
                and bool(
                    db.execute(
                        "SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id "
                        "JOIN message_processing p ON p.inbound_message_id=m.id "
                        "LEFT JOIN conversation_automation_controls a ON a.conversation_id=c.id "
                        "LEFT JOIN conversation_handoffs h ON h.conversation_id=c.id "
                        "WHERE m.id=? AND m.provider='ycloud' AND m.direction='inbound' "
                        "AND m.provider_message_id=? AND m.recipient_address=? "
                        "AND c.customer_address=? "
                        "AND p.state='processing' AND p.owner_token=? AND p.lease_expires_at>? "
                        "AND coalesce(h.active,0)=0 AND coalesce(a.paused,0)=0 "
                        "AND p.automation_revision=coalesce(a.revision,0) "
                        "AND (EXISTS (SELECT 1 FROM messages n WHERE n.conversation_id=c.id "
                        "AND n.direction='inbound' AND n.id>coalesce((SELECT max(member_id) "
                        "FROM waha_message_batches WHERE leader_id=m.id),m.id))) = (?=1)",
                        (
                            claim.inbound_message_id,
                            message.provider_message_id,
                            store.settings.ycloud_phone,
                            message.customer_address,
                            claim.owner_token,
                            datetime.now(UTC).isoformat(),
                            int(interrupted),
                        ),
                    ).fetchone()
                )
            )


def supports_audit(store, remote=None):
    """A previous Worker would silently charge the generation key for every purpose."""
    if remote is None:
        try:
            remote = store.witness.command("status")
        except OutboundOutcomeUnknown:
            return False
    if owner_session.personal(store.settings):
        with store.journal.lock:
            if not (
                owner_session.current(store)
                and store.owner_window.matches(remote)
                and pilot.matches(store.settings, store.journal.scope, remote)
            ):
                return False
    return (
        remote.get("purpose_version") == 1
        and remote.get("active") is True
        and remote.get("revoked") is False
        and (remote.get("policy") or {}).get("id") == store.witness.policy_id
    )


def channel_turn(
    store, generator, snapshot, context, message, deadline, eligible, *, intake=False, claim=None
):
    from . import memory
    from .agenda_chat import Candidate, prepare, resolve
    from .turn import inputs

    last = None
    desk = getattr(store.pg, "desk", None)
    free = getattr(store.settings, "v2_reply", "legacy") == "free"
    if free and (not desk or not desk.own_agenda or interpret.mode() != "contextual"):
        return None, None, None
    args = inputs(snapshot, context, message, store.pg.gate.binding[0], desk=desk)
    token = calendar = None
    if desk:
        with store._connect() as db:
            (mid,) = db.execute(
                "SELECT id FROM messages WHERE provider='ycloud' "
                "AND provider_message_id=? AND direction='inbound' AND recipient_address=?",
                (message.provider_message_id, desk.channel),
            ).fetchone()
            from .desk import occurrence

            batch = db.execute(
                "SELECT member_id FROM waha_message_batches WHERE leader_id=?", (mid,)
            ).fetchall()
            if not all(occurrence(db, key) for (key,) in [(mid,), *batch]):
                return None, None, None
        contextual = interpret.mode() == "contextual"
        if contextual:
            from . import crm52
            from .dialogue import Calendar

            token = crm52.enrich(desk, mid, args, read_only=claim is None)
            intake = bool(claim and not desk.own_agenda)
            if claim and desk.own_agenda and token:
                args["tools"] = calendar = Calendar(
                    desk,
                    claim,
                    message,
                    lambda: eligible(False),
                    deadline,
                    token,
                    store.pg.fence,
                    atomic_delivery=free,
                )
            elif free and claim:
                return None, None, None
        elif claim and desk.own_agenda:
            # A suggestion never receives a claim. Only a current inbound can write.
            with store.journal.lock, store.pg.fence():
                proof = prepare(desk, claim, message, lambda: eligible(False))
            if not proof:
                return None, None, None
            if isinstance(proof, Candidate):
                candidate = proof

                def decide(events):
                    with store.journal.lock, store.pg.fence():
                        if deadline.work_budget() < 3:
                            return None
                        return resolve(
                            desk, claim, message, lambda: eligible(False), candidate, events
                        )

                args["resolve_agenda"] = decide
                proof = candidate.proof
            args["facts"]["agenda_proof"] = proof
            intake = False
        if not contextual:
            token = memory.enrich(desk, mid, args)
        if token:
            active = eligible

            def valid(reserved):
                if not active(reserved):
                    return False
                with store._connect() as db:
                    return memory.unchanged(db, token)

            eligible = valid

    def call(purpose, wire):
        nonlocal last
        if free:
            wire = channel_request(store.settings, purpose, wire)

        def infer():
            remaining = deadline.work_budget()
            if remaining < 1:
                raise GenerationTimeout("deadline_before_call")
            return generator.generator.generator.infer(wire, remaining)

        # Leave time for grant and for the mandatory audit. Don't reserve a
        # new request if ownership is already about to expire.
        if deadline.work_budget() < (8 if purpose in {"generation", "correction"} else 3):
            raise GenerationTimeout("deadline_before_call")
        try:
            result = paid_call(
                generator, message, purpose, wire, infer, gate=store.pg.gate, eligible=eligible
            )
            last = result[1]
            return result
        except GenerationFailure as exc:
            last = exc.metric
            raise

    result = run_turn(
        **args,
        call=call,
        source="real",
        current=lambda: eligible(False),
        intake=intake,
        free_channel=free,
        channel_input_limit=store.settings.llm_input_token_budget if free else 32768,
    )
    if token:
        result["care_snapshot"] = token
    # The private operation is never serialized into a trace or a suggestion.
    return result, last, calendar if calendar and calendar.pending else None


def _cancel_stale_reply(db, inbound, delivery_id, owner):
    """Close only this owned, unsent attempt. Keep the booking and refer it to reception."""
    now = datetime.now(UTC).isoformat()
    # The attempt trigger requires the claim to still be live. Both transitions
    # and the handoff share the sealed writer transaction with the proof check.
    row = db.execute(
        """UPDATE delivery_attempts a SET outcome='failed', completed_at=?,
               safe_error_code='superseded_before_submission'
           FROM outbound_deliveries d JOIN messages m ON m.id=d.outbound_message_id
           JOIN private_turns t ON t.inbound=m.in_reply_to_message_id
           WHERE t.inbound=? AND t.details::jsonb->>'status'='approved'
             AND t.details::jsonb->'evidence'->'agenda_proof'->>'kind' IS NOT NULL
             AND d.id=? AND d.provider='ycloud' AND d.state='sending' AND d.owner_token=?
             AND d.lease_expires_at>? AND d.attempt_count=1 AND d.status_conflict=0
             AND d.first_submission_at IS NULL AND d.submission_started_at IS NULL
             AND d.payload_fingerprint IS NULL AND d.provider_message_id IS NULL
             AND d.accepted_at IS NULL AND a.outbound_delivery_id=d.id
             AND a.owner_token=d.owner_token AND a.attempt_number=d.attempt_count
             AND a.outcome='started' AND a.submission_started_at IS NULL
           RETURNING m.conversation_id""",
        (now, inbound, delivery_id, owner, now),
    ).fetchone()
    if not row:
        return
    db.execute(
        """UPDATE outbound_deliveries SET state='cancelled', owner_token=NULL,
           lease_expires_at=NULL, next_attempt_at=NULL, updated_at=?,
           safe_error_code='superseded_before_submission' WHERE id=? AND owner_token=?""",
        (now, delivery_id, owner),
    )
    db.execute(
        """INSERT INTO conversation_handoffs
           (conversation_id,active,owner_token,reason_code,activated_at,released_at)
           VALUES (?,1,?,?,?,NULL)
           ON CONFLICT(conversation_id) DO UPDATE SET active=1,
           owner_token=excluded.owner_token,reason_code=excluded.reason_code,
           activated_at=excluded.activated_at,released_at=NULL
           WHERE conversation_handoffs.active=0""",
        (row[0], uuid4().hex, str(HandoffReason.HUMAN_REVIEW_REQUIRED), now),
    )


def audited_submission(store, db, provider_id, body, *, unsent=None):
    """Fence publication and new inbound messages again after the one-shot witness I/O."""
    journal = store.journal
    if not owner_session.in_window(store, db, provider_id):
        return False
    identity = logical_identity(provider_id)
    initial = journal.model_reservations.get(identity, {})
    if initial.get("purpose") != "generation":
        return not getattr(store.pg, "desk", None) and "catalog" not in store.pg.profile.snapshot()
    if initial["revision"] != journal.control_revision:
        return False
    end = "reaudit" if call_key(identity, "correction") in journal.model_reservations else "audit"
    if call_key(identity, end) not in journal.credits:
        return False
    row = db.execute(
        "SELECT t.payload,m.id FROM messages m JOIN livia_channel_traces t ON t.inbound_id=m.id "
        "WHERE m.provider='ycloud' AND m.provider_message_id=? AND m.direction='inbound' "
        "AND NOT EXISTS (SELECT 1 FROM messages n WHERE n.conversation_id=m.conversation_id "
        "AND n.direction='inbound' AND n.id>coalesce((SELECT max(member_id) "
        "FROM waha_message_batches WHERE leader_id=m.id),m.id))",
        (provider_id,),
    ).fetchone()
    if not row:
        return False
    trace = json.loads(row[0])
    if (
        trace.get("knowledge_version") != store.pg.profile.version
        or trace.get("status") != "approved"
        or trace.get("digest") != sha256(body.encode()).hexdigest()
    ):
        return False
    desk = getattr(store.pg, "desk", None)
    if desk:
        from . import memory
        from .agenda_chat import current_delivery

        if desk.own_agenda:
            if not current_delivery(db, row[1]):
                if unsent is not None:
                    _cancel_stale_reply(db, row[1], *unsent)
                return False
        else:
            check = db.execute(
                "SELECT details::jsonb->'care_snapshot' FROM private_turns WHERE inbound=?",
                (row[1],),
            ).fetchone()
            if not check or not memory.unchanged(db, check[0]):
                return False
    return True


class ChannelResponder(MessageResponder):
    def _hold(self, claim, reason=None):
        from .turn import hold

        with self._store._connect() as db:
            hold(db, claim, reason)

    def _complete_failure(self, claim, message, deadline, *, transient=False):
        if (
            interpret.mode() == "contextual"
            or getattr(self._store.pg, "desk", None)
            or "catalog" in self._store.pg.get()
        ):
            return self._hold(claim, HandoffReason.GENERATION_UNAVAILABLE)
        return super()._complete_failure(claim, message, deadline, transient=transient)

    def _generate_and_complete(self, message, claim, deadline, safe_permanent_failure=False):
        store = self._store
        snapshot = store.pg.get()
        if "catalog" not in snapshot:
            if interpret.mode() == "contextual" or getattr(store.pg, "desk", None):
                return self._hold(claim, HandoffReason.HUMAN_REVIEW_REQUIRED)
            return super()._generate_and_complete(message, claim, deadline, safe_permanent_failure)

        from .turn import booking, required, review_reason

        def eligible(reserved):
            return current_turn(
                store, claim, message, snapshot["id"], reserved=reserved, allow_initial=True
            )

        desk = getattr(store.pg, "desk", None)

        def supersede(result):
            from . import agenda52, memory
            from .turn import hold

            with store._connect() as db:
                if (
                    desk
                    and desk.own_agenda
                    and interpret.mode() == "contextual"
                    and current_turn(
                        store, claim, message, snapshot["id"], interrupted=True, allow_initial=True
                    )
                    and memory.unchanged(db, result.get("care_snapshot"))
                ):
                    agenda52.interrupted(desk, db, claim.inbound_message_id)
                # Never authorize a reply or repeat the operation. Preserve the
                # private trace even if a visit committed before the interruption.
                if hold(db, claim, None) and owner_session.configured(store.settings):
                    store.pg.trace(
                        store.journal.scope,
                        claim.inbound_message_id,
                        dict(
                            knowledge_version=snapshot["id"],
                            status="superseded",
                            digest=None,
                            stages=result.get("stages", []),
                            private_c=protect(store, claim.inbound_message_id, result),
                        ),
                    )

        if claim.attempt_count != 1 or not claim.owner_token:
            return self._hold(claim)
        if not eligible(False):
            with store.journal.lock, store.pg.fence():
                return supersede({})
        reason = required(message.body)
        if desk and desk.own_agenda and reason == HandoffReason.APPOINTMENT_CHANGE:
            from rj_studio_ai.livia_persona import LiviaPersona

            reason = LiviaPersona().required_handoff_reason(message.body)
        if reason:
            return self._hold(claim, reason)
        if not supports_audit(store):
            return self._hold(claim, HandoffReason.GENERATION_UNAVAILABLE)
        try:
            context = self._build_context(claim, message, deadline)
        except ConversationContextTooLarge:
            store.pg.trace(
                store.journal.scope,
                claim.inbound_message_id,
                dict(
                    knowledge_version=snapshot["id"],
                    status="context",
                    digest=None,
                    stages=[],
                    private_c=protect(
                        store, claim.inbound_message_id, dict(cost_microbrl=0, latency_ms=0)
                    ),
                ),
            )
            return self._hold(claim, HandoffReason.GENERATION_UNAVAILABLE)
        if context.knowledge_version != snapshot["id"] or not store.generation_channel_is_available(
            inbound_message_id=claim.inbound_message_id, lock_timeout=deadline.remaining_budget()
        ):
            return self._hold(claim)

        result, metric, prepared = channel_turn(
            store,
            self._generator,
            snapshot,
            context,
            message,
            deadline,
            eligible,
            intake=True,
            claim=claim,
        )
        if result is None:
            # A signed successor can arrive between the initial eligibility check
            # and the CRM snapshot. A stale batch has no right to pause its successor.
            with store.journal.lock, store.pg.fence(), store._connect():
                if current_turn(
                    store, claim, message, snapshot["id"], interrupted=True, allow_initial=True
                ):
                    return supersede({})
                return self._hold(claim, HandoffReason.HUMAN_REVIEW_REQUIRED)
        self._record_metric(claim, metric, deadline)
        # No provider I/O in this transaction. Revalidate the visit, reconcile
        # CRM, store the receipt and enqueue the exact audited reply together.
        with store.journal.lock, store.pg.fence(), store._connect() as db:
            if not eligible(False):
                return supersede(result)
            if deadline.work_budget() <= 0:
                result.update(status="timeout", final=None)
            if prepared:
                from . import agenda_delivery

                agenda_delivery.reconcile(prepared, db, result, interpret.reconcile)
            elif desk and "events" in result:
                interpret.reconcile(desk, db, claim.inbound_message_id, result)
            text = result["final"]
            if desk and text and result["status"] == "approved":
                desk.remember(claim.inbound_message_id, result)
            store.pg.trace(
                store.journal.scope,
                claim.inbound_message_id,
                dict(
                    knowledge_version=snapshot["id"],
                    status=result["status"],
                    digest=sha256(text.encode()).hexdigest() if text else None,
                    stages=result["stages"],
                    private_c=protect(store, claim.inbound_message_id, result),
                ),
            )
            if result["status"] == "review":
                return self._hold(claim, review_reason(result))
            if not text or result["status"] != "approved":
                return self._hold(claim, HandoffReason.GENERATION_UNAVAILABLE)
            if deadline.work_budget() <= 0:
                # Rolling back the enclosing transaction also removes the receipt.
                raise RetryableWebhookError("Deadline before channel completion")
            return super()._complete_owned_reply(claim, text, deadline, **booking(result, context))

    def _review_rejection(self, message, claim, context, deadline, generated, finalized):
        settings = self._store.settings
        reason = CORRECTIONS.get(finalized.guard_code)
        if (
            not reason
            or not context.business_name
            or context.correction
            or settings.ycloud_operation_mode != "continuous"
            or not settings.installation_id
            or generated.decision.handoff
            or claim.attempt_count != 1
            or set(getattr(generated.decision, "intents", ()))
            & {
                Intent.HUMAN_REQUEST,
                Intent.COMPLAINT,
                Intent.TECHNICAL_GUIDANCE,
                Intent.APPOINTMENT_CHANGE,
            }
        ):
            return generated, finalized

        def eligible(reserved):
            return current_turn(
                self._store, claim, message, context.knowledge_version, reserved=reserved
            )

        _correction.set(eligible)
        if deadline.work_budget() < 3 or not eligible(False):
            return generated, finalized
        corrected = replace(context, correction=reason)
        second = self._generator.generate(
            message,
            context=corrected,
            remaining_budget=deadline.work_budget(),
            correction_check=eligible,
        )
        if second.trusted_reply is not None:
            return generated, finalized
        reviewed = finalize_reply(
            second.decision,
            customer_message=message.body,
            context=corrected,
        )
        # Both usage proofs are durable in the journal. A PG processing attempt
        # still owns one metric and at most one outbound. Never store rejected prose.
        return second, PlainReply(
            reply_text=reviewed.reply_text,
            handoff=reviewed.handoff,
            handoff_reason=reviewed.handoff_reason,
            guard_code=getattr(reviewed, "guard_code", None),
            initial_guard=finalized.guard_code,
        )

    def _complete_owned_reply(self, claim, *args, **kwargs):
        eligible = _correction.get()
        if eligible is None:
            return super()._complete_owned_reply(claim, *args, **kwargs)
        with self._store.journal.lock, self._store.pg.fence():
            if eligible(False):
                return super()._complete_owned_reply(claim, *args, **kwargs)
            with self._store._connect() as db:
                db.execute(
                    "UPDATE message_processing SET state='suppressed',owner_token=NULL,"
                    "lease_expires_at=NULL,updated_at=? WHERE state='processing' "
                    "AND inbound_message_id=? AND owner_token=?",
                    (datetime.now(UTC).isoformat(), claim.inbound_message_id, claim.owner_token),
                )
            raise RetryableWebhookError("Turn superseded before completion")

    def process_persisted(self, message, **kwargs):
        # Recheck durable work before loading the profile or calling a model.
        settings = self._store.settings
        if (settings.ycloud_operation_mode == "private" or self._store.pg.gate.restricted) and (
            message.provider != "ycloud"
            or message.recipient_address != settings.ycloud_phone
            or not owner_session.includes(self._store, message.customer_address)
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
        scope = _correction.set(None)
        token = institution.set(self._store.pg.profile.name)
        try:
            return super().process_persisted(message, **kwargs)
        finally:
            _correction.reset(scope)
            institution.reset(token)
