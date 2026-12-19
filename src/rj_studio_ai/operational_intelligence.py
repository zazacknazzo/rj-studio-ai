"""Small extensions around the existing context, finalizer and durable processing."""

import hashlib
import hmac
import re
from dataclasses import replace
from datetime import UTC, datetime
from itertools import groupby
from uuid import uuid4

from rj_studio_ai.conversation_context import ConversationContextBuilder
from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.domain import HumanMessageObserved
from rj_studio_ai.factual_surface import (
    render_conversational_price,
    render_price_wording,
    select_price_variant,
)
from rj_studio_ai.inbound_events import validated_event_time
from rj_studio_ai.knowledge_versions import Personality, SnapshotKnowledge
from rj_studio_ai.llm_decision import FactReplyPart, uses_agentic_surface
from rj_studio_ai.rhythm import MAX_WAIT, quiet_seconds


def narrow_price_fact(fact, query):
    """Select a complete approved table cell; never paraphrase/infer its value.

    Only simple length tables with no trailing conditions are eligible. Ambiguous
    questions retain the full approved fact, including all original qualifiers.
    """
    if fact.category.value != "price" or ";" not in fact.statement:
        return fact
    text = normalized(query)
    if re.search(r"\b(?:nao|ou|entre)\b", text):
        return fact
    labels = ("curto a medio", "longo a extra longo", "extra longo", "medio", "curto", "longo")
    found, residue = [], text
    for label in labels:
        if re.search(r"\b" + label + r"\b", residue):
            found.append(label)
            residue = re.sub(r"\b" + label + r"\b", "", residue)
    if len(found) != 1 or ":" not in fact.statement:
        return fact
    prefix, table = fact.statement.split(":", 1)
    cells = [c.strip().rstrip(".") for c in table.split(";")]
    pattern = r"(?:cabelo )?([a-záéíóúãõâêôç ]+),\s*(R\$\s*\d+,\d{2})"
    parsed = [re.fullmatch(pattern, cell, re.I) for cell in cells]
    if not all(parsed):
        return fact
    cell = next(
        (
            c
            for c, m in zip(cells, parsed, strict=True)
            if normalized(m[1]).removeprefix("cabelo ") == found[0]
        ),
        None,
    )
    return fact.model_copy(update={"statement": prefix + ": " + cell + "."}) if cell else fact


class VersionedContext(ConversationContextBuilder):
    def build(self, **kwargs):
        snapshot = self._salon_knowledge.snapshot()
        business = "business" in snapshot
        voice = Personality.model_validate(snapshot["document"]["personality"])
        native = business and voice.response_mode == "llm"
        frozen = SnapshotKnowledge(snapshot["document"]["facts"], link_prices=native)
        context = ConversationContextBuilder(
            store=self._store, salon_knowledge=frozen, limits=self._limits
        ).build(**kwargs, separate_topics=native)
        if business:
            return replace(
                context,
                business_name=snapshot["business"],
                commercial=native and getattr(self._store, "commercial", False) is True,
                segment_limit=getattr(self._store, "segment_limit", 1),
                knowledge_version=snapshot["id"],
                personality_version=snapshot["id"],
                response_mode=voice.response_mode,
                price_style=voice.price_style,
                personality_instructions=voice.model_dump_json(),
            )
        query = kwargs["current_body"]
        if not any(label in normalized(query) for label in ("curto", "medio", "longo")):
            query = next(
                (
                    turn.body
                    for turn in reversed(context.history)
                    if turn.role == "customer"
                    and any(label in normalized(turn.body) for label in ("curto", "medio", "longo"))
                ),
                query,
            )
        personality = voice
        if personality.response_mode == "llm":
            return replace(
                context,
                knowledge_version=snapshot["id"],
                personality_version=snapshot["id"],
                price_style=personality.price_style,
                response_mode="llm",
                personality_instructions=personality.instructions(),
            )
        knowledge = tuple(narrow_price_fact(f, query) for f in context.knowledge)
        if personality.price_style == "conversational":
            selected = []
            for fact in knowledge:
                narrowed = select_price_variant(fact, kwargs["current_body"])
                if narrowed.statement == fact.statement and not re.search(
                    r"\b(?:nao|ou|entre)\b", normalized(kwargs["current_body"])
                ):
                    query_history = (
                        kwargs["current_body"]
                        + "\n"
                        + "\n".join(
                            turn.body for turn in context.history if turn.role == "customer"
                        )
                    )
                    narrowed = select_price_variant(fact, query_history)
                selected.append(narrowed)
            knowledge = tuple(selected)
        return replace(
            context,
            knowledge=knowledge,
            knowledge_version=snapshot["id"],
            personality_version=snapshot["id"],
            price_style=personality.price_style,
            personality_instructions=personality.instructions(),
        )


