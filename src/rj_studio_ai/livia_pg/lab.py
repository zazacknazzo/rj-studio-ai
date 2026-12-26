"""Read-only inspection for the isolated V2 operator. No permissions on a channel."""

from fastapi import HTTPException, Request

from . import agenda, crm, crm_leads, memory
from .interactive import RESERVE_MICROBRL
from .interpret import mode
from .luna import Record


class Scope(Record):
    conversation: str | None


def inspect(store, ref):
    with store._connect() as db:
        person = crm.person(db, ref)
        if not person:
            raise HTTPException(404)
        observations = []
        for key, text, reply, delivery, details, status, external in db.execute(
            """SELECT m.id,m.body,o.body,d.state,t.details::jsonb,p.state,e.conversation
            FROM conversation_operation_ids i JOIN messages m USING(conversation_id)
            LEFT JOIN private_turns t ON t.inbound=m.id
            LEFT JOIN message_processing p ON p.inbound_message_id=m.id
            LEFT JOIN messages o ON o.in_reply_to_message_id=m.id
            LEFT JOIN outbound_deliveries d ON d.outbound_message_id=o.id
            LEFT JOIN private_external e ON e.conversation=i.conversation_id
            WHERE i.opaque_id=? AND m.direction='inbound' ORDER BY m.id""",
            (ref,),
        ):
            row = details or {}
            proof = row.get("evidence", {}).get("agenda_proof") or {}
            observations.append(
                dict(
                    id=key,
                    text=text,
                    reply=reply if delivery == "accepted" else None,
                    delivery=delivery,
                    status=row.get("status", status),
                    authority="external" if external else "internal",
                    stages=row.get("stages", []),
                    cost=row.get("cost_microbrl"),
                    latency=row.get("latency_ms"),
                    events=row.get("events", []),
                    reading=row.get("reading"),
                    original=row.get("original"),
                    audit=row.get("audit"),
                    reaudit=row.get("reaudit"),
                    correction=row.get("correction"),
                    crm=row.get("crm"),
                    calculation=row.get("evidence", {}).get("prices"),
                    agenda={k: v for k, v in proof.items() if k != "saved"},
                    appointment=row.get("appointment"),
                    failure=row.get("failure"),
                )
            )
        # Manual replies belong to the conversation, not the Luna's proposal.
        # Match the last preceding inbound without leaking another chat or
        # presenting human activity as an automatic delivery receipt.
        by_id = {t["id"]: t for t in observations}
        for inbound, body in db.execute(
            """SELECT (SELECT max(m.id) FROM messages m
                   WHERE m.conversation_id=h.conversation_id AND m.direction='inbound'
                     AND m.created_at::timestamptz<=h.received_at::timestamptz),h.body
               FROM human_message_context h JOIN conversation_operation_ids i USING(conversation_id)
               WHERE i.opaque_id=? AND h.channel_id=? AND h.provider=?
                 AND NOT EXISTS (SELECT 1 FROM outbound_deliveries d
                      WHERE d.provider=h.provider AND d.provider_channel_id=h.channel_id
                        AND d.provider_message_id=h.provider_message_id)
               ORDER BY h.received_at::timestamptz,h.id""",
            (ref, store.channel, store.batching_provider),
        ):
            if inbound in by_id:
                by_id[inbound].setdefault("team", []).append(body)
        taken = db.execute(
            """SELECT 1 FROM conversation_automation_controls a
               JOIN conversation_operation_ids i USING(conversation_id)
               WHERE i.opaque_id=? AND a.paused=1""",
            (ref,),
        ).fetchone()
        pending = db.execute(
            """SELECT desired_service, preferred_day, preferred_time,professional_preference
               FROM appointment_intakes JOIN conversation_operation_ids USING(conversation_id)
               WHERE opaque_id=? AND state='handoff'""",
            (ref,),
        ).fetchone()
        visits = [
            v
            for (v,) in db.execute(
                """SELECT body FROM agenda_records WHERE kind='visits'
             AND body->>'customer'=? ORDER BY body->>'day'""",
                (person,),
            )
        ]
        return dict(
            turns=observations,
            taken=bool(taken),
            memory_names={f["id"]: f["name"] for f in crm.fields(db) if f["visibility"] == "care"},
            tasks=[
                dict(
                    kind=t["kind"],
                    reason=t["reason"],
                    action=t["action"],
                    status=t["status"],
                    owner=t["owner"],
                )
                for (t,) in db.execute(
                    "SELECT body FROM care_tasks WHERE body->>'customer'=? "
                    "AND body->>'status'='open'",
                    (person,),
                )
            ],
            leads=list(crm_leads.active(db, person).values()),
            memory=memory.values(db, person)
            | dict(
                db.execute(
                    """SELECT topic,value FROM care_memory
                WHERE customer=? AND kind IN ('preference','temporary') AND allowed
                AND state IN ('active','corrected') AND expires_at>clock_timestamp()""",
                    (person,),
                ).fetchall()
            ),
            visits=visits,
            pending=pending,
        )


def install(app, access):
    @app.post("/api/inspection")
    def inspection(request: Request, form: Scope):
        with access(request, True) as (store, member):
            if (
                mode() != "contextual"
                or not store.local_capture
                or member.get("reception")
                or member["role"] != "operator"
                or agenda.restricted(store, member)
                or store.channel != "simulation-" + member["company"]
            ):
                raise HTTPException(403)
            with store._connect() as db:
                chats = db.execute("""SELECT i.opaque_id, min(m.id), max(m.id),e.conversation
                    FROM messages m JOIN conversation_operation_ids i USING(conversation_id)
                    LEFT JOIN private_external e ON e.conversation=m.conversation_id
                    LEFT JOIN private_drafts r ON r.conversation=m.conversation_id
                    WHERE m.direction='inbound' AND r.conversation IS NULL
                    GROUP BY i.opaque_id,e.conversation ORDER BY max(m.id) DESC""").fetchall()
                simulated, inputs, outputs = db.execute(
                    "SELECT simulated,inputs,outputs FROM private_usage"
                ).fetchone()
                cap = store.interactive
                detail = {}
                if form.conversation:
                    if form.conversation not in {c[0] for c in chats}:
                        raise HTTPException(404)
                    detail = inspect(store, form.conversation)
                return dict(
                    revision=getattr(store, "lab_revision", None),
                    model="gpt-6-luna" if cap and cap.valid else None,
                    remaining=cap.remaining(store) if cap else 0,
                    limit=cap.limit_brl if cap else 0,
                    reserved=(store.used - simulated) * RESERVE_MICROBRL,
                    calls=store.used - simulated,
                    tokens=inputs + outputs,
                    admitted=bool(cap and cap.session == member.get("session")),
                    conversations=[
                        dict(id=c[0], number=n, external=bool(c[3]))
                        for n, c in enumerate(sorted(chats, key=lambda c: c[1]), 1)
                    ][::-1],
                    admission=store.admission(),
                    paused=store.paused,
                    **detail,
                )
