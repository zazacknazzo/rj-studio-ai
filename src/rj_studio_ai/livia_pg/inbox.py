"""Read-only inbox. All identifiers are resolved inside the member's sealed channel."""

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.automation_operations import automation_state
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.livia_local.state import REASONS

from . import interpret, owner_session, pilot
from .recovery import manual_blocked

LABELS = {
    **REASONS,
    "appointment_interest_collected": "Agendamento a confirmar",
    "appointment_change_requested": "Alteração de agendamento",
    "appointment_intake_limit": "Revisão de agendamento",
    "human_review_required": "Revisão humana",
    "personalized_technical_risk": "Avaliação profissional",
    "alleged_damage": "Relato de dano",
    "requires_human_consultation": "Consulta à equipe",
    "approved_handoff_condition": "Regra da empresa",
    "unavailable_mandatory_policy": "Política sem confirmação",
    "missing_reply_plan": "Resposta indisponível",
    "missing_critical_fact": "Dado sem confirmação",
    "unsafe_reply_surface": "Resposta bloqueada por segurança",
    "model_requested_handoff": "Revisão solicitada pela Lívia",
}


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    view: Literal["all", "auto", "pending", "paused", "queue", "clients", "technical"] = "all"
    search: str = Field(default="", max_length=120, pattern=r"^[^\x00]*$")
    conversation: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    after: str | None = Field(default=None, pattern="^([a-f0-9]{32}|[mh][0-9]{1,19})$")
    head: str | None = Field(default=None, pattern="^[mh][0-9]{1,19}$")
    fingerprint: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    cursor: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")


@dataclass(frozen=True)
class ReviewedSuggestion:
    """Separate customer-facing output from a trusted review, never a rejected answer."""

    revision: str
    disposition: Literal["approved", "factual_veto", "security_veto", "unsupported"]
    verify: str
    customer_text: str


def suggestion(review, revision, reason, technical):
    if (
        reason not in {"appointment_interest_collected", "appointment_change_requested"}
        or technical
        or not isinstance(review, ReviewedSuggestion)
        or review.revision != revision
        or review.disposition != "approved"
        or not isinstance(review.verify, str)
        or not isinstance(review.customer_text, str)
        or not review.verify.strip()
        or review.verify.strip().casefold() == review.customer_text.strip().casefold()
        or len(review.verify) > 240
        or len(review.customer_text) > 1000
        or any(ord(c) < 32 for c in review.verify + review.customer_text)
        or not review.customer_text.strip()
    ):
        return None
    return dict(revision=revision, verify=review.verify, text=review.customer_text)


def digest(*parts):
    return sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


# Restrict to the configured participant(s) AND sender. Never use browser-supplied addresses.
# The gateway independently enforces the configured audience.
EVENTS = """
WITH scope AS (
    SELECT c.id, c.customer_address, ids.opaque_id AS ref, right(c.customer_address,4) AS suffix,
           a.paused=1 AS paused, h.conversation_id IS NOT NULL AS has_handoff,
           CASE WHEN i.conversation_id IS NOT NULL THEN 'appointment_interest_collected'
                ELSE h.reason_code END AS reason,
           coalesce(h.owner_token,i.handoff_token) AS owner_token,
           coalesce(h.activated_at,i.updated_at)::timestamptz AS since,
           c.customer_address=ANY(?::text[]) AS revoked
    FROM conversations c JOIN conversation_operation_ids ids ON ids.conversation_id=c.id
    LEFT JOIN conversation_automation_controls a ON a.conversation_id=c.id
    LEFT JOIN conversation_handoffs h ON h.conversation_id=c.id AND h.active=1
    LEFT JOIN appointment_intakes i ON h.conversation_id IS NULL AND i.conversation_id=c.id
      AND i.state='handoff' AND i.request_kind='interest'
      AND EXISTS (SELECT 1 FROM messages x WHERE x.conversation_id=c.id
                  AND x.id=i.last_inbound_message_id AND x.direction='inbound'
                  AND x.provider='ycloud' AND x.recipient_address=?)
    WHERE c.provider='ycloud' AND c.customer_address=ANY(?::text[])
    AND (a.channel_id IS NULL OR a.channel_id=?)
    AND (?::text IS NULL OR ids.opaque_id=?)
), events AS (
    SELECT s.id AS cid, coalesce((
        SELECT r.message_occurred_at::timestamptz FROM inbound_event_receipts r
        WHERE m.direction='inbound' AND r.provider=m.provider
        AND r.provider_message_id=m.provider_message_id AND r.channel_id=m.recipient_address
        AND r.customer_address=s.customer_address
        AND r.message_occurred_at::timestamptz<=least(r.occurred_at::timestamptz,
                                                     r.received_at::timestamptz)
        ORDER BY r.id LIMIT 1), m.created_at::timestamptz) AS at,
        'm'||m.id AS uid, m.id AS seq,
        m.direction='inbound' AS incoming, m.body AS body, d.state AS delivery,
        (d.state IN ('failed','unknown') OR d.status_conflict=1) AS incident,
        d.updated_at::timestamptz AS changed
    FROM scope s JOIN messages m ON m.conversation_id=s.id
    LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id
    WHERE m.provider='ycloud' AND ((m.direction='inbound' AND m.recipient_address=?)
        OR (m.direction='outbound' AND d.provider='ycloud' AND d.provider_channel_id=?))
    UNION ALL
    SELECT s.id, t.received_at::timestamptz, 'h'||t.id, t.id, false, t.body,
      CASE WHEN encode(sha256(convert_to(t.provider_message_id,'UTF8')),'hex')=ANY(?::text[])
           THEN coalesce(p.status,'accepted') END,
      coalesce(p.status='failed',false), p.updated_at::timestamptz
    FROM scope s JOIN human_message_context t ON t.conversation_id=s.id
    LEFT JOIN pending_delivery_statuses p ON p.provider=t.provider
        AND p.provider_message_id=t.provider_message_id
    WHERE t.provider='ycloud' AND t.channel_id=?
    AND NOT EXISTS (SELECT 1 FROM outbound_deliveries d WHERE d.provider=t.provider
        AND d.recipient_address=s.customer_address AND d.provider_channel_id=t.channel_id
        AND d.provider_message_id=t.provider_message_id)
)
"""

