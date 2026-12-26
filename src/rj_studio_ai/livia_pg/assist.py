"""Capture-only replies for the private Agenda installation. No provider or model I/O."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field

from rj_studio_ai.conversation_context import ConversationContextLimits, ConversationContextTooLarge
from rj_studio_ai.domain import (
    EventOrigin,
    InboundMessage,
    InboundMessageReceived,
    ProviderEventMetadata,
)
from rj_studio_ai.livia_local import pipeline
from rj_studio_ai.operational_intelligence import VersionedContext
from rj_studio_ai.providers.waha import is_waha_opt_out

from . import agenda, agenda_chat_double, crm, memory
from .inbox import digest
from .interpret import mode as interpretation_mode
from .luna import run_turn
from .turn import inputs, required


def seed(store, text, *, since=0, reason="human_review_required", history=(), attempt=1):
    """Synthetic history, alternating client/team; the last inbound is held for reception."""
    if not store.local_capture or store.interactive or getattr(store, "external_channel", None):
        raise ValueError("isolated_capture_only")
    with store.journal.lock, store._connect() as db:
        customer = store.customer(None)
        stamp = datetime.now(UTC) - timedelta(minutes=since)
        for i, body in enumerate([*history, text]):
            at = stamp - timedelta(minutes=(len(history) - i) * 3)
            key = uuid4().hex
            if i % 2 and i < len(history):
                db.execute(
                    """INSERT INTO human_message_context
                       (conversation_id,provider,provider_message_id,channel_id,body,occurred_at,received_at)
                       SELECT id,provider,?,?,?,?,? FROM conversations
                       WHERE customer_address=? AND provider=?""",
                    (
                        key,
                        store.channel,
                        body,
                        at.isoformat(),
                        at.isoformat(),
                        customer,
                        store.batching_provider,
                    ),
                )
                continue
            event = InboundMessageReceived(
                store.batching_provider,
                key,
                customer,
                store.channel,
                body,
                metadata=ProviderEventMetadata(
                    key, EventOrigin.CUSTOMER, at, message_occurred_at=at
                ),
            )
            store.record_webhook_events(
                (event,), now=at, require_message_provenance=True, suppress_generation=True
            )
        inbound, cid, ref = db.execute(
            """SELECT m.id,m.conversation_id,i.opaque_id FROM messages m
               JOIN conversation_operation_ids i USING(conversation_id)
               WHERE m.provider_message_id=?""",
            (key,),
        ).fetchone()
        db.execute(
            "UPDATE message_processing SET attempt_count=? WHERE inbound_message_id=?",
            (attempt, inbound),
        )
        if reason:
            db.execute(
                "INSERT INTO conversation_handoffs VALUES (?,1,?,?,?,NULL)",
                (cid, uuid4().hex, reason, stamp.isoformat()),
            )
        return ref


def _example(body, care):
    """Synthetic author output only. Never provide the customer a price or a reservation."""
    text = body.casefold()
    if care.get("clarify") or care.get("visits"):
        return agenda_chat_double.answer({"kind": "ask_service"}, care)
    if "antes do casamento" in text:
        return "Lembra em que mês foi ou algum detalhe do cabelo que você quer repetir?"
    if "manutenção" in text:
        if any(
            f.get("title") == "Situação atual" and f.get("value") == "Já retirou"
            for f in care.get("facts", [])
        ):
            return "Oi! Sobre a manutenção, em que dia você consegue vir pra gente avaliar?"
        if any("fita" in str(f.get("value", "")).lower() for f in care.get("fields", [])):
            return "Oi! Sobre a manutenção, você ainda está com as fitas ou já retirou?"
        return "Oi! Vamos combinar sua manutenção? Que dia fica melhor pra você?"
    if "luzes" in text and "mari" in text and "cortar" in text:
        return (
            "Pra conferir se dá pra atender vocês juntas, em que dia vocês pensaram? "
            "Seriam luzes pra você e corte pra Mari, certo?"
        )
    if "mechas" in text and "comprido" in text:
        return (
            "Pra te passar um valor mais preciso, você quer iluminar o cabelo todo "
            "ou só a parte da frente?"
        )
    if "valor" in text or "orçamento" in text:
        return "Oi! Posso te ajudar com o orçamento. Qual é o comprimento do seu cabelo hoje?"
    if "conferir meu horário" in text:
        return "Oi! Você consegue me dizer o serviço pra eu conferir a duração e o horário?"
    if "horário" in text or "agendar" in text:
        return "Oi! Vou conferir a agenda com você. Tem algum outro horário que também funcionaria?"
    return "Oi! Aqui é da recepção. Como posso te ajudar?"


def _simulated(store, inbound, message):
    """Exercise the C contract with two local doubles and no execution authority."""
    frozen = store.profile.snapshot()
    context = VersionedContext(
        store=store,
        salon_knowledge=store.profile,
        limits=ConversationContextLimits(total_input_token_budget=32768),
    ).build(inbound_message_id=inbound, current_body=message.body)
    args = inputs(frozen, context, message, store.channel, desk=store)
    memory.enrich(store, inbound, args)

    def call(purpose, wire):
        if purpose in {"generation", "correction"}:
            text = _example(message.body, args["facts"].get("care_context", {}))
            if wire.get("text", {}).get("format", {}).get("name") == "conversation":
                return json.dumps(dict(message=text, events=[])), None
            return text, None
        sample = json.loads(wire["input"][0]["content"])
        evidence = sample["evidence"]
        # Check against the finite synthetic script, never unconditionally approve.
        good = sample["proposal"] == _example(
            evidence["sources"]["customer"], evidence["sources"].get("care_context", {})
        )
        return json.dumps(
            dict(
                company=evidence["company"],
                version=evidence["version"],
                claims=[]
                if good
                else [
                    dict(
                        category="action",
                        excerpt=sample["proposal"],
                        status="unsupported",
                        references=[],
                        reason="Fora do cenário de teste.",
                    )
                ],
                approved=good,
            )
        ), None

    result = run_turn(**args, call=call)
    return result["final"] if result["status"] == "approved" else None


def _fingerprints(store, db, now, refresh):
    # The private writer rotates its nonce on every commit. Expirations can
    # also change context without a write. Always recompute at acceptance.
    if refresh or db.changed:
        return {}
    prior = getattr(store, "assist_scope", None)
    if prior and prior[0] == store.nonce and (not prior[1] or now < prior[1]):
        return prior[2]
    (expires,) = db.execute(
        """
        SELECT min(deadline) FROM (
            SELECT expires_at FROM care_memory WHERE allowed
            UNION ALL SELECT (f.value->>'expires')::timestamptz FROM crm_profiles p
            CROSS JOIN LATERAL jsonb_each(p.body->'values') f
        ) e(deadline) WHERE deadline>?""",
        (now,),
    ).fetchone()
    store.assist_scope = (store.nonce, expires, {})
    return store.assist_scope[2]


def decorate(store, member, chats, *, refresh=False):
    if not chats:
        return
    with store.journal.lock, store._connect() as db:
        agenda.allowed(
            store.local_capture
            and not agenda.restricted(store, member)
            and store.channel == "simulation-" + member["company"]
        )
        revision, zone = db.execute("SELECT revision,zone FROM agenda_control").fetchone()
        now = datetime.now(UTC)
        keys = _fingerprints(store, db, now, refresh)
        records = {
            ref: fields
            for ref, *fields in db.execute(
                """SELECT DISTINCT ON (c.id) i.opaque_id,m.id,m.provider_message_id,
                    c.customer_address,m.recipient_address,m.body,
                    m.created_at,p.state,EXISTS (
                      SELECT 1 FROM jsonb_array_elements(t.details::jsonb->'stages') stage
                      WHERE (stage->>'attempted')::boolean
                      OR t.details::jsonb->>'source'='simulation'
                      OR t.details::jsonb->>'status'='review'),
                    a.operator_id, EXISTS (
                      SELECT 1 FROM messages outbox JOIN outbound_deliveries d
                      ON d.outbound_message_id=outbox.id
                      WHERE outbox.conversation_id=c.id AND (d.state IN ('failed','unknown')
                      OR d.status_conflict=1
                      OR (d.state='sending' AND d.submission_started_at IS NOT NULL)))
                FROM conversation_operation_ids i JOIN conversations c ON i.conversation_id=c.id
                JOIN messages m ON m.conversation_id=c.id
                JOIN message_processing p ON p.inbound_message_id=m.id
                LEFT JOIN waha_message_batches b ON b.member_id=m.id
                LEFT JOIN private_turns t ON t.inbound=coalesce(b.leader_id,m.id)
                LEFT JOIN conversation_automation_controls ctl ON ctl.conversation_id=c.id
                LEFT JOIN automation_operation_receipts a ON a.conversation_id=c.id
                  AND a.action='pause' AND a.expected_revision=ctl.revision-1
                WHERE i.opaque_id=ANY(?::text[]) AND m.direction='inbound' AND m.provider=?
                ORDER BY c.id,m.id DESC""",
                ([chat["id"] for chat in chats], store.batching_provider),
            )
        }
        cache = store.assist_cache = getattr(store, "assist_cache", {})
        for chat in chats:
            ref = chat["id"]
            messages = chat["messages"]
            chat.update(can_reply=False, reply_mode="blocked", suggestion=None)
            latest = records.get(ref)
            if not messages or not latest or latest[3] != store.channel:
                continue
            mid, provider_id, customer, channel, body, at, state, attempted, owner, blocked = latest
            if ref not in keys:
                keys[ref] = (memory.fingerprint(db, ref), crm.person(db, ref))
            valid, person = keys[ref]
            key = digest(
                store.channel,
                ref,
                customer,
                mid,
                [(m["at"], m["author"], m["text"]) for m in messages],
                store.profile.version,
                revision,
                zone,
                valid,
            )
            until = datetime.fromisoformat(at) + timedelta(hours=24)
            mode = "take"
            recover = False
            if chat["manual"]:
                if owner == digest(member["email"]):
                    mode = "ready"
                elif not owner or owner == store.operator:
                    # A phone intervention or company pause does not confer ownership.
                    chat["action"] = "take"
                else:
                    mode = "other"
                    recover = agenda.manager_access(store, member)
                    chat["action"] = "take" if recover else None
            if blocked or not store.delivery_enabled() or (not chat["action"] and mode != "other"):
                mode = "blocked"
            elif now >= until:
                mode = "window"
            elif any(
                is_waha_opt_out(line)
                for m in messages
                if m["author"] == "Cliente"
                for line in m["text"].splitlines()
            ):
                mode = "optout"
                if chat["action"] == "release":
                    chat["action"] = None
            chat.update(
                review=digest(chat["review"], key, mode, member["email"]),
                reply_mode=mode,
                can_reply=mode == "ready",
                recover=recover,
                transferable=mode == "ready",
            )
            if (
                mode not in ("ready", "take")
                or not (chat["pending"] or chat["manual"])
                or messages[-1]["author"] != "Cliente"
                or messages[-1]["text"] != body
                or state != "suppressed"
                # A pre-inference hold is eligible. Never retry an audited veto
                # or reuse a model reservation for the same incoming message.
                or attempted
                # This local fixture has no model budget. Never present a
                # heuristic example as an audited contextual suggestion.
                or interpretation_mode() == "contextual"
                or not person
                or body.lstrip().casefold().startswith("[foto]")
                or required(body)
                or store.interactive
                or not store.available()
                or store.profile.edition.services is None
            ):
                cache.pop(ref, None)
                continue
            if cache.get(ref, {}).get("revision") != key:
                message = InboundMessage(
                    store.batching_provider, provider_id, customer, channel, body
                )
                try:
                    text = _simulated(store, mid, message)
                except ConversationContextTooLarge:
                    text = None
                cache[ref] = dict(revision=key, text=text, verify="Confira a última mensagem.")
            if cache[ref]["text"]:
                chat["suggestion"] = cache[ref]


def private_chats(db):
    return {
        r[0]
        for r in db.execute(
            """SELECT opaque_id FROM private_drafts d JOIN conversation_operation_ids ids
            ON ids.conversation_id=d.conversation"""
        )
    }


def execute(store, member, command, now):
    """Review and capture share a transaction and the execution lock used by the pump."""
    if member.get("reception") and command.id:
        with store._connect() as db:
            agenda.allowed(command.id not in private_chats(db))
    if command.action == "customer":
        return pipeline.execute(store, command, now)
    with store.journal.lock, store._connect() as db:
        actor = member["email"]
        agenda.allowed(
            store.local_capture
            and not agenda.restricted(store, member)
            and store.channel == "simulation-" + member["company"]
        )
        operation = "reception:" + command.operation
        key = digest(command.model_dump())
        receipt = db.execute(
            "SELECT digest FROM agenda_receipts WHERE actor=? AND operation=?",
            (actor, operation),
        ).fetchone()
        if receipt:
            if receipt[0] != key:
                raise ValueError("operation_conflict")
            return store.view()
        chat = store.reviewed_chat(command.id)
        if not chat:
            raise ValueError("stale_review")
        before = chat["review"]
        decorate(store, member, [chat], refresh=True)
        if command.review != chat["review"]:
            raise ValueError("stale_review")
        if command.action == "manual":
            if not chat["can_reply"]:
                raise ValueError("not_authorized")
        elif command.action != chat["action"] or command.text:
            raise ValueError("invalid_transition")
        if command.action == "take":
            if chat["recover"] and not command.confirmed:
                raise ValueError("confirm_recovery")
            current = store.get_automation_state(command.id)
            store.change_automation(
                command.id, "pause", command.operation, current["revision"], digest(actor)
            )
            result = store.view()
        else:
            result = pipeline.execute(store, command.model_copy(update={"review": before}), now)
            if command.action == "manual":
                # Captured messages also generate a phone pause. Bind the new revision
                # to the actual author, otherwise a second tab can inherit the reply.
                current = store.get_automation_state(command.id)
                store.change_automation(
                    command.id, "pause", uuid4().hex, current["revision"], digest(actor)
                )
                result = store.view()
        db.execute(
            "INSERT INTO agenda_receipts VALUES (?,?,?,'{}'::jsonb)", (actor, operation, key)
        )
        return result


class Transfer(BaseModel, extra="forbid"):
    conversation: str = Field(pattern="^[a-f0-9]{32}$")
    review: str = Field(pattern="^[a-f0-9]{64}$")
    operation: str = Field(pattern="^[a-f0-9]{32}$")
    owner: str = Field(max_length=200)


def transfer(store, member, form, owners):
    """An assignment is never a transfer. Keep the automation paused throughout."""
    agenda.allowed(form.owner in owners and form.owner != member["email"])
    agenda.allowed(store.local_capture and not getattr(store, "external_channel", None))
    with store.journal.lock, store._connect() as db:
        agenda.allowed(form.conversation not in private_chats(db))
        chat = store.reviewed_chat(form.conversation)
        if not chat:
            raise HTTPException(409)
        decorate(store, member, [chat], refresh=True)
        if not chat.get("transferable") or form.review != chat["review"]:
            raise HTTPException(409, "A conversa mudou. Confira quem está atendendo.")
        current = store.get_automation_state(form.conversation)
        try:
            result = store.change_automation(
                form.conversation, "pause", form.operation, current["revision"], digest(form.owner)
            )
        except ValueError:
            raise HTTPException(409) from None
        db.execute(
            "INSERT INTO agenda_receipts VALUES (?,?,?,?::jsonb)",
            (
                member["email"],
                "transfer:" + form.operation,
                digest(form.model_dump()),
                json.dumps(
                    dict(to=form.owner, conversation=form.conversation, revision=result["revision"])
                ),
            ),
        )
