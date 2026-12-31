"""Bind C to the existing processing lease, private diagnostics and capture queue."""

import json
from copy import copy
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from pydantic import Field

from rj_studio_ai.application import MessageResponder
from rj_studio_ai.appointment_intake import AppointmentIntakeUpdate, appointment_change_requested
from rj_studio_ai.conversation_context import ConversationContextTooLarge
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.handoff import HandoffReason
from rj_studio_ai.livia_local.pipeline import Command
from rj_studio_ai.livia_persona import LiviaPersona
from rj_studio_ai.providers.waha import is_waha_opt_out

from . import interpret
from .luna import Record, encode, run_turn
from .metrics import report
from .studio import migrate_studio


def migrate_private(db):
    migrate_studio(db)
    db.execute("""CREATE TABLE IF NOT EXISTS private_external (
        conversation bigint PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS private_drafts (
        conversation bigint PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
        revision bigint NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS private_usage (
        singleton int PRIMARY KEY CHECK(singleton=1), simulated bigint NOT NULL,
        inputs bigint NOT NULL, outputs bigint NOT NULL
    )""")
    db.execute("INSERT INTO private_usage VALUES(1,0,0,0) ON CONFLICT DO NOTHING")
    db.execute("""CREATE TABLE IF NOT EXISTS private_turns (
        inbound bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
        ticket text UNIQUE NOT NULL, version bigint NOT NULL, control bigint NOT NULL,
        details text NOT NULL, review text
    )""")


class StudioCommand(Command):
    external_request: bool = False
    draft_revision: int | None = Field(default=None, ge=1)


def choose_draft(store, command, db):
    revision = command.draft_revision
    if (
        command.action != "customer"
        or command.id
        or revision != store.profile.revision
        or store.profile.draft.services is None
    ):
        raise ValueError("draft_changed")
    db.execute(
        "INSERT INTO private_drafts SELECT conversation_id,? FROM messages "
        "WHERE provider_message_id=? AND direction='inbound'",
        (revision, command.operation),
    )


def inputs(snapshot, context, message, company, *, desk=None):
    zone = "America/Sao_Paulo"
    if desk is not None:
        with desk._connect() as db:
            zone = db.execute("SELECT zone FROM agenda_control").fetchone()[0]
    doc = snapshot["document"]
    voice = dict(
        doc["personality"],
        examples=snapshot["dialogues"],
        guidance=snapshot["guidance"],
        business=snapshot["business"],
    )
    facts = {
        f["id"]: f
        for f in doc["facts"]
        if f["category"] not in {"price", "service"} and f["status"] == "approved"
    }

    # Omit only empty optional fields. Keep every service, condition and price.
    def compact(x):
        if isinstance(x, dict):
            return {k: compact(v) for k, v in x.items() if v not in (None, "", [])}
        if isinstance(x, list):
            return [compact(v) for v in x]
        return x

    facts.update({"service:" + s["id"]: compact(s) for s in snapshot["catalog"]})
    facts["business"] = snapshot["business"]
    history = [
        dict(role="user" if t.role == "customer" else "assistant", content=t.body)
        for t in context.history
    ]
    if interpret.mode() == "contextual":
        facts["history_incomplete"] = context.history_may_be_incomplete
        facts["service_guidance"] = snapshot["guidance"]
    prior = context.appointment_intake
    pending = None
    if prior and prior.state == "handoff" and prior.request_kind == "interest":
        pending = dict(
            desired_service=prior.desired_service,
            preferred_day=prior.preferred_day,
            preferred_time=prior.preferred_time,
            professional_preference=prior.professional_preference,
            recorded_at=prior.updated_at.astimezone(ZoneInfo(zone)).isoformat(),
        )
    return dict(
        pending_request=pending,
        zone=zone,
        company=company,
        version=str(snapshot["id"]),
        voice=voice,
        facts=facts,
        history=history,
        timestamps=[
            t.at.astimezone(ZoneInfo(zone)).strftime("%Y-%m-%d %H:%M:%S.%f") if t.at else None
            for t in context.history
        ],
        message=message.body,
    )


