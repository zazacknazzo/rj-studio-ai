"""Controls installed only on the isolated fixture app. Never register on a gateway."""

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from inbox_lab import FixtureChannel
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.automation_operations import apply_operation, automation_state
from rj_studio_ai.livia_pg import inbox
from rj_studio_ai.persistence import SqliteConversationStore


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conversation: str = Field(pattern="^[a-f0-9]{32}$")
    operation: str = Field(pattern="^[a-f0-9]{32}$")
    action: Literal["take", "resolve", "return"]
    revision: int = Field(ge=0)
    episode: str | None
    last: str
    snapshot: str
    confirmed: bool = False


def actor(member):
    return inbox.digest(member["company"], member["email"])


def channel_for(company):
    channel = getattr(company, "external_channel", None)
    if (
        type(channel) is not FixtureChannel
        or channel.pg.gate.store is not company
        or channel.pg.profile is not company.profile
    ):
        raise HTTPException(503)
    return channel


def decorate(db, rows, member, company):
    names = {
        inbox.digest(member["company"], key + "@" + company.lower() + ".test"): name
        for key, name in (("operator", "Ana"), ("bia", "Bia"))
    }
    owners = dict(
        db.execute(
            "SELECT ids.opaque_id,r.operator_id FROM conversation_operation_ids ids "
            "JOIN conversation_automation_controls a USING(conversation_id) "
            "JOIN automation_operation_receipts r USING(conversation_id) "
            "WHERE a.paused=1 AND a.revision=r.expected_revision+1 AND r.action='pause' "
            "AND ids.opaque_id=ANY(?::text[])",
            ([item["id"] for item in rows],),
        ).fetchall()
    )
    for item in rows:
        owner = owners.get(item["id"])
        item["owner"] = names.get(owner, "Equipe" if owner else None)
        item["mine"] = owner == actor(member)


VERIFY = "Confira se há horário disponível no sábado de manhã."
REPLY = (
    "Vou conferir a disponibilidade de sábado de manhã pra você. "
    "Tem algum horário que seria melhor?"
)


def offline_review(record, expected, reason, blocked):
    # The fixture has one reviewed pair. Free-form model output, promises and
    # instructions never inherit this approval even with a matching revision.
    if not isinstance(record, inbox.ReviewedSuggestion) or (
        record.verify,
        record.customer_text,
    ) != (VERIFY, REPLY):
        return None
    return inbox.suggestion(record, expected, reason, blocked)


