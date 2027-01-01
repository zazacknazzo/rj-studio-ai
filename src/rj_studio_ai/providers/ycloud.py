"""Official YCloud text transport; business behavior stays in the existing pipeline."""

import hashlib
import hmac
import json
import re
from contextlib import nullcontext
from datetime import UTC, datetime
from time import time

import httpx

from rj_studio_ai.domain import (
    AudioAttachment,
    DeliveryStatus,
    DeliveryStatusReceived,
    EventOrigin,
    HumanMessageObserved,
    InboundAudioReceived,
    InboundMessageReceived,
    MessageReference,
    ProviderEventMetadata,
    ProviderWebhookEventBatch,
)
from rj_studio_ai.providers.base import (
    InboundWebhookAdapter,
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    OutboundMessageSender,
    OutboundOutcomeUnknown,
    OutboundPermanentError,
    ProviderAcceptance,
    ProviderWebhookResponse,
)
from rj_studio_ai.providers.waha import _unique_object, is_waha_opt_out


def phone(value):
    if not isinstance(value, str) or not re.fullmatch(r"\+[1-9][0-9]{7,14}", value):
        raise ValueError("ycloud_e164_required")
    return value


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() is None:
        raise ValueError("ycloud_timezone_required")
    return result.astimezone(UTC)


class UnsupportedInbound(InboundMessageReceived):
    """The business receives a handoff marker, never a provider-supplied media link."""