def booking(result, context):
    """Use the existing transaction for message, token, pending intake and control."""
    if result["status"] != "approved" or not result["final"] or not result.get("appointment"):
        return {}
    prior = context.appointment_intake
    update = AppointmentIntakeUpdate(
        expected_episode_token=prior.episode_token if prior else None,
        expected_last_inbound_message_id=prior.last_inbound_message_id if prior else None,
        episode_token=uuid4().hex,
        clarification_count=0,
        pending_confirmation=True,
        awaiting_field=None,
        **result["appointment"],
    )
    return dict(appointment_intake=update)


def required(body):
    """Channel opt-outs precede inference. Contextual risk uses handoff or suspend."""
    if any(is_waha_opt_out(line) for line in body.splitlines()):
        return HandoffReason.EXPLICIT_HUMAN_REQUEST
    if interpret.mode() == "contextual":
        return None
    if appointment_change_requested(body):
        return HandoffReason.APPOINTMENT_CHANGE
    return LiviaPersona().required_handoff_reason(body)


def review_reason(row):
    """Label an already blocked turn without inferring why intervention was requested."""
    if row["status"] == "review" and (
        (row.get("handoff") and any(e["kind"] == "handoff" for e in row.get("events", ())))
        or any((row.get(stage) or {}).get("suspend") is True for stage in ("audit", "reaudit"))
    ):
        return HandoffReason.IMMEDIATE_INTERVENTION
    return HandoffReason.HUMAN_REVIEW_REQUIRED


def hold(db, claim, reason):
    now = datetime.now(UTC).isoformat()
    changed = db.execute(
        "UPDATE message_processing SET state='suppressed',owner_token=NULL,"
        "lease_expires_at=NULL,updated_at=? WHERE state='processing' "
        "AND inbound_message_id=? AND owner_token=?",
        (now, claim.inbound_message_id, claim.owner_token),
    ).rowcount
    if changed and reason:
        db.execute(
            """INSERT INTO conversation_handoffs
            (conversation_id,active,owner_token,reason_code,activated_at,released_at)
            SELECT conversation_id,1,?,?,?,NULL FROM messages WHERE id=?
            ON CONFLICT(conversation_id) DO UPDATE SET active=1,
            owner_token=excluded.owner_token,reason_code=excluded.reason_code,
            activated_at=excluded.activated_at,released_at=NULL
            WHERE conversation_handoffs.active=0""",
            (uuid4().hex, str(reason), now, claim.inbound_message_id),
        )
        # A signed fragment may already be queued when the handoff is committed.
        # Suppress only untouched work in this conversation. The database forbids
        # acquiring such a claim under a handoff and release must not replay it.
        db.execute(
            """UPDATE message_processing SET state='suppressed',updated_at=?
            WHERE state='retryable' AND attempt_count=0 AND inbound_message_id IN (
                SELECT n.id FROM messages m JOIN messages n ON n.conversation_id=m.conversation_id
                WHERE m.id=? AND n.direction='inbound' AND n.provider='ycloud' AND n.id>m.id
            )""",
            (now, claim.inbound_message_id),
        )
    return bool(changed)


def owned(store, claim, version, control):
    with store.journal.lock, store._connect() as db:
        return (
            store.delivery_enabled()
            and store.revision == control
            and (store.profile.version if version > 0 else -store.profile.revision) == version
            and bool(
                db.execute(
                    """
            SELECT 1 FROM message_processing p JOIN messages m ON m.id=p.inbound_message_id
            LEFT JOIN conversation_automation_controls a ON a.conversation_id=m.conversation_id
            LEFT JOIN conversation_handoffs h ON h.conversation_id=m.conversation_id
            WHERE m.id=? AND p.state='processing' AND p.owner_token=? AND p.lease_expires_at>?
            AND coalesce(h.active,0)=0 AND coalesce(a.paused,0)=0
            AND p.automation_revision=coalesce(a.revision,0)
            AND NOT EXISTS (SELECT 1 FROM messages n WHERE n.conversation_id=m.conversation_id
            AND n.direction='inbound' AND n.id>coalesce((SELECT max(member_id)
            FROM waha_message_batches WHERE leader_id=m.id),m.id))""",
                    (claim.inbound_message_id, claim.owner_token, datetime.now(UTC).isoformat()),
                ).fetchone()
            )
        )