class Rehearsal:
    def prepare(self, channel):
        # One initial assignment, with the same operation receipt as a manual takeover.
        with channel._connect() as db:
            ref, cid = db.execute(
                "SELECT opaque_id,id FROM conversations c JOIN "
                "conversation_operation_ids ON conversation_id=c.id "
                "WHERE customer_address='test-0101'"
            ).fetchone()
            member = dict(
                email="operator@aurora.test",
                role="operator",
                company=channel.pg.gate.store.channel.removeprefix("simulation-"),
            )
            if not automation_state(db, ref)["revision"]:
                db.execute(
                    "UPDATE message_processing SET state='completed' WHERE state='retryable' "
                    "AND inbound_message_id IN (SELECT in_reply_to_message_id FROM messages "
                    "WHERE conversation_id=? AND direction='outbound')",
                    (cid,),
                )
                apply_operation(
                    db, ref, "pause", uuid4().hex, 0, actor(member), datetime.now(UTC).isoformat()
                )
                result = self.project(
                    channel.pg.gate.store, member, inbox.Query(conversation=ref), db
                )
                if result["chat"]["preview"] == "E se fosse sábado de manhã, daria certo?":
                    db.execute(
                        "INSERT INTO lab_review VALUES (?,?) ON CONFLICT DO NOTHING",
                        (ref, result["review_key"]),
                    )

    def read(self, company, member, query):
        channel = channel_for(company)
        with channel.journal.lock, channel._connect() as db:
            return self.project(company, member, query, db)

    def project(self, company, member, query, db):
        result = inbox.read(company, member, query)
        result["lab"] = True
        result["scope"] = actor(member)
        if not result.get("connected"):
            return result
        chat = result.get("chat")
        decorate(db, [chat] if chat else result["items"], member, company.profile.name)
        if not chat or not result["operator"] or query.search or query.after:
            return result
        ref = chat["id"]
        state = automation_state(db, ref)
        row = db.execute(
            "SELECT h.owner_token,h.reason_code FROM conversation_handoffs h "
            "JOIN conversation_operation_ids USING(conversation_id) WHERE active=1 AND opaque_id=?",
            (ref,),
        ).fetchone()
        blocked = chat["technical"] or state["unresolved_delivery"] or state["in_flight_possible"]
        action = None
        if not chat["owner"]:
            action = "take"
        elif chat["mine"] and not blocked:
            action = "resolve" if row else "return"
        last = result["latest"]
        review = dict(
            revision=state["revision"],
            episode=inbox.digest(row[0]) if row else None,
            last=last,
            snapshot=inbox.digest(result["snapshot"], actor(member), ref),
        )
        result.update(
            control=review,
            action=action,
            blocked=blocked,
            example_assigned=chat["mine"] and not blocked,
        )
        # Only the suggestion is local to this turn. Cursors and mutations retain
        # the global seal and therefore still reject cross-contact stale writes.
        channel = company.external_channel
        key = inbox.digest(
            ref,
            actor(member),
            review["revision"],
            review["episode"],
            last,
            result["fingerprint"],
            channel.pg.get()["id"],
            channel.journal.control_revision,
            result["active"],
            channel.settings.ycloud_phone,
            row[1] if row else None,
        )
        result["review_key"] = key
        if (
            row
            and chat["mine"]
            and db.execute(
                "SELECT 1 FROM lab_review WHERE conversation=? AND review_key=?", (ref, key)
            ).fetchone()
        ):
            result["suggestion"] = offline_review(
                inbox.ReviewedSuggestion(key, "approved", VERIFY, REPLY), key, row[1], blocked
            )
        return result

    def install(self, app, access):
        @app.post("/api/inbox/control")
        def control(request: Request, form: Command):
            return self.dispatch(access, request, form, False)

        @app.post("/api/inbox/receipt")
        def receipt(request: Request, form: Command):
            return self.dispatch(access, request, form, True)

    def dispatch(self, access, request, form, reconcile):
        with access(request, True) as (company, member):
            channel = channel_for(company)
            with channel._connect() as db:
                # Pin membership through commit and check expiry again after waiting.
                if request.state.inbox_expired():
                    raise HTTPException(401)
                who = actor(member)
                signature = inbox.digest(who, form.model_dump())
                data = self.project(
                    company, member, inbox.Query(conversation=form.conversation), db
                )
                # The full seal and history projection can outlast a short session.
                if request.state.inbox_expired():
                    raise HTTPException(401)
                if "control" not in data:
                    raise HTTPException(503)
                old = db.execute(
                    "SELECT actor,request_digest,applied FROM lab_receipts WHERE operation=?",
                    (form.operation,),
                ).fetchone()
                if old:
                    if old[:2] != (who, signature):
                        raise HTTPException(409)
                    applied = old[2]
                else:
                    # A missing receipt is fenced before a delayed request can arrive.
                    # Never repeat a mutation to discover its outcome.
                    applied = (
                        not reconcile
                        and form.action == data["action"]
                        and form.model_dump(include=set(data["control"])) == data["control"]
                        and form.confirmed == (form.action == "return")
                    )
                    if applied:
                        self.apply(db, form, who)
                    db.execute(
                        "INSERT INTO lab_receipts(operation,actor,request_digest,applied) "
                        "VALUES (?,?,?,?::int::boolean)",
                        (form.operation, who, signature, applied),
                    )
                if not applied and not reconcile:
                    return JSONResponse({"detail": "review_required"}, 409)
                return dict(operation=form.operation, applied=applied)

    @staticmethod
    def apply(db, form, who):
        now = datetime.now(UTC).isoformat()
        if form.action != "resolve":
            apply_operation(
                db,
                form.conversation,
                "pause" if form.action == "take" else "resume",
                form.operation,
                form.revision,
                who,
                now,
            )
            return
        row = db.execute(
            "SELECT conversation_id,owner_token FROM conversation_handoffs "
            "JOIN conversation_operation_ids USING(conversation_id) "
            "WHERE active=1 AND opaque_id=? FOR UPDATE",
            (form.conversation,),
        ).fetchone()
        if not row or inbox.digest(row[1]) != form.episode:
            raise HTTPException(409)
        cid, token = row
        db.execute(
            "UPDATE conversation_handoffs SET active=0,released_at=? "
            "WHERE active=1 AND conversation_id=? AND owner_token=?",
            (now, cid, token),
        )
        db.execute(
            "UPDATE appointment_intakes SET state='released', updated_at=? "
            "WHERE conversation_id=? AND state='handoff' AND handoff_token=?",
            (now, cid, token),
        )
        SqliteConversationStore._cancel_unsent_deliveries(db, cid, now)
        db.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, cid))
