"""Dormant authenticated Telnyx Message parsing; no runtime factory or sending."""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime

from rj_studio_ai.channel_lifecycle import TelnyxChannelBinding
from rj_studio_ai.config import Settings
from rj_studio_ai.domain import (
    ChannelAvailability,
    ChannelAvailabilityChanged,
    ChannelLifecycleReason,
    ChannelScope,
    DeliveryStatus,
    DeliveryStatusReceived,
    EventOrigin,
    HumanMessageObserved,
    InboundMessageReceived,
    MessageEdited,
    MessageReference,
    MessageRevoked,
    ProviderDeliveryEvidence,
    ProviderEventMetadata,
    ProviderWebhookEventBatch,
)
from rj_studio_ai.providers.base import (
    InboundWebhookAdapter,
    InvalidWebhookPayload,
    ProviderWebhookRequest,
    ProviderWebhookResponse,
)
from rj_studio_ai.providers.telnyx import TelnyxWebhookAuthenticator


def _identifier(value: object) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 512
        or any(character.isspace() or ord(character) < 32 for character in value)
        or not value.isascii()
    ):
        raise ValueError("Invalid identifier")
    return value


def _phone(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"\+[1-9][0-9]{1,14}", value) is not None


def _customer(address: object, body: dict) -> str:
    # body.from is a customer in BOTH documented envelopes, never direction evidence.
    body_from = body.get("from")
    opaque = body.get("from_user_id")
    if opaque is not None:
        _identifier(opaque)
        if body_from in (None, ""):
            if address not in (None, "", opaque):
                raise ValueError("Contradictory opaque customer")
            return "bsuid:" + opaque
    if _phone(address):
        if body_from not in (None, "", address):
            raise ValueError("Contradictory customer")
        return address
    raise ValueError("Unresolved customer")


def _event_time(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})",
        value,
    ):
        raise ValueError("Invalid event time")
    return datetime.fromisoformat(value).astimezone(UTC)


def _source_time(value: object, occurred_at: datetime) -> datetime | None:
    # No fallback to envelope time, signature time, received_at or local wall time.
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}", value):
        return None
    try:
        source = datetime.fromtimestamp(int(value), UTC)
    except (ValueError, OverflowError, OSError):
        return None
    # Receipt-relative eligibility belongs to the admission transaction. A replay
    # must retain identical provenance even when the local clock catches up.
    return source if source <= occurred_at else None


class TelnyxMessageAdapter(InboundWebhookAdapter):
    """Offline Tickets 07–09 contracts; unsupported callbacks never empty-success."""

    def __init__(self, settings: Settings, *, clock: Callable[[], float]) -> None:
        self._authenticator = TelnyxWebhookAuthenticator(settings, clock=clock)
        self.channel_binding = TelnyxChannelBinding(
            settings.telnyx_waba_id,
            settings.telnyx_phone_number,
            settings.telnyx_organization_id,
            settings.telnyx_messaging_profile_id,
        )

    def is_configured(self) -> bool:
        # Local ingress configuration only, not channel or delivery readiness.
        return True

    def receive(self, webhook: ProviderWebhookRequest) -> ProviderWebhookEventBatch:
        raw = self._authenticator.authenticate(webhook)
        try:
            data = json.loads(raw)["data"]
            event_type = data["event_type"]
            if event_type == "whatsapp.account.update":
                return ProviderWebhookEventBatch((_lifecycle(data),))
            if event_type in ("message.sent", "message.finalized", "message.read"):
                return ProviderWebhookEventBatch((_delivery_status(data),))
            if event_type not in ("message.received", "message.echo"):
                raise ValueError("Unsupported event")
            payload = data["payload"]
            echo = event_type == "message.echo"
            if echo and payload.get("origin") != "whatsapp_business_app":
                raise ValueError("Invalid echo origin")
            message_id = _identifier(payload["id"])
            body = payload["body"]
            if not isinstance(body, dict):
                raise ValueError("Invalid body")
            if "id" in body and body["id"] != message_id:
                raise ValueError("Contradictory message identity")
            sender = payload.get("from", {})
            if not isinstance(sender, dict):
                raise ValueError("Invalid sender")
            customer = _customer(payload["to"] if echo else sender.get("phone_number"), body)
            channel = sender["phone_number"] if echo else payload["to"]
            if customer == channel:
                raise ValueError("Ambiguous customer")
            occurred_at = _event_time(data["occurred_at"])
            aliases = (
                (MessageReference("meta", _identifier(body["foreign_id"])),)
                if "foreign_id" in body
                else ()
            )
            metadata = ProviderEventMetadata(
                event_id=_identifier(data["id"]),
                origin=EventOrigin.HUMAN_OPERATOR if echo else EventOrigin.CUSTOMER,
                occurred_at=occurred_at,
                message_aliases=aliases,
                message_occurred_at=_source_time(body.get("timestamp"), occurred_at),
            )
            if echo:
                text = body.get("text", {}).get("body") if body.get("type") == "text" else None
                event = HumanMessageObserved(
                    "telnyx", message_id, channel, customer, metadata, body=text
                )
            elif body.get("type") in ("edit", "revoke"):
                kind = body["type"]
                change = body[kind]
                original = MessageReference(
                    "telnyx_original_opaque", _identifier(change["original_message_id"])
                )
                if kind == "edit" and not isinstance(change["message"], dict):
                    raise ValueError("Invalid edit")
                event = (MessageEdited if kind == "edit" else MessageRevoked)(
                    "telnyx", message_id, channel, customer, original, metadata
                )
            elif body.get("type") == "text":
                text = body["text"]["body"]
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Invalid text")
                # Reject unpaired JSON surrogates before SQLite encoding can fail.
                text.encode("utf-8")
                event = InboundMessageReceived(
                    "telnyx", message_id, customer, channel, text, metadata=metadata
                )
            else:
                raise ValueError("Unsupported content")
            return ProviderWebhookEventBatch((event,))
        except (ValueError, KeyError, TypeError, OverflowError, OSError):
            raise InvalidWebhookPayload("Invalid or unsupported Telnyx Message event") from None

    def acknowledge(self) -> ProviderWebhookResponse:
        return ProviderWebhookResponse("", "application/json", 204)