class YCloudAdapter(InboundWebhookAdapter):
    name = "ycloud"

    def __init__(
        self,
        *,
        secret,
        sender,
        waba_id,
        participants,
        clock=time,
        customer_allowed=None,
        audio_enabled=None,
        direct_only=False,
        created_events=False,
        handoff_media=False,
        honor_late_stops=False,
    ):
        self._secret, self.sender, self.waba_id, self.clock = secret, phone(sender), waba_id, clock
        self.participants = frozenset(phone(p) for p in participants)
        self.direct_only = direct_only
        self.created_events = created_events
        self.handoff_media = handoff_media
        self.honor_late_stops = honor_late_stops
        self.customer_allowed = customer_allowed or (lambda customer: customer in self.participants)
        self.audio_enabled = audio_enabled or (lambda: False)
        if not secret or not waba_id or not self.participants or sender in self.participants:
            raise ValueError("ycloud_private_scope_required")

    def is_configured(self):
        return bool(self._secret)

    def acknowledge(self):
        return ProviderWebhookResponse("", "application/json", 204)

    def receive(self, webhook):
        # YCloud signs the literal timestamp + '.' + the unchanged request bytes.
        fields = webhook.headers.get("ycloud-signature", "").split(",")
        pairs = [part.strip().split("=", 1) for part in fields]
        stamps = [p[1] for p in pairs if len(p) == 2 and p[0] == "t"]
        signatures = [p[1] for p in pairs if len(p) == 2 and p[0] == "s"]
        if (
            len(stamps) != 1
            or not re.fullmatch(r"[0-9]{1,12}", stamps[0])
            or abs(self.clock() - int(stamps[0])) > 300
            or not any(
                re.fullmatch(r"[a-f0-9]{64}", value)
                and hmac.compare_digest(
                    value,
                    hmac.new(
                        self._secret.encode(),
                        stamps[0].encode() + b"." + webhook.body,
                        hashlib.sha256,
                    ).hexdigest(),
                )
                for value in signatures
            )
        ):
            raise InvalidWebhookSignature("ycloud_authentication")
        try:
            raw = json.loads(webhook.body, object_pairs_hook=_unique_object)
            event_id = raw["id"]
            if not isinstance(event_id, str) or not 1 <= len(event_id) <= 200:
                raise ValueError()
            occurred = timestamp(raw["createTime"])
            kind = raw["type"]
            if self.created_events and kind == "whatsapp.smb.message.created":
                kind = "whatsapp.smb.message.echoes"
            empty = ProviderWebhookEventBatch(())
            if kind not in {
                "whatsapp.inbound_message.received",
                "whatsapp.message.updated",
                "whatsapp.smb.message.echoes",
            }:
                return empty
            inbound = kind == "whatsapp.inbound_message.received"
            item = raw["whatsappInboundMessage" if inbound else "whatsappMessage"]
            if item["wabaId"] != self.waba_id:
                return empty
            if self.direct_only and any(
                key in scope
                for scope in (raw, item)
                for key in ("group", "groupId", "group_id", "groupJid", "participant")
            ):
                return empty
            source, destination = phone(item["from"]), phone(item["to"])
            customer, channel = (source, destination) if inbound else (destination, source)
            if (
                channel != self.sender
                or customer == self.sender
                or not self.customer_allowed(customer)
            ):
                return empty
            identity = item["id"]
            if not isinstance(identity, str) or not 1 <= len(identity) <= 200:
                raise ValueError()
            aliases = (MessageReference("ycloud", identity),)
            if item.get("wamid"):
                aliases += (MessageReference("whatsapp", item["wamid"]),)
            origin = (
                EventOrigin.CUSTOMER
                if inbound
                else (
                    EventOrigin.HUMAN_OPERATOR
                    if kind == "whatsapp.smb.message.echoes"
                    else EventOrigin.PROVIDER
                )
            )
            sent = timestamp(
                item["sendTime"] if inbound else item.get("sendTime", raw["createTime"])
            )
            metadata = ProviderEventMetadata(event_id, origin, occurred, aliases, sent)
            if inbound:
                # Old history/replayed source events never reopen Meta's service window.
                age = self.clock() - sent.timestamp()
                late_stop = (
                    self.honor_late_stops
                    and age > 86400
                    and item.get("type") == "text"
                    and isinstance(item["text"]["body"], str)
                    and is_waha_opt_out(item["text"]["body"])
                )
                if not late_stop and not 0 <= age <= 86400:
                    return empty
                audio = item.get("type") == "audio" and self.audio_enabled()
                unsupported = item.get("type") != "text" and not audio
                if unsupported and not self.handoff_media:
                    return empty
                attachment = None
                if audio:
                    media = item["audio"]
                    values = [media[k] for k in ("link", "mime_type", "sha256")]
                    if any(not isinstance(v, str) or not 1 <= len(v) <= 8192 for v in values):
                        raise ValueError()
                    attachment = AudioAttachment(*values)
                if unsupported:
                    body = "[Confira a mensagem no WhatsApp Business]"
                else:
                    body = "[Mensagem de áudio]" if audio else item["text"]["body"]
                if not isinstance(body, str) or not body.strip() or len(body) > 16000:
                    raise ValueError()
                body.encode("utf-8")
                # wamid is stable even if provider emits another envelope/message ID.
                model = InboundAudioReceived if audio else InboundMessageReceived
                event = (UnsupportedInbound if unsupported else model)(
                    "ycloud",
                    item.get("wamid") or identity,
                    customer,
                    channel,
                    body,
                    metadata=metadata,
                    **({"attachment": attachment} if audio else {}),
                )
            elif kind == "whatsapp.smb.message.echoes":
                text = item.get("text", {}).get("body") if item.get("type") == "text" else None
                event = HumanMessageObserved(
                    "ycloud", identity, channel, customer, metadata, body=text
                )
            else:
                status = item.get("status")
                if status not in {"sent", "delivered", "read", "failed"}:
                    return empty
                event = DeliveryStatusReceived(
                    "ycloud",
                    identity,
                    DeliveryStatus(status),
                    "ycloud_delivery_failed" if status == "failed" else None,
                    metadata=metadata,
                    channel_id=channel,
                    customer_address=customer,
                )
            return ProviderWebhookEventBatch((event,))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise InvalidWebhookPayload("ycloud_payload_invalid") from None


def _tribel_submission(store, api):
    # Import lazily. The original pilot has no platform database dependency.
    if type(store).__module__ != "rj_studio_ai.tribel.delivery":
        return False
    from rj_studio_ai.tribel.delivery import Submission

    return type(store) is Submission and store.api is api