def trace_recorder(versions, scope):
    def record(inbound_id, context, decision, handoff):
        refs = []
        native = context.response_mode == "llm"
        if decision is not None and handoff is None and not native:
            parts = {
                part.knowledge_ref: part
                for part in decision.reply_parts
                if isinstance(part, FactReplyPart)
            }
            candidates = set(parts) | {claim.knowledge_ref for claim in decision.critical_claims}
            for fact in context.knowledge:
                if fact.id not in candidates:
                    continue
                part = parts.get(fact.id)
                wording = fact.statement
                if context.price_style == "conversational" and fact.category.value == "price":
                    wording = render_conversational_price(fact, part.wording if part else None)
                elif uses_agentic_surface(decision) and part is not None:
                    wording = render_price_wording(fact, part.wording)
                if wording and wording in decision.reply_text:
                    refs.append(fact.id)
        versions.trace(
            scope,
            inbound_id,
            {
                "knowledge_version": context.knowledge_version,
                "personality_version": context.personality_version,
                "intents": [i.value for i in decision.intents] if decision is not None else [],
                "selected_facts": [
                    {"id": f.id, "statement": f.statement, "source": f.source}
                    for f in context.knowledge
                ],
                **(
                    {"recent_topic_ids": [f.id for f in context.recent_knowledge]}
                    if context.recent_knowledge
                    else {}
                ),
                **(
                    {"guard_code": decision.guard_code, "quote_rebuilt": not decision.handoff}
                    if getattr(decision, "guard_code", None)
                    else {}
                ),
                "response_mode": context.response_mode,
                "factual_verification": "not_performed" if native else "constrained",
                "model_declared_refs": list(decision.knowledge_refs) if native and decision else [],
                "finalized_knowledge_refs": list(decision.knowledge_refs)
                if decision and not native
                else [],
                "facts": [
                    {"id": f.id, "statement": f.statement, "source": f.source}
                    for f in context.knowledge
                    if f.id in refs
                ],
                "decision": "human_handoff"
                if handoff
                else (
                    "terminal_reaction" if getattr(decision, "silent", False) else "reply_prepared"
                ),
                "reason": handoff.value if handoff else None,
            },
        )

    return record


class OperationalControlsMixin:
    """Reviewed handoff release and pause preservation shared by live providers."""

    preserve_conversation_pauses = True

    def get_automation_state(self, opaque_id):
        with self.journal.lock:
            state = super().get_automation_state(opaque_id)
            with self._connect() as c:
                row = c.execute(
                    "SELECT h.owner_token FROM conversation_handoffs h "
                    "JOIN conversation_operation_ids ids USING(conversation_id) "
                    "WHERE ids.opaque_id=? AND h.active=1",
                    (opaque_id,),
                ).fetchone()
            state["handoff_episode"] = hashlib.sha256(row[0].encode()).hexdigest() if row else None
            return state

    def release_operational_handoff(self, opaque_id, expected_revision, episode):
        """Release the reviewed episode only; keep manual pauses and old inbounds."""
        with self.journal.lock:
            state = self.get_automation_state(opaque_id)
            if (
                type(expected_revision) is not int
                or state["revision"] != expected_revision
                or not isinstance(episode, str)
                or not state["handoff_episode"]
                or not hmac.compare_digest(episode, state["handoff_episode"])
                or state["unresolved_delivery"]
                or state["in_flight_possible"]
            ):
                raise ValueError("handoff_episode_conflict")
            with self._connect() as c:
                row = c.execute(
                    "SELECT h.conversation_id,h.owner_token FROM conversation_handoffs h "
                    "JOIN conversation_operation_ids ids USING(conversation_id) "
                    "WHERE ids.opaque_id=? AND h.active=1",
                    (opaque_id,),
                ).fetchone()
            if not self.release_handoff(conversation_id=row[0], owner_token=row[1]):
                raise ValueError("handoff_episode_conflict")
            return self.get_automation_state(opaque_id)