SUMMARY = """
, stats AS (
    SELECT cid, min(changed) FILTER (WHERE incident) AS failure,
        bool_or(strpos(lower(body),lower(?))>0) AS matches
    FROM events GROUP BY cid
), latest AS (
    SELECT DISTINCT ON (cid) cid, at, left(body,180) AS preview,
        CASE WHEN incident AND delivery NOT IN ('failed','unknown')
        THEN 'conflict' ELSE delivery END AS delivery
    FROM events ORDER BY cid, at DESC, seq DESC, uid DESC
), summary AS (
    SELECT ref, 'Contato '||translate(left(ref,5),'0123456789abcdef','ABCDEFGHJKLMNPQR')
        ||' · '||suffix AS name, coalesce(paused,false) AS paused,
        reason, least(since,failure) AS waiting, failure IS NOT NULL OR
        coalesce(reason IN ('generation_unavailable','missing_reply_plan'),false) AS tech,
        at, preview, delivery, matches, failure IS NOT NULL AS failed, owner_token, failure,
        NOT coalesce(paused,false) AND NOT revoked AND NOT has_handoff
            AND failure IS NULL AS automatable
    FROM scope JOIN stats ON cid=id JOIN latest USING(cid)
)
"""


def describe(row, active):
    (
        ref,
        name,
        paused,
        reason,
        since,
        tech,
        at,
        preview,
        delivery,
        _,
        failed,
        owner,
        failure,
        automatable,
    ) = row
    label = LABELS.get(reason, "Motivo desconhecido") if reason else ""
    if failed:
        label = (label + " · " if label else "") + "Verificar entrega"
    return dict(
        id=ref,
        navigation=digest(ref, owner, reason, str(since), str(failure)),
        name=name,
        paused=paused,
        pending=since is not None,
        technical=tech,
        reason=label,
        since=since,
        at=at,
        preview=preview,
        delivery=delivery,
        automatic=active and automatable,
    )


def listing(db, query, params, active):
    queue = query.view in ("queue", "clients", "technical")
    where = {
        "all": "true",
        "paused": "paused",
        "auto": "automatable" if active else "false",
        "pending": "waiting IS NOT NULL",
        "queue": "waiting IS NOT NULL",
        "clients": "waiting IS NOT NULL AND NOT tech",
        "technical": "tech",
    }[query.view]
    order = "waiting, ref" if queue else "at DESC, ref"
    result = db.execute(
        EVENTS
        + SUMMARY
        + f"""
        , filtered AS (
            SELECT *, row_number() OVER (ORDER BY {order}) AS n FROM summary
            WHERE {where} AND (matches OR strpos(lower(name),lower(?))>0)
        )
        SELECT ref,name,paused,reason,waiting,tech,at,preview,delivery,matches,failed,
            owner_token,failure,automatable,
            (SELECT count(*) FROM summary WHERE waiting IS NOT NULL),
            (SELECT count(*) FROM filtered)
        FROM (SELECT 1) seed LEFT JOIN LATERAL (
            SELECT * FROM filtered WHERE ?::text IS NULL OR
                n>(SELECT n FROM filtered WHERE ref=?) ORDER BY n LIMIT 31
        ) page ON true ORDER BY n
        """,
        (*params, query.search, query.search, query.after, query.after),
    ).fetchall()
    items = [describe(row[:-2], active) for row in result[:30] if row[0]]
    if query.after and not items:
        raise HTTPException(409)
    return dict(
        items=items,
        pending=result[0][-2],
        total=result[0][-1],
        next=items[-1]["id"] if len(result) > 30 else None,
    )