class YCloudAPI:
    def __init__(self, key, *, client=None):
        self._key, self.client = key, client

    def request(self, method, path, *, timeout=10, payload=None):
        # Supported account access is read-only. Outbound HTTP has one guarded API.
        read_only = path == "whatsapp/phoneNumbers" or re.fullmatch(
            r"whatsapp/messages/[A-Za-z0-9_-]{1,200}", path
        )
        if method != "GET" or not read_only or payload is not None:
            raise OutboundPermanentError("ycloud_guarded_submission_required")
        return self._exchange(method, path, timeout=timeout)

    def _exchange(self, method, path, *, timeout, wire=None):
        with (
            httpx.Client(trust_env=False) if self.client is None else nullcontext(self.client)
        ) as c:
            return c.request(
                method,
                "https://api.ycloud.com/v2/" + path,
                headers={"X-API-Key": self._key, "Content-Type": "application/json"},
                content=wire,
                timeout=timeout,
                follow_redirects=False,
            )

    def submit(self, message, *, store, timeout):
        # A caller cannot substitute a permissive eligibility callback or store.
        from rj_studio_ai.ycloud_live import YCloudStore

        if type(store) is not YCloudStore and not _tribel_submission(store, self):
            raise OutboundPermanentError("ycloud_strict_store_required")
        wire = encode_message(message)
        with store.submission(message, wire):
            return self._exchange(
                "POST", "whatsapp/messages/sendDirectly", timeout=timeout, wire=wire
            )

    def account(self, sender, waba):
        r = self.request("GET", "whatsapp/phoneNumbers")
        if r.status_code != 200:
            raise ValueError("ycloud_account_unavailable")
        item = next((p for p in r.json().get("items", []) if p.get("phoneNumber") == sender), {})
        if (
            item.get("wabaId") != waba
            or item.get("status") != "CONNECTED"
            or not item.get("isOnBizApp")
        ):
            raise ValueError("ycloud_coexistence_unverified")
        return {"connected": True, "coexistence": True, "quality": item.get("qualityRating")}

    def message(self, identity):
        if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", identity):
            raise ValueError("ycloud_provider_message_identity_required")
        response = self.request("GET", "whatsapp/messages/" + identity)
        if response.status_code != 200:
            raise ValueError("ycloud_reconciliation_evidence_unavailable")
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("ycloud_reconciliation_evidence_unavailable")
        return result


def encode_message(message):
    if not isinstance(message.submission_key, str) or not message.submission_key:
        raise OutboundPermanentError("ycloud_submission_identity_required")
    return json.dumps(
        {
            "from": phone(message.sender_address),
            "to": phone(message.recipient_address),
            "type": "text",
            "text": {"body": message.body, "preview_url": False},
            "externalId": message.submission_key,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


class YCloudSender(OutboundMessageSender):
    def __init__(self, api, *, store):
        from rj_studio_ai.ycloud_live import YCloudStore

        if type(api) is not YCloudAPI or (
            type(store) is not YCloudStore and not _tribel_submission(store, api)
        ):
            raise ValueError("ycloud_guarded_composition_required")
        self.api, self.store = api, store

    def send(self, message, *, timeout_seconds):
        try:
            response = self.api.submit(message, store=self.store, timeout=timeout_seconds)
            if response.status_code in {400, 401, 403, 404, 422}:
                raise OutboundPermanentError("ycloud_rejected")
            if response.status_code not in {200, 201}:
                raise OutboundOutcomeUnknown("ycloud_ambiguous_response")
            result = response.json()
            if not isinstance(result, dict):
                raise OutboundOutcomeUnknown("ycloud_invalid_receipt")
            if getattr(self.store.settings, "supervised_pilot", False) or getattr(
                self.store.settings, "general_inbound", False
            ):
                expected = {
                    "from": message.sender_address,
                    "to": message.recipient_address,
                    "externalId": message.submission_key,
                    "wabaId": self.store.settings.ycloud_waba_id,
                }
                if any(result.get(k) != v for k, v in expected.items()) or result.get(
                    "status"
                ) not in {"accepted", "sent", "delivered", "read"}:
                    raise OutboundOutcomeUnknown("ycloud_receipt_scope_mismatch")
            identity = result.get("id")
            if not isinstance(identity, str) or not identity or result.get("status") == "failed":
                raise OutboundOutcomeUnknown("ycloud_acceptance_unverified")
            return ProviderAcceptance(identity)
        except (httpx.HTTPError, ValueError, KeyError):
            raise OutboundOutcomeUnknown("ycloud_submission_unknown") from None
