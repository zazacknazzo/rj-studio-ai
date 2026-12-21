"""Explicit company roster. Never infer audience from previous inbound traffic."""

from hashlib import sha256

from rj_studio_ai.providers.ycloud import phone


def supervised(settings):
    return getattr(settings, "supervised_pilot", False) is True


def valid(settings):
    people = settings.ycloud_participants
    if not supervised(settings):
        return len(people) == 1 and settings.ycloud_phone not in people
    try:
        return bool(
            settings.ycloud_operation_mode == "continuous"
            and settings.installation_id
            and settings.free_service_verified
            and not settings.recover_authorized
            and 1 <= len(people) <= 10
            and len(set(people)) == len(people)
            and phone(settings.ycloud_phone) not in people
            and all(phone(p) == p for p in people)
        )
    except ValueError:
        return False


def includes(settings, customer):
    return valid(settings) and customer in settings.ycloud_participants


def participant(scope, customer):
    return sha256(f"pilot-v1:{scope}:{customer}".encode()).hexdigest()


def roster(settings, scope):
    return sorted(participant(scope, p) for p in settings.ycloud_participants)


def recipient(db, settings, ref):
    """Only a conversation with a matching inbound on this sealed channel."""
    row = db.execute(
        "SELECT c.customer_address FROM conversations c "
        "JOIN conversation_operation_ids i ON i.conversation_id=c.id "
        "WHERE i.opaque_id=? AND c.provider='ycloud' AND EXISTS ("
        "SELECT 1 FROM messages m WHERE m.conversation_id=c.id AND m.provider='ycloud' "
        "AND m.direction='inbound' AND m.recipient_address=?)",
        (ref, settings.ycloud_phone),
    ).fetchone()
    if not row or not includes(settings, row[0]):
        return None
    return row[0]


def grant(witness, action, customer, **fields):
    """Reject a legacy witness or a grant made for a different participant or payload."""
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    settings, scope = witness.pilot_binding
    if not includes(settings, customer):
        raise OutboundOutcomeUnknown("pilot_recipient_denied")
    proof = dict(scope=scope, participant=participant(scope, customer))
    result = witness.command(action, **proof, **fields)
    expected = dict(**proof, identity=fields["identity"], digest=fields["digest"], action=action)
    if (
        result.get("pilot_roster") != roster(settings, scope)
        or result.get("pilot_grant") != expected
        or result.get("active") is not True
        or result.get("revoked") is not False
        or (result.get("policy") or {}).get("id") != fields["policy_id"]
    ):
        raise OutboundOutcomeUnknown("pilot_grant_unverified")
    return result


def blocked(db, journal):
    from .recovery import manual_blocked

    return manual_blocked(db, journal) or bool(
        db.execute(
            "SELECT 1 FROM outbound_deliveries WHERE provider='ycloud' "
            "AND (state IN ('unknown','failed') OR status_conflict=1) LIMIT 1"
        ).fetchone()
    )


def callback(store, event, item):
    """Do not put an unbound status into the legacy provider-id-only buffer."""
    from rj_studio_ai.domain import DeliveryStatusReceived, HumanMessageObserved

    if not isinstance(event, (DeliveryStatusReceived, HumanMessageObserved)):
        return
    identity = event.provider_message_id
    with store._connect() as db:
        rows = db.execute(
            "SELECT d.provider_channel_id,d.recipient_address,d.submission_key,m.body "
            "FROM outbound_deliveries d JOIN messages m ON m.id=d.outbound_message_id "
            "WHERE d.provider='ycloud' AND d.provider_message_id=? "
            "UNION ALL SELECT h.channel_id,c.customer_address,NULL,h.body "
            "FROM human_message_context h JOIN conversations c ON c.id=h.conversation_id "
            "WHERE h.provider='ycloud' AND h.provider_message_id=?",
            (identity, identity),
        ).fetchall()
    if not rows:
        if isinstance(event, DeliveryStatusReceived):
            raise LookupError("unbound_status_retry")
        return
    channel, customer, key, body = rows[0]
    if not key:
        digest = sha256(identity.encode()).hexdigest()
        key = next((k for k, v in store.journal.manual_accepted.items() if v == digest), None)
    if (
        len(rows) != 1
        or (channel, customer) != (event.channel_id, event.customer_address)
        or ("externalId" in item and item["externalId"] != key)
        or (
            "text" in item
            and (not isinstance(item["text"], dict) or item["text"].get("body") != body)
        )
    ):
        raise ValueError("callback_scope_conflict")


def current_generation(store, message):
    """After remote reservation the running job itself holds unresolved=true."""
    from .recovery import installation_matches

    journal = store.journal
    with journal.lock:
        journal.refresh()
        if (
            journal.paused
            or not journal.unresolved
            or not journal.policy_current()
            or not installation_matches(store)
            or not includes(store.settings, message.customer_address)
            or sha256(message.customer_address.encode()).hexdigest() in journal.revoked
        ):
            return False
        with store._connect() as db:
            return not blocked(db, journal) and bool(
                db.execute(
                    "SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id "
                    "JOIN message_processing p ON p.inbound_message_id=m.id "
                    "LEFT JOIN conversation_automation_controls a ON a.conversation_id=c.id "
                    "WHERE m.provider='ycloud' AND m.direction='inbound' "
                    "AND m.provider_message_id=? "
                    "AND c.customer_address=? AND m.recipient_address=? AND p.state='processing' "
                    "AND coalesce(a.paused,0)=0 AND p.automation_revision=coalesce(a.revision,0)",
                    (
                        message.provider_message_id,
                        message.customer_address,
                        store.settings.ycloud_phone,
                    ),
                ).fetchone()
            )