class MessageBatchingMixin(OperationalControlsMixin):
    """Bounded debounce with an immutable durable leader and original messages.

    A batch commits before any model call. Replays/restarts reuse the same leader;
    absorbed Messages are terminal without creating additional AI Replies.
    """

    # Keep the existing FK-backed table: its historic name is not a provider
    # boundary. Message IDs and the explicit provider predicate isolate batches.
    batching_provider: str
    commercial = False
    segment_limit = 1

    def finish_reaction(self, inbound_id, owner, timeout):
        """Consume only an owned terminal turn. No outbound or visible assistant row."""
        if self.commercial is not True:
            return False
        with self.journal.lock, self._connect(timeout) as db:
            db.execute("BEGIN IMMEDIATE")
            now = datetime.now(UTC).isoformat()
            return (
                db.execute(
                    """
                UPDATE message_processing SET state='suppressed', owner_token=NULL,
                    lease_expires_at=NULL, updated_at=?
                WHERE inbound_message_id=? AND state='processing' AND owner_token=?
                  AND lease_expires_at>? AND EXISTS (
                    SELECT 1 FROM messages m
                    LEFT JOIN conversation_automation_controls a
                      ON a.conversation_id=m.conversation_id
                    WHERE m.id=message_processing.inbound_message_id AND m.provider=?
                      AND COALESCE(a.revision,0)=message_processing.automation_revision
                      AND COALESCE(a.paused,0)=0 AND NOT EXISTS (
                        SELECT 1 FROM conversation_handoffs h
                        WHERE h.conversation_id=m.conversation_id AND h.active=1
                      )
                  )
                """,
                    (now, inbound_id, owner, now, self.batching_provider),
                ).rowcount
                == 1
            )

    def _suppressed_after_turn(self, connection, leader_id, candidate_id):
        """Insertion order alone cannot date a suppressed correction."""
        rows = connection.execute(
            """
            SELECT m.id, r.message_occurred_at, r.occurred_at, r.received_at
            FROM messages m JOIN conversations v ON v.id=m.conversation_id
            LEFT JOIN inbound_event_receipts r
                ON r.provider=m.provider AND r.provider_message_id=m.provider_message_id
                AND r.channel_id=m.recipient_address AND r.customer_address=v.customer_address
            WHERE m.id IN (?,?) OR m.id IN (
                SELECT member_id FROM waha_message_batches WHERE leader_id=?
            )
            """,
            (candidate_id, leader_id, leader_id),
        )
        times = {}
        for message_id, source, event, receipt in rows:
            if not (source and event and receipt):
                return False
            source_at = datetime.fromisoformat(source)
            if (
                validated_event_time(
                    source_at,
                    datetime.fromisoformat(event),
                    datetime.fromisoformat(receipt),
                    envelope_clock_skew=self.inbound_event_clock_skew,
                )
                is None
            ):
                return False
            times[message_id] = source_at
        candidate = times.pop(candidate_id, None)
        return candidate is not None and leader_id in times and candidate > max(times.values())

    def _cancel_stale_unsent(self):
        """Cancel only ordinary replies overtaken by a new eligible Customer turn.

        Original Messages, model usage and delivery attempts remain durable. The
        journal lock serializes this check with ingress and the submission marker.
        Unknown, already submitted and handoff confirmations are never recalled.
        Ordinary intake questions retain their existing ordering. A later suppressed
        correction still invalidates an unsent reply; committed intake effects are
        retained conservatively, never rolled back or refunded.
        """
        now = datetime.now(UTC).isoformat()
        with self._connect() as c:
            c.execute("BEGIN IMMEDIATE")
            rows = c.execute(
                "SELECT d.id,i.id,n.id,p.state FROM outbound_deliveries d "
                "JOIN messages o ON o.id=d.outbound_message_id "
                "JOIN messages i ON i.id=o.in_reply_to_message_id "
                "JOIN messages n ON n.conversation_id=i.conversation_id "
                "JOIN message_processing p ON p.inbound_message_id=n.id "
                "WHERE d.provider=? AND d.handoff_token IS NULL "
                "AND d.first_submission_at IS NULL AND d.submission_started_at IS NULL "
                "AND d.provider_message_id IS NULL AND d.accepted_at IS NULL "
                "AND (d.state IN ('pending','retryable') "
                "OR (d.state='sending' AND d.lease_expires_at>?)) "
                "AND NOT EXISTS(SELECT 1 FROM delivery_attempts a "
                "WHERE a.outbound_delivery_id=d.id AND a.submission_started_at IS NOT NULL) "
                "AND n.provider=i.provider AND n.direction='inbound' "
                "AND p.state IN ('retryable','suppressed') AND p.attempt_count=0 "
                "AND (p.state='suppressed' OR NOT EXISTS(SELECT 1 FROM appointment_intakes ai "
                "WHERE ai.last_inbound_message_id=i.id)) "
                "AND n.id>COALESCE((SELECT MAX(b.member_id) FROM waha_message_batches b "
                "WHERE b.leader_id=i.id),i.id)",
                (self.batching_provider, now),
            ).fetchall()
            stale = {
                delivery_id
                for delivery_id, leader, candidate, state in rows
                if state == "retryable" or self._suppressed_after_turn(c, leader, candidate)
            }
            for delivery_id in stale:
                c.execute(
                    "UPDATE delivery_attempts SET outcome='failed', "
                    "safe_error_code='superseded_before_submission',completed_at=? "
                    "WHERE outbound_delivery_id=? AND outcome='started'",
                    (now, delivery_id),
                )
                c.execute(
                    "UPDATE outbound_deliveries SET state='cancelled',owner_token=NULL, "
                    "lease_expires_at=NULL,next_attempt_at=NULL,updated_at=?, "
                    "safe_error_code='superseded_before_submission' WHERE id=?",
                    (now, delivery_id),
                )

    def complete_generation(self, **kwargs):
        with self.journal.lock:
            completed = super().complete_generation(**kwargs)
            if completed:
                self._cancel_stale_unsent()
            return completed

    def claim_next_delivery(self, **kwargs):
        with self.journal.lock:
            self._cancel_stale_unsent()
            return super().claim_next_delivery(**kwargs)

    def authorize_delivery_submission(self, **kwargs):
        with self.journal.lock:
            self._cancel_stale_unsent()
            with self._connect() as c:
                row = c.execute(
                    "SELECT state FROM outbound_deliveries WHERE id=?", (kwargs["delivery_id"],)
                ).fetchone()
            if row is not None and row[0] == "cancelled":
                return False
            return super().authorize_delivery_submission(**kwargs)

    def record_webhook_events(self, events, **kwargs):
        with self.journal.lock:
            result = super().record_webhook_events(events, **kwargs)
            self._cancel_stale_unsent()
            return result

    def list_pending_generations(self, *, now=None):
        now = now or datetime.now(UTC)
        with self._connect() as c:
            c.execute("BEGIN IMMEDIATE")
            rows = c.execute(
                "SELECT m.id,m.conversation_id,m.body,m.created_at,"
                "EXISTS(SELECT 1 FROM ycloud_audio_jobs a WHERE a.inbound_message_id=m.id) "
                "FROM messages m "
                "JOIN message_processing p ON p.inbound_message_id=m.id "
                "WHERE m.provider=? AND p.state='retryable' AND p.attempt_count=0 "
                "AND NOT EXISTS(SELECT 1 FROM waha_message_batches b WHERE b.leader_id=m.id) "
                "ORDER BY m.conversation_id,m.id",
                (self.batching_provider,),
            ).fetchall()
            waiting = set()
            for _, items in groupby(rows, key=lambda r: r[1]):
                candidates = list(items)
                if candidates[0][4]:
                    continue
                adaptive = self.commercial is True
                group = [candidates[0]]
                start = datetime.fromisoformat(group[0][3])
                for row in candidates[1:8]:
                    gap = (
                        datetime.fromisoformat(row[3]) - datetime.fromisoformat(group[-1][3])
                    ).total_seconds()
                    if (
                        row[4]
                        or gap > (quiet_seconds(group[-1][2]) if adaptive else 1.8)
                        or (
                            adaptive
                            and (datetime.fromisoformat(row[3]) - start).total_seconds() > MAX_WAIT
                        )
                        or len("\n".join(x[2] for x in (*group, row)).encode()) > 4096
                    ):
                        break
                    group.append(row)
                first_age = (now - datetime.fromisoformat(group[0][3])).total_seconds()
                last_age = (now - datetime.fromisoformat(group[-1][3])).total_seconds()
                last_body = group[-1][2].strip()
                quiet = (
                    1.2
                    if len(last_body) < 80
                    else 0.75
                    if last_body.endswith(("?", "!", "."))
                    else 1.0
                )
                if adaptive:
                    quiet = quiet_seconds(last_body)
                if (
                    last_age < quiet
                    and first_age < (MAX_WAIT if adaptive else 3.0)
                    and len(group) < 8
                ):
                    waiting.update(r[0] for r in group)
                    continue
                leader = group[0][0]
                for position, row in enumerate(group):
                    c.execute(
                        "INSERT INTO waha_message_batches(leader_id,member_id,position) "
                        "VALUES(?,?,?)",
                        (leader, row[0], position),
                    )
                    if position:
                        c.execute(
                            "UPDATE message_processing SET state='suppressed',updated_at=? "
                            "WHERE inbound_message_id=? AND state='retryable' AND attempt_count=0",
                            (now.isoformat(), row[0]),
                        )
        return [
            p
            for p in super().list_pending_generations(now=now)
            if p.inbound_message_id not in waiting
        ]

    def claim_generation(self, message, **kwargs):
        result = super().claim_generation(message, **kwargs)
        with self._connect(kwargs.get("lock_timeout")) as c:
            rows = c.execute(
                "SELECT m.body FROM waha_message_batches b "
                "JOIN messages m ON m.id=b.member_id WHERE b.leader_id=? "
                "ORDER BY b.position",
                (result.inbound_message_id,),
            ).fetchall()
        return replace(result, inbound_body="\n".join(r[0] for r in rows)) if rows else result