def _delivery_status(data: dict) -> DeliveryStatusReceived:
    payload = data["payload"]
    recipients = payload["to"]
    if (
        not isinstance(recipients, list)
        or len(recipients) != 1
        or not isinstance(recipients[0], dict)
        or not _phone(recipients[0].get("phone_number"))
        or payload.get("cc") not in (None, [])
        or payload.get("origin") is not None
    ):
        raise ValueError("Invalid delivery recipient or origin")
    recipient = recipients[0]
    source_status = recipient["status"]
    allowed = {
        "message.sent": {"sent", "queued", "sending"},
        "message.finalized": {
            "sent",
            "delivered",
            "read",
            "sending_failed",
            "delivery_failed",
            "failed",
            "delivery_unconfirmed",
            "expired",
            "queued",
            "sending",
        },
        "message.read": {"read"},
    }
    if not isinstance(source_status, str) or source_status not in allowed[data["event_type"]]:
        raise ValueError("Unsupported delivery status")
    status = {
        "sent": DeliveryStatus.SENT,
        "delivered": DeliveryStatus.DELIVERED,
        "read": DeliveryStatus.READ,
        "sending_failed": DeliveryStatus.FAILED,
        "delivery_failed": DeliveryStatus.FAILED,
        "failed": DeliveryStatus.FAILED,
    }.get(source_status, DeliveryStatus.UNKNOWN)
    channel = payload["from"]["phone_number"]
    if channel == recipient["phone_number"]:
        raise ValueError("Ambiguous delivery recipient")
    return DeliveryStatusReceived(
        "telnyx",
        _identifier(payload["id"]),
        status,
        "provider_delivery_failed" if status is DeliveryStatus.FAILED else None,
        metadata=ProviderEventMetadata(
            _identifier(data["id"]), EventOrigin.PROVIDER, _event_time(data["occurred_at"])
        ),
        channel_id=channel,
        customer_address=recipient["phone_number"],
        evidence=ProviderDeliveryEvidence(
            payload["organization_id"],
            payload["messaging_profile_id"],
            data["event_type"],
            source_status,
        ),
    )


def _lifecycle(data: dict) -> ChannelAvailabilityChanged:
    payload = data["payload"]
    # Unknown transitions reject before persistence/ACK; no guessed reconnect.
    reason = {
        "ACCOUNT_OFFBOARDED": ChannelLifecycleReason.OFFBOARDED,
        "PARTNER_REMOVED": ChannelLifecycleReason.DISCONNECTED,
        "ACCOUNT_RECONNECTED": ChannelLifecycleReason.RECONNECTED,
    }[payload["event"]]
    return ChannelAvailabilityChanged(
        "telnyx",
        ChannelScope.ACCOUNT,
        _identifier(payload["waba_id"]),
        ChannelAvailability.VERIFICATION_REQUIRED
        if reason is ChannelLifecycleReason.RECONNECTED
        else ChannelAvailability.BLOCKED,
        reason,
        ProviderEventMetadata(
            _identifier(data["id"]), EventOrigin.PROVIDER, _event_time(data["occurred_at"])
        ),
    )