def pending_appointment(db, params):
    """Only show the intake matching the current, in-scope appointment episode."""
    row = db.execute(
        EVENTS
        + """
        SELECT i.desired_service, i.preferred_day, i.preferred_time,
               i.professional_preference, s.since, EXISTS (
                   SELECT 1 FROM events e WHERE e.cid=s.id AND e.incoming
                   AND e.seq>coalesce((SELECT max(member_id) FROM waha_message_batches
                                      WHERE leader_id=i.last_inbound_message_id),
                                     i.last_inbound_message_id)
               )
        FROM scope s JOIN appointment_intakes i
          ON i.conversation_id=s.id AND i.handoff_token=s.owner_token
        JOIN events m ON m.cid=s.id AND m.incoming AND m.seq=i.last_inbound_message_id
        WHERE s.reason='appointment_interest_collected'
          AND i.state='handoff' AND i.request_kind='interest'
        """,
        params,
    ).fetchone()
    if row:
        return dict(
            desired_service=row[0],
            preferred_day=row[1],
            preferred_time=row[2],
            professional_preference=row[3],
            forwarded_at=row[4],
            follow_up=row[5],
        )
    return None


def history(db, query, params, active, revision, operator, reviewer):
    row = db.execute(EVENTS + SUMMARY + "SELECT * FROM summary", (*params, "")).fetchone()
    if not row:
        raise HTTPException(404)
    chat = describe(row, active)
    # Only prepend when every earlier event (including delivery state) still matches.
    # Late arrivals, retention and corrections fall back to anchored reconciliation.
    delta = False
    fingerprint = None
    if not query.after and not query.search:
        if operator and row[3] == "appointment_interest_collected":
            appointment = pending_appointment(db, params)
            if appointment:
                chat["appointment"] = appointment
        whole, prefix = db.execute(
            EVENTS
            + """
            , signatures AS (
              SELECT e.*, encode(sha256(convert_to(row_to_json(e)::text,'UTF8')),'hex') AS sig
              FROM events e
            ), mark AS (SELECT at,seq,uid FROM events WHERE uid=?)
            SELECT encode(sha256(convert_to(string_agg(sig,'' ORDER BY at,seq,uid),'UTF8')),'hex'),
                   encode(sha256(convert_to(string_agg(sig,'' ORDER BY at,seq,uid)
                   FILTER (WHERE (at,seq,uid)<=(SELECT * FROM mark)),'UTF8')),'hex')
            FROM signatures
        """,
            (*params, query.head),
        ).fetchone()
        fingerprint = digest(query.conversation, whole)
        delta = bool(
            query.head and prefix and query.fingerprint == digest(query.conversation, prefix)
        )
    rows = db.execute(
        EVENTS
        + """
        SELECT uid,at,incoming,body,delivery,incident FROM events
        WHERE strpos(lower(body),lower(?))>0 AND (?::text IS NULL OR
            (at,seq,uid)<(SELECT at,seq,uid FROM events WHERE uid=?))
        ORDER BY at DESC,seq DESC,uid DESC LIMIT 41
        """,
        (*params, query.search, query.after, query.after),
    ).fetchall()
    if query.after and not rows:
        raise HTTPException(409)
    items = [
        dict(
            id=uid,
            at=at,
            text=body,
            delivery="conflict" if incident and delivery not in ("failed", "unknown") else delivery,
            incident=bool(incident),
            author="Cliente" if incoming else "Equipe" if uid.startswith("h") else "Lívia",
        )
        for uid, at, incoming, body, delivery, incident in rows[:40]
    ]
    if delta:
        boundary = next((i for i, item in enumerate(items) if item["id"] == query.head), None)
        if boundary is None:
            delta = False
        else:
            items = items[:boundary]
    approved = None
    if operator and reviewer and chat["pending"]:
        key = digest(revision, chat["id"])
        approved = suggestion(reviewer(key), key, row[3], chat["technical"])
    return dict(
        chat=chat,
        latest=rows[0][0] if rows and not query.after and not query.search else None,
        delta=delta,
        fingerprint=fingerprint,
        items=items,
        next=items[-1]["id"] if not delta and len(rows) > 40 else None,
        suggestion=approved,
    )