def simulation_responder(store):
    """Configure the local pump before it can claim its first message."""
    if interpret.mode() == "contextual":
        # One shared deadline for both Lunas and the Agenda. Keep the five-second
        # ownership margin without changing delivery leases or other channels.
        total_seconds = 50
        store._generation_lease = timedelta(seconds=total_seconds + 5)
        return partial(StudioResponder, processing_total_seconds=total_seconds)
    if store.interactive:
        return partial(StudioResponder, processing_total_seconds=25)
    return StudioResponder


class StudioResponder(MessageResponder):
    def _complete_failure(self, claim, message, deadline, *, transient=False):
        if interpret.mode() != "contextual":
            return super()._complete_failure(claim, message, deadline, transient=transient)
        # A lost attempt cannot authorize a V1 confirmation or retry an effect.
        with self._store.journal.lock, self._store._connect() as db:
            hold(db, claim, HandoffReason.GENERATION_UNAVAILABLE)

    def _generate_and_complete(self, message, claim, deadline, safe_permanent_failure=False):
        store = self._store
        with store.journal.lock, store._connect() as db:
            draft = db.execute(
                "SELECT revision FROM private_drafts d JOIN messages m "
                "ON d.conversation=m.conversation_id WHERE m.id=?",
                (claim.inbound_message_id,),
            ).fetchone()
            external_demo = interpret.mode() == "contextual" and bool(
                db.execute(
                    "SELECT 1 FROM private_external e JOIN messages m "
                    "ON m.conversation_id=e.conversation "
                    "WHERE m.id=?",
                    (claim.inbound_message_id,),
                ).fetchone()
            )
            profile = store.profile
            if draft:
                if draft[0] != profile.revision or profile.draft.services is None:
                    hold(db, claim, None)
                    return None
                profile = copy(profile)
                profile.edition = profile.draft
                profile.version = -profile.revision
                profile.document = profile.edition.compile(datetime.now(UTC).isoformat())
            snapshot = profile.snapshot()
            control = store.revision
            if "catalog" not in snapshot and interpret.mode() == "contextual":
                hold(db, claim, HandoffReason.HUMAN_REVIEW_REQUIRED)
                return None
        if "catalog" not in snapshot:
            return super()._generate_and_complete(message, claim, deadline, safe_permanent_failure)

        version = snapshot["id"]
        care_snapshot = None
        calendar = None

        def current():
            if not owned(store, claim, version, control):
                return False
            if care_snapshot:
                from . import memory

                with store._connect() as current_db:
                    return memory.unchanged(current_db, care_snapshot)
            return True

        def call(purpose, wire):
            if not store.available():
                raise GenerationFailure("budget")
            if store.interactive:
                return self._generator.infer_turn(message, purpose, wire, deadline.work_budget())
            return self._generator.infer(wire, deadline.work_budget())

        reason = required(message.body)
        scheduled = getattr(store, "local_capture", False) and not draft
        if scheduled and reason == HandoffReason.APPOINTMENT_CHANGE:
            # Keep stop, risk and intervention policies ahead of any scheduling tool.
            reason = LiviaPersona().required_handoff_reason(message.body)
        source = "real" if store.interactive else "simulation"
        row = dict(
            source=source,
            status="review" if reason else "technical",
            version=str(version),
            original=None,
            correction=None,
            final=None,
            audit=None,
            reaudit=None,
            evidence={},
            stages=[],
            cost_microbrl=0,
            latency_ms=0,
        )
        if not reason and claim.attempt_count == 1:
            try:
                if draft:
                    builder = copy(self._context_builder)
                    builder._salon_knowledge = profile
                    context = builder.build(
                        inbound_message_id=claim.inbound_message_id,
                        current_body=message.body,
                        lock_timeout=deadline.work_budget(),
                    )
                else:
                    context = self._build_context(claim, message, deadline)
                if context.knowledge_version == version:
                    kwargs = inputs(
                        snapshot, context, message, store.channel, desk=store if scheduled else None
                    )
                    contextual = interpret.mode() == "contextual"
                    external = False
                    if contextual and scheduled:
                        from . import crm52
                        from .dialogue import Calendar

                        care_snapshot = crm52.enrich(store, claim.inbound_message_id, kwargs)
                        external = external_demo or getattr(store, "own_agenda", True) is False
                        if not external and care_snapshot:
                            kwargs["tools"] = calendar = Calendar(
                                store,
                                claim,
                                message,
                                current,
                                deadline,
                                care_snapshot,
                                atomic_delivery=True,
                            )
                    elif scheduled:
                        from .agenda_chat import Candidate, prepare, resolve

                        proof = prepare(store, claim, message, current)
                        if isinstance(proof, Candidate):
                            candidate = proof

                            def decide(events):
                                if deadline.work_budget() < 1:
                                    return None
                                return resolve(store, claim, message, current, candidate, events)

                            kwargs["resolve_agenda"] = decide
                            proof = candidate.proof
                        if proof:
                            kwargs["facts"]["agenda_proof"] = proof
                            from . import memory

                            care_snapshot = memory.enrich(store, claim.inbound_message_id, kwargs)
                    if contextual or not scheduled or proof:
                        row = run_turn(
                            **kwargs,
                            source=source,
                            intake=external or (not contextual and not scheduled),
                            call=call,
                            current=current,
                        )
            except ConversationContextTooLarge:
                row["status"] = "context"
        with store.journal.lock, store._connect() as db:
            if store.interactive:
                store.interactive.pending.discard(message.provider_message_id)
            if not current():
                row.update(status="superseded", final=None)
            elif deadline.work_budget() <= 0:
                row.update(status="timeout", final=None)
            if care_snapshot:
                row["care_snapshot"] = care_snapshot
            if scheduled:
                from .interpret import reconcile

                if calendar and calendar.pending is not None:
                    from . import agenda_delivery

                    agenda_delivery.reconcile(calendar, db, row, reconcile)
                else:
                    reconcile(store, db, claim.inbound_message_id, row)
            result = None
            if row["final"] is not None:
                result = self._complete_owned_reply(
                    claim, row["final"], deadline, **booking(row, context)
                )
            else:
                reason = reason or review_reason(row) if row["status"] != "superseded" else None
                if not hold(db, claim, reason):
                    return None
            if source == "real":
                db.execute(
                    "UPDATE private_usage SET inputs=inputs+?, outputs=outputs+?",
                    (
                        sum(stage["input_tokens"] or 0 for stage in row["stages"]),
                        sum(stage["output_tokens"] or 0 for stage in row["stages"]),
                    ),
                )
            if scheduled and interpret.mode() == "contextual":
                row["authority"] = "external" if external_demo else "internal"
            if scheduled and row.get("quote"):
                from .crm_leads import bind_quote

                row["quote_binding"] = bind_quote(db, claim.inbound_message_id, row)
            db.execute(
                "INSERT INTO private_turns VALUES(?,?,?,?,?,NULL)",
                (claim.inbound_message_id, uuid4().hex, version, control, encode(row)),
            )
            db.execute("""DELETE FROM private_turns WHERE inbound IN
                (SELECT inbound FROM private_turns ORDER BY inbound DESC OFFSET 250)
                AND NOT EXISTS (SELECT 1 FROM messages m JOIN outbound_deliveries d
                ON d.outbound_message_id=m.id WHERE m.in_reply_to_message_id=inbound
                AND d.state IN ('sending','pending','retryable','unknown'))""")
            return result


