"""Drafts use the existing model ledger and have no path to the delivery queue."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.conversation_context import ConversationContextTooLarge
from rj_studio_ai.deadline import ExecutionDeadline
from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.livia_persona import institution
from rj_studio_ai.ycloud_policy import logical_identity

from . import inbox, pilot, recovery


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conversation: str = Field(pattern="^[a-f0-9]{32}$")
    cursor: str = Field(pattern="^[a-f0-9]{64}$")


def control(state, action):
    j, store = state.journal, state.store
    if action == "pause" or (action == "resume" and not getattr(j, "manual_only", False)):
        return state.local_control(action)
    if not store.settings.installation_id or (
        pilot.supervised(store.settings)
        and (
            not action.startswith("suggestions-")
            or (action == "suggestions-on" and "catalog" not in store.pg.get())
        )
    ):
        raise HTTPException(409)
    # Clearing manual mode is possible only behind the hard stop. Activation
    # then rechecks the witness and creates a fresh admission cutoff.
    if action == "resume" and not j.paused:
        state.local_control("pause")
        j.refresh()
    j.append(
        dict(
            kind="ycloud_operator_settings",
            control_revision=j.control_revision,
            manual_only=j.manual_only if action.startswith("suggestions-") else action == "manual",
            suggestions_enabled=action == "suggestions-on"
            if action.startswith("suggestions-")
            else j.suggestions_enabled,
        )
    )
    j.refresh()
    if action == "manual":
        store.suppress_unstarted_generations()
    if action in {"manual", "resume"} and j.paused:
        state.local_control("resume")


def inbound(db, identity):
    # A fragment is never a new model budget. Reconstruct the original leader
    # and literal batch even when it ended in a factual veto or a human hold.
    return db.execute(
        """
        SELECT m.id, m.provider_message_id, c.customer_address, m.recipient_address,
               coalesce((SELECT string_agg(t.body, chr(10) ORDER BY b.position)
                   FROM waha_message_batches b JOIN messages t ON t.id=b.member_id
                   WHERE b.leader_id=m.id AND t.conversation_id=c.id
                   AND t.provider=m.provider AND t.direction='inbound'
                   AND t.recipient_address=m.recipient_address), m.body)
        FROM messages latest
        LEFT JOIN waha_message_batches part ON part.member_id=latest.id
        JOIN messages m ON m.id=coalesce(part.leader_id,latest.id)
          AND m.conversation_id=latest.conversation_id
        JOIN conversations c ON c.id=m.conversation_id
        JOIN message_processing p ON p.inbound_message_id=m.id
        WHERE latest.id=? AND latest.direction='inbound'
        AND m.direction='inbound' AND m.provider='ycloud'
        AND p.state='suppressed'
        AND NOT EXISTS (SELECT 1 FROM messages n WHERE n.conversation_id=c.id
                        AND n.direction='inbound' AND n.id>latest.id)
        """,
        (int(identity[1:]),),
    ).fetchone()


def offer(store, db, data, profile):
    from .turn import required

    row = inbound(db, data["latest"])
    if (
        not row
        or not row[-1].strip()
        or required(row[-1])
        or row[3] != store.settings.ycloud_phone
        or not pilot.includes(store.settings, row[2])
    ):
        return
    key = inbox.digest(
        store.journal.scope,
        data["chat"]["id"],
        data["fingerprint"],
        profile,
        store.journal.control_revision,
    )
    cached = getattr(store, "suggestions", {}).get(data["chat"]["id"])
    if cached and cached["revision"] == key:
        data["suggestion"] = cached
    elif logical_identity(row[1]) not in store.journal.model_reservations:
        data["suggestible"] = key


def draft(state, message, identity, *, expired, remote):
    store = state.store
    snapshot = store.pg.get()
    context = state.suggestion_context.build(
        inbound_message_id=identity, current_body=message.body, lock_timeout=3
    )
    if "catalog" in snapshot:
        from .turn import required
        from .ycloud import channel_turn, supports_audit

        if required(message.body) or not supports_audit(store, remote):
            return None
        version = snapshot["id"]
        journal = store.journal
        revision = journal.control_revision
        sealed = journal.db_digest

        def eligible(reserved):
            journal.refresh()
            return (
                not expired()
                and not journal.paused
                and journal.suggestions_enabled
                and journal.control_revision == revision
                and journal.db_digest == sealed
                and journal.unresolved == reserved
                and recovery.installation_matches(store)
                and store.pg.profile.version == context.knowledge_version == version
            )

        # create() holds the journal lock from the signed cursor to cache insertion.
        # Publication takes a separate lock and must be checked after every request.
        deadline = ExecutionDeadline.start(total_seconds=25)
        token = pilot.draft_authority.set((store, message, revision, sealed))
        try:
            row, _ = channel_turn(
                store, state.suggestion_generator, snapshot, context, message, deadline, eligible
            )
        finally:
            pilot.draft_authority.reset(token)
        if row["status"] != "approved" or not eligible(False) or deadline.work_budget() <= 0:
            return None
        return row["final"]
    generated = state.suggestion_generator.generate(message, context=context, remaining_budget=15)
    if generated.trusted_reply is not None:
        return generated.trusted_reply.body
    proposal = generated.decision
    final = finalize_reply(proposal, customer_message=message.body, context=context)
    if final.handoff or getattr(final, "guard_code", None):
        return None
    return final.reply_text


def create(company, member, form, expired):
    channel = getattr(company, "external_channel", None)
    if not channel or member["role"] != "operator":
        raise HTTPException(403)
    state = channel.state
    store, j = state.store, state.journal
    if not j.lock.acquire(blocking=False):
        raise HTTPException(409)
    try:
        data = inbox.read(company, member, inbox.Query(conversation=form.conversation), live=True)
        key = data.get("suggestible")
        if not key or not data["active"] or data["cursor"] != form.cursor:
            raise HTTPException(409)
        with store._connect() as db:
            row = inbound(db, data["latest"])
        remote = store.witness.command("status")
        if not remote.get("active") or not recovery.reconciled(store, remote) or expired():
            raise HTTPException(409)
        token = institution.set(company.profile.name)
        try:
            text = draft(
                state,
                InboundMessage("ycloud", *row[1:]),
                row[0],
                expired=expired,
                remote=remote,
            )
        except (GenerationFailure, ConversationContextTooLarge):
            raise HTTPException(503, "suggestion_unavailable") from None
        finally:
            institution.reset(token)
            store.suggestion_version = getattr(store, "suggestion_version", 0) + 1
        if not text or not text.strip() or len(text) > 4000 or expired():
            return {"ready": False}
        cache = store.suggestions = getattr(store, "suggestions", {})
        cache.pop(form.conversation, None)
        if len(cache) >= 100:
            cache.pop(next(iter(cache)))
        cache[form.conversation] = dict(
            revision=key, verify="Revise o texto antes de enviar.", text=text
        )
        return {"ready": True}
    finally:
        j.lock.release()
