"""Explicit company roster. Never infer audience from previous inbound traffic."""

from contextvars import ContextVar
from hashlib import sha256

from rj_studio_ai.providers.ycloud import phone


def general(settings):
    return getattr(settings, "general_inbound", False) is True


def supervised(settings):
    return general(settings) or getattr(settings, "supervised_pilot", False) is True


def audience(settings, scope):
    epoch = getattr(settings, "audience_epoch", 0)
    if not epoch:
        return None
    people = roster(settings, scope)
    mode = "inbound" if general(settings) else "list"
    channel = sha256(settings.ycloud_waba_id.encode()).hexdigest()
    digest = sha256(
        ":".join(["audience-v1", scope, channel, str(epoch), mode, *people]).encode()
    ).hexdigest()
    return dict(epoch=epoch, mode=mode, channel=channel, roster=people, digest=digest)


def binding(settings, scope):
    value = audience(settings, scope)
    return {"audience_scope": value["digest"]} if value else {}


def approval(settings, scope):
    return binding(settings, scope).get("audience_scope", scope)


def matches(settings, scope, remote):
    expected = audience(settings, scope)
    return remote.get("audience_revision") == expected and remote.get("pilot_roster") == (
        roster(settings, scope) if supervised(settings) else None
    )


def valid(settings):
    from . import owner_session

    if owner_session.personal(settings) and not owner_session.configured(settings):
        return False
    people = settings.ycloud_participants
    owner = getattr(settings, "ledger_owner", None)
    epoch = getattr(settings, "audience_epoch", 0)
    if owner is not None or epoch or general(settings):
        try:
            if not (
                supervised(settings)
                and type(epoch) is int
                and epoch > 0
                and owner
                and phone(owner) == owner
                and owner != settings.ycloud_phone
                and settings.ycloud_waba_id
                and 1 <= settings.monthly_brl <= 30
            ):
                return False
        except ValueError:
            return False
        if general(settings) and (settings.supervised_pilot or tuple(people) != (owner,)):
            return False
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
    if not valid(settings):
        return False
    if general(settings):
        try:
            return customer != settings.ycloud_phone and phone(customer) == customer
        except ValueError:
            return False
    return customer in settings.ycloud_participants


def participant(scope, customer):
    return sha256(f"pilot-v1:{scope}:{customer}".encode()).hexdigest()


def roster(settings, scope):
    return sorted(participant(scope, p) for p in settings.ycloud_participants)


def recipient(db, settings, ref, *, live=None):
    """Only a conversation with a matching inbound on this sealed channel."""
    row = db.execute(
        "SELECT c.customer_address FROM conversations c "
        "JOIN conversation_operation_ids i ON i.conversation_id=c.id "
        "WHERE i.opaque_id=? AND c.provider='ycloud' AND EXISTS ("
        "SELECT 1 FROM messages m WHERE m.conversation_id=c.id AND m.provider='ycloud' "
        "AND m.direction='inbound' AND m.recipient_address=?)",
        (ref, settings.ycloud_phone),
    ).fetchone()
    from . import owner_session

    if not row or not (
        owner_session.includes(live, row[0]) if live is not None else includes(settings, row[0])
    ):
        return None
    return row[0]


def grant(witness, action, customer, **fields):
    """Reject a legacy witness or a grant made for a different participant or payload."""
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    from . import owner_session

    settings, scope = witness.pilot_binding
    window = None
    if owner_session.personal(settings):
        store = witness.pilot_store
        with store.journal.lock:
            store.journal.refresh()
            if not owner_session.current(store) or (
                action not in ("consume", "model")
                and not (action == "manual" and store.owner_window.limits.operator_replies)
            ):
                raise OutboundOutcomeUnknown("owner_session_closed")
            window = store.owner_window
            fields["session_id"] = window.limits.id
    if not (owner_session.includes(store, customer) if window else includes(settings, customer)):
        raise OutboundOutcomeUnknown("pilot_recipient_denied")
    proof = dict(scope=scope, participant=participant(scope, customer))
    result = witness.command(action, **proof, **binding(settings, scope), **fields)
    expected = dict(**proof, identity=fields["identity"], digest=fields["digest"], action=action)
    if (
        (
            window is not None
            and (
                not window.matches(result)
                or not owner_session.current(store)
                or store.owner_window is not window
            )
        )
        or not matches(settings, scope, result)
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


# A panel request can authorize the model alone, bound to this exact sealed read.
# Never make a held inbound eligible for automated processing or delivery.
draft_authority = ContextVar("draft_authority", default=None)


def current_generation(store, message):
    """After remote reservation the running job itself holds unresolved=true."""
    from . import owner_session
    from .recovery import installation_matches

    journal = store.journal
    with journal.lock:
        journal.refresh()
        if (
            journal.paused
            or not journal.unresolved
            or not journal.policy_current()
            or not installation_matches(store)
            or not owner_session.includes(store, message.customer_address)
            or sha256(message.customer_address.encode()).hexdigest() in journal.revoked
        ):
            return False
        with store._connect() as db:
            draft = draft_authority.get()
            if draft is not None:
                from .suggestions import enabled

                return (
                    enabled(store)
                    and draft[:3] == (store, message, journal.control_revision)
                    and draft[3](db)
                    and not blocked(db, journal)
                )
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


def transition(store, candidate):
    """Signed compare-and-swap while paused. Transfer no data and never activate."""
    from .recovery import reconciled

    j = store.journal
    s = store.settings
    with j.lock:
        j.refresh()
        remote = store.witness.command("status")
        owner = getattr(s, "ledger_owner", None) or s.ycloud_participants[0]
        fields = (
            "installation_id",
            "ycloud_waba_id",
            "ycloud_phone",
            "ycloud_authorized_at",
            "ycloud_authorized_until",
            "monthly_brl",
            "ycloud_witness_url",
        )
        if (
            not j.paused
            or j.continuity_desired
            or not valid(candidate)
            or not candidate.audience_epoch
            or candidate.ledger_owner != owner
            or candidate.audience_epoch != s.audience_epoch + 1
            or any(getattr(s, k) != getattr(candidate, k) for k in fields)
            or not reconciled(store, remote, activating=True)
        ):
            raise ValueError("transition_requires_reconciliation")
        with store._connect() as db:
            if (
                blocked(db, j)
                or db.execute(
                    "SELECT 1 FROM message_processing "
                    "WHERE state IN ('processing','retryable') LIMIT 1"
                ).fetchone()
            ):
                raise ValueError("transition_requires_idle_channel")
        # The single-holder assistant is not a grant for another audience.
        # Clear it under both stops before even attempting the remote change.
        if j.manual_only or j.suggestions_enabled:
            j.append(
                dict(
                    kind="ycloud_operator_settings",
                    control_revision=j.control_revision,
                    manual_only=False,
                    suggestions_enabled=False,
                )
            )
            j.refresh()
        result = store.witness.command(
            "transition",
            operator=True,
            expected_revision=remote["revision"],
            policy_id=j.persistent_policy["id"],
            previous=approval(s, j.scope),
            next_audience=audience(candidate, j.scope),
        )
        if (
            not matches(candidate, j.scope, result)
            or result.get("active") is not False
            or result.get("revision") != remote["revision"] + 1
            or any(
                result.get(k) != remote[k]
                for k in ("policy", "models", "submissions", "service", "monthly_ai_budget")
            )
        ):
            raise ValueError("inspect_remote_before_continuing")
        return result["audience_revision"]