Label = Literal["correct", "incorrect", "unsupported", "unknown"]


class Review(Record):
    original: Label
    correction: Label
    claims: bool | None
    severe: bool


class Diagnosis(Record):
    ticket: str = Field(pattern="^[0-9a-f]{32}$")
    review: Review | None = None


def install_diagnostics(app, access):
    @app.post("/api/diagnosis")
    def diagnosis(request: Request, form: Diagnosis):
        with access(request, True) as (store, _), store._connect() as db:
            if form.review:
                db.execute(
                    "UPDATE private_turns SET review=? WHERE ticket=?",
                    (form.review.model_dump_json(), form.ticket),
                )
            rows = []
            selected = None
            for ticket, details, review, delivery in db.execute("""
                SELECT t.ticket,t.details,t.review,d.state FROM private_turns t
                LEFT JOIN messages m ON m.in_reply_to_message_id=t.inbound
                LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id"""):
                row = json.loads(details)
                if review:
                    row["review"] = json.loads(review)
                if row["final"] is not None and delivery != "accepted":
                    row.update(
                        final=None, status="superseded" if delivery == "cancelled" else "technical"
                    )
                rows.append(row)
                if ticket == form.ticket:
                    selected = row
            if not selected:
                raise HTTPException(404)
            return dict(turn=selected, summary=report(rows)[selected["source"]])
