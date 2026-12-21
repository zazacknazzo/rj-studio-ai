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