class Intervention(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conversation: str = Field(pattern="^[a-f0-9]{32}$")
    cursor: str = Field(pattern="^[a-f0-9]{64}$")
    operation: str = Field(pattern="^[a-f0-9]{32}$")
    action: Literal["take", "resolve", "return"]
    confirmed: bool
    resume_pending: bool = False


def live_review(
    db, data, ref, member, manual, uncertain, window, supervised=False, *, personal_active=None
):
    # Resolve an episode only after taking the chat.
    state = automation_state(db, ref)
    blocked = state["unresolved_delivery"] or state["in_flight_possible"]
    blocked = blocked or uncertain
    owner = None
    # Taking a chat and permission to send have distinct receipts.
    personal = personal_active is not None
    if (manual or personal) and state["paused"]:
        owner = db.execute(
            "SELECT r.operator_id FROM automation_operation_receipts r "
            "JOIN conversation_operation_ids i USING(conversation_id) "
            "WHERE i.opaque_id=? AND r.expected_revision=? AND r.action='pause'",
            (ref, state["revision"] - 1),
        ).fetchone()
    mine = bool(owner and owner[0] == sha256(member["email"].encode()).hexdigest())
    action = None
    if not state["paused"] or (manual and not owner and not blocked):
        action = "take"
    elif not state["handoff_active"] and data["chat"].get("appointment"):
        # A pending appointment does not confer ownership or pause automation.
        if mine and not blocked:
            action = "resolve"
            data["appointment_only"] = True
    elif not blocked and (not supervised or mine):
        action = "resolve" if state["handoff_active"] else "return"
    mode = None
    if personal:
        if blocked or (state["paused"] and not mine and action != "take"):
            mode = "blocked"
        elif manual and window and action == "take" and not personal_active:
            mode = "take"
        elif manual and mine and window:
            mode = "ready"
            if not personal_active and action == "return":
                action = None
        elif not personal_active:
            mode = "offline"
            action = None
        else:
            mode = "personal_waiting" if manual and mine else "personal"
    elif manual:
        mode = (
            "blocked"
            if blocked
            else "take"
            if action == "take"
            else "other"
            if not mine
            else "ready"
            if window
            else "window"
        )
    data.update(
        live_control=True,
        can_reply=bool(manual and mine and window and not blocked),
        reply_mode=mode,
        control=dict(last=data["latest"], revision=state["revision"]),
        action=action,
        blocked=blocked,
    )


def read(company, member, query, *, reviewer=None, live=False):
    channel = getattr(company, "external_channel", None)
    operator = member["role"] == "operator"
    info = dict(company=company.profile.name, operator=operator)
    if channel is None or channel.state.store.settings.ycloud_operation_mode != "continuous":
        return dict(info, connected=False)
    store = channel.state.store
    if (
        not store.pg
        or store.pg.gate.store is not company
        or store.pg.profile is not company.profile
    ):
        raise HTTPException(503)
    journal = store.journal
    if not journal.lock.acquire(blocking=False):
        raise HTTPException(503)
    try:
        journal.refresh()
        sender = store.settings.ycloud_phone
        participants = list(store.settings.ycloud_participants)
        if not sender or not participants:
            raise HTTPException(503)
        monthly = journal.monthly_budget_status()
        supervised = pilot.supervised(store.settings)
        if supervised and (
            not pilot.valid(store.settings) or member["company"] != store.pg.gate.binding[0]
        ):
            raise HTTPException(403)
        if pilot.general(store.settings):
            with store._connect() as db:
                participants = [
                    p
                    for (p,) in db.execute(
                        "SELECT DISTINCT c.customer_address FROM conversations c "
                        "JOIN messages m ON m.conversation_id=c.id "
                        "WHERE c.provider='ycloud' AND m.direction='inbound' "
                        "AND m.recipient_address=?",
                        (sender,),
                    ).fetchall()
                    if pilot.includes(store.settings, p)
                ]
        assisted = getattr(journal, "manual_only", False)
        active = (
            (store.active(manual=True) if assisted else store.active())
            and (monthly is None or bool(monthly.get("available")))
            and (supervised or all(journal.permits_generation(p) for p in participants))
        )
        revoked = [
            p
            for p in participants
            if supervised and sha256(p.encode()).hexdigest() in journal.revoked
        ]
        snapshot = store.pg.get()
        profile = snapshot["id"]
        personal = owner_session.personal(store.settings)
        personal_replies = live and personal and owner_session.operator_replies(store)
        # A paid draft temporarily occupies the one model slot. The operator
        # can still type or queue the reviewed return. No second model or
        # manual submission can start while this reservation is outstanding.
        preparing = False
        if personal_replies and journal.unresolved:
            from .recovery import installation_matches

            item = journal.model_reservations.get(journal._last_model_identity, {})
            preparing = (
                getattr(store, "drafting", {}).get(item.get("identity"))
                == store.settings.ledger_owner
                and installation_matches(store)
                and journal.policy_current()
                and store.runtime_available()
            )
        if live and personal and (active or preparing):
            active = (
                not personal_replies or owner_session.time_to_send(store)
            ) and owner_session.permits_call(
                store,
                "generation",
                dict(
                    input_tokens=store.settings.llm_input_token_budget,
                    output_tokens=store.settings.openai_max_output_tokens,
                ),
            )
        manual = bool(
            live
            and (not personal or personal_replies)
            and (supervised or len(participants) == 1)
            and getattr(store.pg.gate, "restricted", False)
            and getattr(store.settings, "installation_id", None)
            and store.settings.free_service_verified
        )
        send_active = (
            bool(monthly and monthly.get("available"))
            and owner_session.can_submit(store)
            and store.active(manual=True)
            if personal_replies
            else active
        )
        accepted = list(getattr(journal, "manual_accepted", {}).values())
        windows = {
            p: bool(
                manual
                and (
                    (preparing and active)
                    or (send_active and store.eligible(OutboundMessage(sender, p, ""), manual=True))
                )
            )
            for p in participants
            if manual
        }
        # Recheck the seal even for an unchanged page. No cache bypasses the witness.
        with store._connect() as db:
            uncertain = pilot.blocked(db, journal) if supervised else manual_blocked(db, journal)
            if supervised and uncertain:
                active = False
            revision = digest(
                member["company"],
                journal.db_digest,
                len(accepted),
                uncertain,
                windows,
                revoked,
                journal.control_revision,
                # Completing a draft does not change the reviewed conversation.
                # A suggestion sent verbatim has its own required text/revision check.
                0 if personal_replies else getattr(store, "suggestion_version", 0),
                profile,
                active,
                participants,
                sender,
            )
            cursor = digest(revision, member, info, query.conversation, query.search, query.view)
            if query.after and cursor != query.cursor:
                raise HTTPException(409)
            if (
                not query.after
                and cursor == query.cursor
                and not reviewer
                and not (personal_replies and query.conversation)
            ):
                return dict(unchanged=True, cursor=cursor)
            params = (
                revoked,
                sender,
                participants,
                sender,
                query.conversation,
                query.conversation,
                sender,
                sender,
                accepted,
                sender,
            )
            data = (
                history(db, query, params, active and not assisted, revision, operator, reviewer)
                if query.conversation
                else listing(db, query, params, active and not assisted)
            )
            if assisted and active:
                for chat in [data["chat"]] if "chat" in data else data["items"]:
                    chat["manual"] = True
            if (
                live
                and operator
                and query.conversation
                and not query.search
                and not query.after
                and (supervised or len(participants) == 1)
                and getattr(store.pg.gate, "restricted", False)
                and data["latest"]
            ):
                address = pilot.recipient(db, store.settings, query.conversation)
                if not address:
                    raise HTTPException(409)
                live_review(
                    db,
                    data,
                    query.conversation,
                    member,
                    manual,
                    uncertain or address in revoked,
                    windows.get(address, False),
                    supervised,
                    personal_active=active if personal else None,
                )
                if active and data["action"] == "return" and data["can_reply"]:
                    from .resumption import candidate

                    data["resume_pending"] = candidate(store, db, data) is not None
                if preparing:
                    data.update(preparing_suggestion=True, can_reply=False)
                if getattr(store.pg, "desk", None) and data["reply_mode"] == "other":
                    from .agenda import manager_access

                    if manager_access(store.pg.desk, member):
                        data.update(action="take", recover=True)
                from . import suggestions

                if (
                    suggestions.enabled(store)
                    and (
                        "catalog" in snapshot
                        or (not supervised and interpret.mode() != "contextual")
                    )
                    and windows.get(address)
                    and data["reply_mode"] in ("take", "ready")
                    and (assisted or data["chat"]["paused"] or data["chat"]["pending"])
                    and data["latest"].startswith("m")
                ):
                    suggestions.offer(store, db, data, profile)
            return dict(
                info,
                **data,
                active=active,
                connected=True,
                cursor=cursor,
                snapshot=revision,
                navigation_scope=digest(member["company"], sender),
            )
    finally:
        journal.lock.release()
