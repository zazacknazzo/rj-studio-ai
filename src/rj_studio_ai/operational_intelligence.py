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
from rj_studio_ai.knowledge_versions import Personality, SnapshotKnowledge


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
        frozen = SnapshotKnowledge(snapshot["document"]["facts"])
        context = ConversationContextBuilder(
            store=self._store, salon_knowledge=frozen, limits=self._limits
        ).build(**kwargs)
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
        return replace(
            context,
            knowledge=tuple(narrow_price_fact(f, query) for f in context.knowledge),
            knowledge_version=snapshot["id"],
            personality_version=snapshot["id"],
            personality_instructions=Personality.model_validate(
                snapshot["document"]["personality"]
            ).instructions(),
        )


def trace_recorder(versions, scope):
    def record(inbound_id, context, decision, handoff):
        refs = list(decision.knowledge_refs) if decision is not None and handoff is None else []
        versions.trace(
            scope,
            inbound_id,
            {
                "knowledge_version": context.knowledge_version,
                "personality_version": context.personality_version,
                "intents": [i.value for i in decision.intents] if decision is not None else [],
                "facts": [
                    {"id": f.id, "statement": f.statement, "source": f.source}
                    for f in context.knowledge
                    if f.id in refs
                ],
                "decision": "human_handoff" if handoff else "reply_prepared",
                "reason": handoff.value if handoff else None,
            },
        )

    return record


class FragmentBatchingMixin:
    """Bounded debounce with an immutable durable leader and original messages.

    A batch commits before any model call. Replays/restarts reuse the same leader;
    absorbed Messages are terminal without creating additional AI Replies.
    """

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

    def list_pending_generations(self, *, now=None):
        with self.journal.lock:
            self.journal.refresh()
            if (
                self.journal.paused
                or self.journal.unresolved
                or self.journal.calls >= 20
                or self.journal.reserved_tokens >= 500_000
                or self.journal.reserved_microusd >= 1_000_000
            ):
                return []
            if hasattr(self, "authority") and not self.authority.active(self.authority.current()):
                return []
        self._resolve_own_echoes()
        now = now or datetime.now(UTC)
        with self._connect() as c:
            c.execute("BEGIN IMMEDIATE")
            rows = c.execute(
                "SELECT m.id,m.conversation_id,m.body,m.created_at FROM messages m "
                "JOIN message_processing p ON p.inbound_message_id=m.id "
                "WHERE m.provider='waha' AND p.state='retryable' AND p.attempt_count=0 "
                "AND NOT EXISTS(SELECT 1 FROM waha_message_batches b WHERE b.leader_id=m.id) "
                "ORDER BY m.conversation_id,m.id"
            ).fetchall()
            waiting = set()
            for _, items in groupby(rows, key=lambda r: r[1]):
                candidates = list(items)
                group = [candidates[0]]
                for row in candidates[1:8]:
                    gap = (
                        datetime.fromisoformat(row[3]) - datetime.fromisoformat(group[-1][3])
                    ).total_seconds()
                    if gap > 1.8 or len("\n".join(x[2] for x in (*group, row)).encode()) > 4096:
                        break
                    group.append(row)
                first_age = (now - datetime.fromisoformat(group[0][3])).total_seconds()
                last_age = (now - datetime.fromisoformat(group[-1][3])).total_seconds()
                last_body = group[-1][2].strip()
                quiet = (
                    0.45
                    if last_body.endswith(("?", "!", "."))
                    else 1.2
                    if len(last_body) < 40
                    else 0.7
                )
                if last_age < quiet and first_age < 3.0 and len(group) < 8:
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
