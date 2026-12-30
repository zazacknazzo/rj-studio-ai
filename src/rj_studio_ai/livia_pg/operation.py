"""Only company members receive real messages. Never serialize provider diagnostics wholesale."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from hashlib import sha256
from threading import Thread

import uvicorn
from fastapi import HTTPException

from . import inbox, owner_session, pilot, resumption
from .gateway import create_gateway
from .recovery import manual_blocked


@asynccontextmanager
async def serve_gateway(folder, pumps):
    if folder is None:
        yield
        return
    gateway = create_gateway(folder, {k: p.store for k, p in pumps.items()})
    for key, status in gateway.state.channel_status.items():
        pumps[key].store.gateway_status = status
    async with gateway.router.lifespan_context(gateway):
        server = uvicorn.Server(
            uvicorn.Config(
                gateway,
                host="0.0.0.0",
                port=4186,
                access_log=False,
                proxy_headers=False,
                lifespan="off",
            )
        )
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.should_exit = True
            thread.join()


def overview(channel, *, include_messages=True):
    state = channel.state
    report = state.local_status()
    rows = []
    if include_messages and not pilot.supervised(state.store.settings):
        with state.store._connect() as db:
            rows = db.execute(
                "SELECT m.direction,m.body,m.created_at,d.state FROM messages m "
                "JOIN conversations c ON c.id=m.conversation_id "
                "LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id "
                "WHERE c.provider='ycloud' AND c.customer_address=? ORDER BY m.id DESC LIMIT 50",
                (state.store.settings.ycloud_participants[0],),
            ).fetchall()
    profile = state.store.pg.get()
    current = participant_control(state.store)
    unsafe = False
    if pilot.supervised(state.store.settings):
        with state.store._connect() as db:
            unsafe = pilot.blocked(db, state.store.journal)
    return dict(
        participant=current,
        publication=profile["id"],
        facts=len(profile["document"]["facts"]),
        response_mode=profile["document"]["personality"]["response_mode"],
        price_style=profile["document"]["personality"]["price_style"],
        revision=report["control_revision"],
        paused=report["paused"] or getattr(state.journal, "manual_only", False),
        offline=report["paused"],
        assisted=bool(
            getattr(state.store.settings, "installation_id", None)
            and not pilot.supervised(state.store.settings)
        ),
        suggestions_supported=not owner_session.personal(state.store.settings)
        and bool(
            getattr(state.store.settings, "installation_id", None)
            and (not pilot.supervised(state.store.settings) or "catalog" in profile)
        ),
        suggestions=getattr(state.journal, "suggestions_enabled", False),
        active=report["egress"] and not unsafe,
        uncertain=max(int(unsafe), report["uncertain_deliveries"]),
        pending=report["human_conversations"],
        messages=list(reversed(rows)),
    )


def participant_control(store, ref=None):
    if pilot.supervised(store.settings):
        if not ref:
            return None
        with store._connect() as db:
            if not pilot.recipient(db, store.settings, ref):
                return None
            unsafe = pilot.blocked(db, store.journal)
        current = store.get_automation_state(ref)
        if unsafe:
            current["unresolved_delivery"] = True
        return current
    with store._connect() as db:
        rows = db.execute(
            "SELECT ids.opaque_id FROM conversations c "
            "JOIN conversation_operation_ids ids ON ids.conversation_id=c.id "
            "WHERE c.provider='ycloud' AND c.customer_address=?",
            (store.settings.ycloud_participants[0],),
        ).fetchall()
        unsafe = manual_blocked(db, store.journal)
    if len(rows) != 1:
        return None
    current = store.get_automation_state(rows[0][0])
    if unsafe:
        current["unresolved_delivery"] = True
    return current


def reviewed_intervention(company, member, form, expired):
    """Recheck the operator-bound full snapshot under the existing channel fence."""
    if member["role"] != "operator":
        raise HTTPException(403)
    channel = getattr(company, "external_channel", None)
    if not channel or not form.confirmed:
        raise HTTPException(409)
    store = channel.state.store
    if not store.journal.lock.acquire(blocking=False):
        raise HTTPException(503)
    try:
        fresh = inbox.read(company, member, inbox.Query(conversation=form.conversation), live=True)
        if (
            not fresh.get("live_control")
            or fresh["action"] != form.action
            or fresh["cursor"] != form.cursor
            or fresh.get("resume_pending", False) != form.resume_pending
        ):
            raise HTTPException(409, "review_required")
        current = participant_control(store, form.conversation)
        if (
            not current
            or current["conversation_id"] != form.conversation
            or current["revision"] != fresh["control"]["revision"]
        ):
            raise HTTPException(409, "review_required")
        if expired():
            raise HTTPException(401)
        if form.action == "resolve" and fresh.get("appointment_only"):
            # The authenticated cursor binds this exact episode, participant, operator,
            # and sealed DB revision. A human pause outlives completion of the request.
            if not current["paused"] or current["handoff_active"] or fresh["blocked"]:
                raise HTTPException(409, "review_required")
            with store._connect() as db:
                changed = db.execute(
                    """
                UPDATE appointment_intakes i SET state='released',updated_at=?
                FROM conversation_operation_ids ids
                WHERE i.conversation_id=ids.conversation_id AND ids.opaque_id=?
                AND i.state='handoff' AND i.request_kind='interest'
                AND NOT EXISTS(SELECT 1 FROM conversation_handoffs h
                               WHERE h.conversation_id=i.conversation_id AND h.active=1)
                """,
                    (datetime.now(UTC).isoformat(), form.conversation),
                ).rowcount
                if changed != 1:
                    raise HTTPException(409, "review_required")
            return dict(operation=form.operation, applied=True)
        # A reviewed exception binds one pending message to this same resume receipt.
        args = dict(
            conversation_id=form.conversation,
            revision=current["revision"],
            operation=form.operation,
            confirmed=True,
            episode=current["handoff_episode"],
        )
        try:
            actor = sha256(member["email"].encode()).hexdigest()
            if form.resume_pending:
                with store._connect() as db:
                    inbound = resumption.candidate(store, db, fresh)
                    if not inbound or form.action != "return" or expired():
                        raise ValueError("review_required")
                    result = intervene(store, form.action, args, actor)
                    resumption.queue(db, form.operation, inbound, result["revision"])
                channel.state.processing.wake()
            else:
                intervene(store, form.action, args, actor)
        except (LookupError, ValueError):
            raise HTTPException(409, "review_required") from None
        return dict(operation=form.operation, applied=True)
    finally:
        store.journal.lock.release()


def intervene(store, action, form, operator):
    """Resolve the participant on the server. Never take a recipient from the browser."""
    with store.journal.lock:
        current = participant_control(store, form.get("conversation_id"))
        if (
            not current
            or type(form.get("revision")) is not int
            or current["revision"] != form["revision"]
            or current["conversation_id"] != form.get("conversation_id")
            or (
                action != "take"
                and (current["unresolved_delivery"] or current["in_flight_possible"])
            )
        ):
            raise ValueError("review_required")
        if action == "resolve":
            if form.get("confirmed") is not True:
                raise ValueError("confirmation_required")
            return store.release_operational_handoff(
                current["conversation_id"], current["revision"], form.get("episode")
            )
        if action not in ("take", "return") or not isinstance(form.get("operation"), str):
            raise ValueError("invalid_action")
        return store.change_automation(
            current["conversation_id"],
            "pause" if action == "take" else "resume",
            form["operation"],
            current["revision"],
            operator,
        )
