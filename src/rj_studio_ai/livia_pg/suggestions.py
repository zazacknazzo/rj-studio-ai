"""Drafts use the existing model ledger and have no path to the delivery queue."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.conversation_context import ConversationContextTooLarge
from rj_studio_ai.deadline import ExecutionDeadline
from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.livia_persona import institution
from rj_studio_ai.ycloud_policy import draft_identity, logical_identity

from . import inbox, interpret, owner_session, pilot, recovery


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conversation: str = Field(pattern="^[a-f0-9]{32}$")
    cursor: str = Field(pattern="^[a-f0-9]{64}$")


def enabled(store):
    # Personal permission expires with the exact window. Never persist it as
    # a company-wide setting or activate the legacy assisted mode.
    if owner_session.personal(store.settings):
        return owner_session.operator_replies(store)
    return getattr(store.journal, "suggestions_enabled", False)


def control(state, action):
    j, store = state.journal, state.store
    if action == "pause" or (action == "resume" and not getattr(j, "manual_only", False)):
        return state.local_control(action)
    if (
        getattr(store.settings, "owner_persona", None)
        or not store.settings.installation_id
        or (
            pilot.supervised(store.settings)
            and (
                not action.startswith("suggestions-")
                or (action == "suggestions-on" and "catalog" not in store.pg.get())
            )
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


def _key(store, db, data, profile):
    ref = data["chat"]["id"]
    care = None
    if getattr(store.pg, "desk", None) is not None:
        from . import memory

        facts = memory.fingerprint(db, ref)
        if not facts:
            return None
        revision, zone = db.execute("SELECT revision,zone FROM agenda_control").fetchone()
        care = (facts, revision, zone)
    return inbox.digest(
        store.journal.scope, ref, data["fingerprint"], profile, store.journal.control_revision, care
    )


def offer(store, db, data, profile):
    from .turn import required

    if not enabled(store) or (
        owner_session.personal(store.settings)
        and (data["reply_mode"] != "ready" or not data["can_reply"])
    ):
        return
    row = inbound(db, data["latest"])
    if (
        not row
        or not row[-1].strip()
        or required(row[-1])
        or row[3] != store.settings.ycloud_phone
        or not pilot.includes(store.settings, row[2])
        or not owner_session.in_window(store, db, row[1])
    ):
        return
    key = _key(store, db, data, profile)
    if not key:
        return
    attempted = logical_identity(row[1]) in store.journal.model_reservations
    drafted = draft_identity(row[1]) in store.journal.model_reservations
    # A return attempt supersedes even a cached draft if the automated turn
    # ends in a veto. Legacy drafts used only the original identity.
    if attempted and drafted:
        return
    cached = getattr(store, "suggestions", {}).get(data["chat"]["id"])
    if cached and cached["revision"] == key:
        data["suggestion"] = cached
    elif (
        not attempted
        and not drafted
        and (
            not owner_session.personal(store.settings)
            or owner_session.permits_call(
                store,
                "generation",
                dict(
                    input_tokens=store.settings.llm_input_token_budget,
                    output_tokens=store.settings.openai_max_output_tokens,
                ),
                reserve_turn=True,
            )
        )
    ):
        data["suggestible"] = key


def _source(store, db, row, data, key):
    """Re-read the sealed thread, including phone replies, delivery state and handoff.

    A write on another thread advances the database seal. It does not change this
    customer's evidence. The store still checks the entire seal on every connection.
    """
    ref = data["chat"]["id"]
    sender = store.settings.ycloud_phone
    accepted = list(store.journal.manual_accepted.values())
    query = inbox.Query(conversation=ref)
    params = ([], sender, [row[2]], sender, ref, ref, sender, sender, accepted, sender)
    if (
        pilot.recipient(db, store.settings, ref) != row[2]
        or not owner_session.in_window(store, db, row[1])
        or inbound(db, data["latest"]) != row
        or inbox.automation_state(db, ref)["revision"] != data["control"]["revision"]
    ):
        return False
    fresh = inbox.history(db, query, params, False, None, False, None)
    return (
        fresh["chat"]["navigation"] == data["chat"]["navigation"]
        and _key(store, db, fresh, store.pg.profile.version) == key
    )


def draft(state, message, identity, *, expired, remote, snapshot, current, revision):
    # Legacy single-model drafts have no contextual review or hold signal.
    if "catalog" not in snapshot and interpret.mode() == "contextual":
        return None
    store = state.store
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

        def eligible(reserved):
            with journal.lock:
                journal.refresh()
                if (
                    expired()
                    or journal.paused
                    or not enabled(store)
                    or journal.control_revision != revision
                    or journal.unresolved != reserved
                    or not recovery.installation_matches(store)
                    or store.pg.profile.version != context.knowledge_version
                    or context.knowledge_version != version
                ):
                    return False
                with store._connect() as db:
                    return not pilot.blocked(db, journal) and current(db)

        deadline = ExecutionDeadline.start(total_seconds=25)
        token = pilot.draft_authority.set((store, message, revision, current))
        try:
            row, _, _ = channel_turn(
                store, state.suggestion_generator, snapshot, context, message, deadline, eligible
            )
        finally:
            pilot.draft_authority.reset(token)
        if (
            not row
            or row["status"] != "approved"
            or not eligible(False)
            or deadline.work_budget() <= 0
        ):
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


def create(company, member, form, expired, *, concurrent=False):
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
        snapshot = store.pg.get()
        revision = j.control_revision
        running = store.drafting = getattr(store, "drafting", {})
        if (
            not key
            or not data["active"]
            or data["cursor"] != form.cursor
            or ((concurrent or getattr(store.pg, "desk", None)) and "catalog" not in snapshot)
        ):
            raise HTTPException(409)
        with store._connect() as db:
            row = inbound(db, data["latest"])

        def current(db):
            return _source(store, db, row, data, key)

        identity = draft_identity(row[1]) if "catalog" in snapshot else logical_identity(row[1])
        if identity in running:
            raise HTTPException(409)
        running[identity] = row[2]
        token = institution.set(company.profile.name)
        # Legacy generators do not have per-purpose revalidation. Keep their lock.
        if concurrent:
            j.lock.release()
        try:
            remote = store.witness.command("status")
            with j.lock:
                j.refresh()
                if not remote.get("active") or not recovery.reconciled(store, remote) or expired():
                    raise HTTPException(409)
            text = draft(
                state,
                InboundMessage("ycloud", *row[1:]),
                row[0],
                expired=expired,
                remote=remote,
                snapshot=snapshot,
                current=current,
                revision=revision,
            )
        except (GenerationFailure, ConversationContextTooLarge):
            raise HTTPException(503, "suggestion_unavailable") from None
        finally:
            if concurrent:
                j.lock.acquire()
            institution.reset(token)
            running.pop(identity)
            store.suggestion_version = getattr(store, "suggestion_version", 0) + 1
        if not text or not text.strip() or len(text) > 4000 or expired():
            return {"ready": False}
        if concurrent:
            with store._connect() as db:
                if not current(db):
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