class WahaEchoControlsMixin:
    """WAHA's own-message observations stay a transport-specific concern."""

    def record_webhook_events(self, events, **kwargs):
        with self.journal.lock:
            filtered = []
            for event in events:
                if isinstance(event, HumanMessageObserved):
                    with self._connect() as c:
                        known = c.execute(
                            "SELECT 1 FROM outbound_deliveries WHERE provider='waha' "
                            "AND provider_message_id=? AND recipient_address=?",
                            (event.provider_message_id, event.customer_address),
                        ).fetchone()
                    if known:
                        continue
                filtered.append(event)
            result = super().record_webhook_events(tuple(filtered), **kwargs)
            for event in filtered:
                if not isinstance(event, HumanMessageObserved):
                    continue
                with self._connect() as c:
                    row = c.execute(
                        "SELECT ids.opaque_id FROM conversation_operation_ids ids "
                        "JOIN conversations v ON v.id=ids.conversation_id "
                        "WHERE v.provider='waha' AND v.customer_address=?",
                        (event.customer_address,),
                    ).fetchone()
                if row:
                    state = self.get_automation_state(row[0])
                    with self._connect() as c:
                        c.execute(
                            "INSERT OR IGNORE INTO waha_manual_echoes VALUES(?,?,?)",
                            (event.provider_message_id, row[0], str(state["revision"])),
                        )
            return result

    def _resolve_own_echoes(self):
        with self.journal.lock:
            with self._connect() as c:
                rows = c.execute(
                    "SELECT e.provider_message_id,e.opaque_id,e.revision "
                    "FROM waha_manual_echoes e JOIN outbound_deliveries d "
                    "ON d.provider_message_id=e.provider_message_id "
                    "WHERE d.provider='waha' AND d.state IN ('accepted','sent','delivered','read')"
                ).fetchall()
            for provider_id, opaque_id, revision in rows:
                state = self.get_automation_state(opaque_id)
                if (
                    state["paused"]
                    and state["revision"] == int(revision)
                    and not (state["handoff_active"] or state["unresolved_delivery"])
                    and not self.journal.paused
                ):
                    self.change_automation(
                        opaque_id, "resume", uuid4().hex, int(revision), "own-echo-proof"
                    )
                with self._connect() as c:
                    c.execute(
                        "DELETE FROM waha_manual_echoes WHERE provider_message_id=?", (provider_id,)
                    )


class FragmentBatchingMixin(WahaEchoControlsMixin, MessageBatchingMixin):
    """Compatibility composition for the existing supervised WAHA runtime."""

    batching_provider = "waha"

    def list_pending_generations(self, *, now=None):
        with self.journal.lock:
            self.journal.refresh()
            if (
                self.journal.paused
                or self.journal.unresolved
                or self.journal.calls >= getattr(self.journal, "call_cap", 20)
                or self.journal.reserved_tokens >= getattr(self.journal, "token_cap", 500_000)
                or self.journal.reserved_microusd >= getattr(self.journal, "cost_cap", 1_000_000)
            ):
                return []
            if hasattr(self, "authority") and not self.authority.active(self.authority.current()):
                return []
        self._resolve_own_echoes()
        return super().list_pending_generations(now=now)
