"""Operator-only service replies. The authenticated journal is the one-shot outbox.

Only hashes go into the journal. Keep the accepted text in the same sealed human
context as a mobile reply. A process death cannot recreate a transport permit.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.providers.base import OutboundOutcomeUnknown, OutboundPermanentError
from rj_studio_ai.providers.ycloud import encode_message

from . import inbox, owner_session, pilot, recovery


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conversation: str = Field(pattern="^[a-f0-9]{32}$")
    cursor: str = Field(pattern="^[a-f0-9]{64}$")
    operation: str = Field(pattern="^[a-f0-9]{32}$")
    confirmed: bool
    suggestion_revision: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    text: str = Field(min_length=1, max_length=4000, pattern=r"^[^\x00-\x08\x0b-\x1f\x7f]*$")

    @field_validator("text")
    @classmethod
    def visible(cls, value):
        if not value.strip() or len(value.encode()) > 6500:
            raise ValueError("invalid_text")
        return value


@dataclass(frozen=True)
class Permit:
    company: object
    member: dict
    form: Reply
    expired: Callable[[], bool]
    message: OutboundMessage
    actor: str
    digest: str


def review(permit):
    form = permit.form
    data = inbox.read(
        permit.company, permit.member, inbox.Query(conversation=form.conversation), live=True
    )
    if (
        not data.get("live_control")
        or not data.get("can_reply")
        or data["cursor"] != form.cursor
        or (
            not data["active"]
            and not (
                data.get("reply_mode") == "ready"
                and owner_session.operator_replies(permit.company.external_channel.state.store)
            )
        )
        or (
            form.suggestion_revision is not None
            and (
                not data["suggestion"]
                or data["suggestion"]["revision"] != form.suggestion_revision
                or data["suggestion"]["text"] != form.text
            )
        )
    ):
        raise HTTPException(409, "review_required")
    if permit.expired():
        raise HTTPException(401)


def authorize_wire(store, permit, message, wire):
    # Called inside the strict YCloud transport under both locks, once only.
    j = store.journal
    key = message.submission_key
    if (
        message != permit.message
        or wire != encode_message(message)
        or sha256(wire).hexdigest() != permit.digest
        or key in j.manual_attempts
        or store.pg.gate.store is not permit.company
        or not store.eligible(message, manual=True)
    ):
        raise HTTPException(409, "review_required")
    remote = store.witness.command("status")
    if (
        remote.get("manual_version") != 1
        or not recovery.reconciled(store, remote)
        or not owner_session.can_submit(store, remote=remote)
    ):
        raise HTTPException(409, "authority_unavailable")
    review(permit)
    window = store.owner_window if owner_session.personal(store.settings) else None
    if window is not None and not owner_session.time_to_send(store):
        raise HTTPException(409, "review_required")
    j.append(
        dict(
            kind="manual_start",
            key=key,
            actor=permit.actor,
            digest=permit.digest,
            cursor=permit.form.cursor,
            conversation=permit.form.conversation,
            at=datetime.now(UTC).isoformat(),
            **({"owner_session_id": window.limits.id} if window else {}),
        )
    )
    j.refresh()
    fields = dict(
        operator=True,
        identity=key,
        digest=permit.digest,
        actor=permit.actor,
        policy_id=j.persistent_policy["id"],
        expected_revision=remote["revision"],
        expected_submissions=remote["submissions"],
    )
    grant = (
        pilot.grant(store.witness, "manual", message.recipient_address, **fields)
        if pilot.supervised(store.settings)
        else store.witness.command("manual", scope=j.scope, **fields)
    )
    if (
        grant.get("manual_version") != 1
        or grant.get("active") is not True
        or grant.get("revoked") is not False
        or grant.get("policy") != j.persistent_policy
        or grant.get("revision") != remote["revision"]
        or grant.get("submissions") != remote["submissions"] + 1
        or (
            window is not None
            and (grant.get("owner_usage") or {}).get("submissions")
            != remote["owner_usage"]["submissions"] + 1
        )
        or not store.eligible(message, manual=True)
        or permit.expired()
    ):
        raise OutboundOutcomeUnknown("manual_grant_unverified")


def panel_echo(store, event):
    """Only a matching accepted reply in this window is exempt from phone takeover."""
    j = store.journal
    receipt = sha256(event.provider_message_id.encode()).hexdigest()
    key = next((k for k, v in j.manual_accepted.items() if v == receipt), None)
    if not key or not event.body or not owner_session.operator_replies(store):
        return False
    prior = j.manual_attempts[key]
    message = OutboundMessage(
        event.channel_id, event.customer_address, event.body, submission_key=key
    )
    return (
        prior.get("owner_session_id") == store.owner_window.limits.id
        and prior["digest"] == sha256(encode_message(message)).hexdigest()
    )


def record(store, message, conversation, identity):
    if not isinstance(identity, str) or not 1 <= len(identity) <= 200 or not identity.strip():
        raise OutboundOutcomeUnknown("invalid_manual_receipt")
    stamp = datetime.now(UTC).isoformat()
    receipt = sha256(identity.encode()).hexdigest()
    if receipt in store.journal.manual_accepted.values():
        raise OutboundOutcomeUnknown("manual_receipt_conflict")
    with store._connect() as db:
        if db.execute(
            "SELECT 1 FROM outbound_deliveries WHERE provider='ycloud' AND provider_message_id=?",
            (identity,),
        ).fetchone():
            raise OutboundOutcomeUnknown("manual_receipt_conflict")
        existing = db.execute(
            "SELECT i.opaque_id,h.body FROM human_message_context h "
            "JOIN conversation_operation_ids i USING(conversation_id) "
            "WHERE h.provider='ycloud' AND h.channel_id=? AND h.provider_message_id=?",
            (message.sender_address, identity),
        ).fetchone()
        if existing and tuple(existing) != (conversation, message.body):
            raise OutboundOutcomeUnknown("manual_receipt_conflict")
        saved = db.execute(
            "INSERT INTO human_message_context (conversation_id,provider,provider_message_id,"
            "channel_id,body,occurred_at,received_at) "
            "SELECT c.id,'ycloud',?,?,?,?,? FROM conversations c "
            "JOIN conversation_operation_ids i ON i.conversation_id=c.id "
            "WHERE c.provider='ycloud' AND c.customer_address=? AND i.opaque_id=? "
            "ON CONFLICT DO NOTHING",
            (
                identity,
                message.sender_address,
                message.body,
                stamp,
                stamp,
                message.recipient_address,
                conversation,
            ),
        )
        if saved.rowcount != int(not existing):
            raise OutboundOutcomeUnknown("manual_receipt_unbound")
    store.journal.append(
        dict(kind="manual_accepted", key=message.submission_key, receipt=receipt, at=stamp)
    )
    store.journal.refresh()


def receipt(store, member, form):
    """A read-only lookup. It can never create or retry a submission."""
    j = store.journal
    with j.lock, store._connect() as db:
        key = inbox.digest("manual-v1", j.scope, form.operation)
        prior = j.manual_attempts.get(key)
        if not prior:
            return dict(captured=False, uncertain=False)
        address = pilot.recipient(db, store.settings, form.conversation)
        if not address:
            raise HTTPException(409)
        message = OutboundMessage(
            store.settings.ycloud_phone, address, form.text, submission_key=key
        )
        if (
            prior["conversation"] != form.conversation
            or prior["cursor"] != form.cursor
            or prior["digest"] != sha256(encode_message(message)).hexdigest()
            or prior["actor"] != sha256(member["email"].encode()).hexdigest()
        ):
            raise HTTPException(409)
        return dict(captured=key in j.manual_accepted, uncertain=key not in j.manual_accepted)


def send(company, member, form, expired):
    if member["role"] != "operator":
        raise HTTPException(403)
    channel = getattr(company, "external_channel", None)
    if not channel or not form.confirmed:
        raise HTTPException(409)
    store = channel.state.store
    j = store.journal
    s = store.settings
    if (
        not store.pg
        or not store.pg.gate.restricted
        or store.pg.gate.store is not company
        or store.pg.gate.profile is not company.profile
        or member["company"] != store.pg.gate.binding[0]
        or not s.installation_id
        or not s.free_service_verified
        or not pilot.valid(s)
        or s.ycloud_operation_mode != "continuous"
        or channel.state.sender.store is not store
    ):
        raise HTTPException(409)
    if not j.lock.acquire(blocking=False):
        raise HTTPException(503)
    try:
        j.refresh()
        actor = sha256(member["email"].encode()).hexdigest()
        key = inbox.digest("manual-v1", j.scope, form.operation)
        with store._connect() as db:
            address = pilot.recipient(db, s, form.conversation)
        if not address:
            raise HTTPException(409, "review_required")
        message = OutboundMessage(s.ycloud_phone, address, form.text, submission_key=key)
        permit = Permit(
            company,
            member,
            form,
            expired,
            message,
            actor,
            sha256(encode_message(message)).hexdigest(),
        )
        result = dict(applied=True, operation=form.operation)
        prior = j.manual_attempts.get(key)
        if prior:
            if (
                prior["conversation"] != form.conversation
                or prior["digest"] != permit.digest
                or prior["actor"] != actor
                or prior["cursor"] != form.cursor
                or key not in j.manual_accepted
                or expired()
            ):
                raise HTTPException(409, "review_required")
            with store._connect():
                return result
        if owner_session.personal(s) and (
            not owner_session.operator_replies(store) or not owner_session.can_submit(store)
        ):
            raise HTTPException(409, "review_required")
        review(permit)
        store._manual_permits[key] = permit
        try:
            acceptance = channel.state.sender.send(message, timeout_seconds=5)
            record(store, message, form.conversation, acceptance.provider_message_id)
        except (OutboundOutcomeUnknown, OutboundPermanentError):
            raise HTTPException(503, "manual_review_required") from None
        finally:
            store._manual_permits.pop(key, None)
        return result
    finally:
        j.lock.release()


def recover_signed_update(store, event, item):
    """Only called after authentication, tenant routing and durable status storage."""
    j = store.journal
    key = item.get("externalId")
    prior = j.manual_attempts.get(key) if isinstance(key, str) else None
    text = item.get("text")
    if (
        not prior
        or key in j.manual_accepted
        or event.status.value not in {"sent", "delivered", "read"}
        or event.channel_id != store.settings.ycloud_phone
        or not pilot.includes(store.settings, event.customer_address)
        or item.get("wabaId") != store.settings.ycloud_waba_id
        or item.get("id") != event.provider_message_id
        or item.get("type") != "text"
        or not isinstance(text, dict)
        or not isinstance(text.get("body"), str)
    ):
        return
    message = OutboundMessage(
        event.channel_id, event.customer_address, text["body"], submission_key=key
    )
    if sha256(encode_message(message)).hexdigest() == prior["digest"]:
        record(store, message, prior["conversation"], event.provider_message_id)
