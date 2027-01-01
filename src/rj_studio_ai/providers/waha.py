"""WAHA WEBJS text channel. No intelligence or conversation memory lives here."""

import hashlib
import hmac
import json
import re
import unicodedata
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime
from time import time
from urllib.parse import urlparse

import httpx

from rj_studio_ai.domain import (
    DeliveryStatus,
    DeliveryStatusReceived,
    EventOrigin,
    HumanMessageObserved,
    InboundMessageReceived,
    MessageReference,
    OutboundMessage,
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
    ProviderWebhookRequest,
    ProviderWebhookResponse,
)

WAHA_CONTACT_TIMEOUT_SECONDS = 40


_NEGATED_INFINITIVE = re.compile(
    r"(?:^| )nao (?:quero|desejo|precisa|deve|gostaria de|e para|vou|pretendo)$"
)
_NEGATED_REQUEST = re.compile(
    r"(?:^| )(?:(?:peco|quero|desejo|gostaria|espero|prefiro|solicito) "
    r"(?:que|para) (?:(?:voce|voces) )?|por favor[, ]+)nao$"
)


def _continues_negation(lines, start, request):
    # A self-contained negative request or STOP is unambiguous. Check this
    # only after removing courtesies from the entire candidate, not line one.
    if request == "stop" or request.startswith("nao "):
        return False
    # The same candidate may also start after a courtesy on separate lines.
    if start and lines[start - 1].rstrip(",") == "por favor":
        start -= 1
    elif start >= 2 and lines[start - 2] == "por" and lines[start - 1].rstrip(",") == "favor":
        start -= 2
    if not start:
        return False
    if lines[start - 1] in {"nao", "nem", "nunca"}:
        return True
    # "Peço que não" can govern an imperative. "Já disse que não" is
    # complete and does not negate the next independent instruction.
    prefix = " ".join(lines[max(0, start - 6) : start])
    if _NEGATED_REQUEST.search(prefix):
        return True
    return bool(
        request.split()[0] in {"parar", "sair", "cancelar"} and _NEGATED_INFINITIVE.search(prefix)
    )


def _message_lines(body):
    plain = "".join(
        c for c in unicodedata.normalize("NFKD", body.casefold()) if not unicodedata.combining(c)
    )
    return [" ".join(line.split()) for line in plain.splitlines() if line.strip()]


def is_waha_opt_out(body):
    """Match whole lines, including a complete request split across line breaks."""
    return _requests_stop(_message_lines(body))


def continued_opt_out(previous, body):
    """Only consider a command that starts before and finishes in this message."""
    # Nine earlier words plus room for the courtesy and negation tests.
    lines = []
    for text in reversed(previous):
        lines = _message_lines(text)[-17:] + lines
        if len(lines) >= 17:
            break
    if not lines:
        return False
    before = lines[-17:]
    return _requests_stop(before + _message_lines(body)[:9], boundary=len(before))


def _requests_stop(lines, boundary=0):
    for i in range(max(0, boundary - 9), boundary or len(lines)):
        line = lines[i]
        # The longest expression has six words plus two optional courtesies.
        # Bound both the number of windows and the work per window.
        candidate = line
        for end in range(i, min(len(lines), i + 10)):
            if end != i:
                if len(candidate) + len(lines[end]) > 120:
                    break
                candidate += " " + lines[end]
            if end < boundary:
                continue
            request = _stop_request(candidate)
            if request and not _continues_negation(lines, i, request):
                return True
    return False


def _stop_request(line):
    text = line.rstrip(".! ")
    text = re.sub(r"^por favor[, ]+", "", text)
    text = re.sub(r"(?:, ?| )por favor$", "", text).rstrip(".! ")
    if text in {
        "pare",
        "parar",
        "stop",
        "sair",
        "cancelar mensagens",
        "nao me envie mensagens",
    } or re.fullmatch(
        r"(?:nao quero (?:mais )?receber (?:suas? )?mensagens|"
        r"pare de (?:me )?(?:mandar|enviar) mensagens|me (?:remova|tire) (?:da |dessa )lista)",
        text,
    ):
        return text
    return None


def phone_chat(value: str) -> str:
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", value):
        raise ValueError("phone_requires_e164")
    return value[1:] + "@c.us"


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True)
class WahaObservation:
    batch: ProviderWebhookEventBatch
    participant: str | None = None
    disconnected: bool = False
    opt_out: bool = False


class WahaAdapter(InboundWebhookAdapter):
    def __init__(
        self,
        *,
        secret,
        secondary,
        participants,
        session="default",
        clock=time,
        all_direct=False,
        operational_events=False,
    ):
        self.all_direct = all_direct
        self.operational_events = operational_events
        self._secret = secret
        self.secondary = phone_chat(secondary)
        self.participants = frozenset(phone_chat(p) for p in participants)
        self.session = session
        self.clock = clock
        self.identity_aliases = {value: value for value in (*self.participants, self.secondary)}
        if (
            len(secret) < 32
            or len(self.participants) > 2
            or (not self.all_direct and not self.participants)
            or self.secondary in self.participants
            or session != "default"
        ):
            raise ValueError("invalid_private_waha_scope")

    def accepts_sender(self, address):
        return (
            isinstance(address, str)
            and re.fullmatch(r"[0-9]{1,20}@(c\.us|lid)", address) is not None
            and self.identity_aliases.get(address, address) != self.secondary
            and (self.all_direct or address in self.participants)
        )

    def reply_aliases(self, recipient):
        aliases = dict(self.identity_aliases)
        if self.all_direct and self.accepts_sender(recipient):
            aliases[recipient] = recipient
        return aliases

    def bind_verified_identities(self, aliases):
        allowed = self.participants | {self.secondary}
        bound = {value: value for value in allowed}
        for alias, canonical in aliases.items():
            if (
                canonical not in allowed
                or not re.fullmatch(r"[0-9]{1,20}@(c\.us|lid)", alias)
                or (alias in bound and bound[alias] != canonical)
            ):
                raise ValueError("waha_identity_conflict")
            bound[alias] = canonical
        self.identity_aliases = bound

    def is_configured(self):
        return True

    def acknowledge(self):
        return ProviderWebhookResponse(body="", media_type="application/json", status_code=204)

    def receive(self, webhook):
        return self.observe(webhook).batch

    def observe(self, webhook: ProviderWebhookRequest) -> WahaObservation:
        signature = webhook.headers.get("x-webhook-hmac", "")
        if (
            webhook.headers.get("x-webhook-hmac-algorithm") != "sha512"
            or not re.fullmatch(r"[a-f0-9]{128}", signature)
            or not hmac.compare_digest(
                signature, hmac.new(self._secret.encode(), webhook.body, hashlib.sha512).hexdigest()
            )
        ):
            raise InvalidWebhookSignature("waha_authentication")
        try:
            raw = json.loads(webhook.body, object_pairs_hook=_unique_object)
            if not isinstance(raw, dict) or raw.get("session") != self.session:
                raise ValueError()
            if raw.get("engine") != "WEBJS":
                raise ValueError()
            timestamp = raw["timestamp"]
            if type(timestamp) is not int or abs(self.clock() - timestamp / 1000) > 300:
                raise ValueError()
            payload = raw["payload"]
            if not isinstance(payload, dict):
                raise ValueError()
            empty = ProviderWebhookEventBatch(())
            if raw.get("event") == "session.status":
                # A reconnect observation never grants authority or resumes automation.
                return WahaObservation(empty, disconnected=payload.get("status") != "WORKING")
            if self.operational_events and raw.get("event") in {"message.any", "message.ack"}:
                if self.identity_aliases.get((raw.get("me") or {}).get("id")) != self.secondary:
                    raise ValueError()
                if payload.get("fromMe") is not True:
                    return WahaObservation(empty)
                if raw["event"] == "message.any" and (payload.get("_data") or {}).get("type") in {
                    "protocol",
                    "e2e_notification",
                    "notification_template",
                    "notification",
                    "gp2",
                    "ciphertext",
                    "call_log",
                    "revoked",
                }:
                    # WhatsApp emits own protocol/control Messages (including
                    # empty sync events) when a Customer writes. They are not
                    # a team response and must never create a human pause.
                    return WahaObservation(empty)
                recipient = payload.get("to")
                customer = self.identity_aliases.get(
                    recipient, recipient if self.all_direct else None
                )
                if not self.accepts_sender(customer) or payload.get("participant"):
                    return WahaObservation(empty)
                identifier = payload.get("id")
                if isinstance(identifier, dict):
                    identifier = identifier.get("_serialized")
                match = (
                    re.fullmatch(r"true_([0-9]{1,20}@(c\.us|lid))_[A-Za-z0-9_-]{1,128}", identifier)
                    if isinstance(identifier, str)
                    else None
                )
                if not match or not re.fullmatch(r"evt_[A-Za-z0-9_-]{1,128}", raw.get("id", "")):
                    raise ValueError()
                if match[1] != recipient and self.identity_aliases.get(match[1]) != customer:
                    return WahaObservation(empty, disconnected=True)
                origin = (
                    EventOrigin.PROVIDER
                    if raw["event"] == "message.ack"
                    else EventOrigin.HUMAN_OPERATOR
                )
                metadata = ProviderEventMetadata(
                    event_id=raw["id"],
                    origin=origin,
                    occurred_at=datetime.fromtimestamp(timestamp / 1000, UTC),
                    message_aliases=(MessageReference("waha-wire", identifier),),
                )
                if raw["event"] == "message.ack":
                    ack = payload.get("ack")
                    if type(ack) is not int or ack not in {-1, 1, 2, 3, 4}:
                        return WahaObservation(empty)
                    status = {
                        -1: DeliveryStatus.FAILED,
                        1: DeliveryStatus.SENT,
                        2: DeliveryStatus.DELIVERED,
                        3: DeliveryStatus.READ,
                        4: DeliveryStatus.READ,
                    }[ack]
                    event = DeliveryStatusReceived(
                        provider="waha",
                        provider_message_id=identifier,
                        status=status,
                        channel_id=self.secondary,
                        customer_address=customer,
                        metadata=metadata,
                        safe_error_code="provider_delivery_failed" if ack == -1 else None,
                    )
                else:
                    if self.identity_aliases.get(payload.get("from")) != self.secondary:
                        raise ValueError()
                    event = HumanMessageObserved(
                        provider="waha",
                        provider_message_id=identifier,
                        channel_id=self.secondary,
                        customer_address=customer,
                        metadata=metadata,
                        body=payload.get("body")
                        if (
                            payload.get("hasMedia") is False
                            and isinstance(payload.get("body"), str)
                            and payload["body"].strip()
                        )
                        else None,
                    )
                return WahaObservation(ProviderWebhookEventBatch((event,)), participant=customer)
            if raw.get("event") != "message":
                return WahaObservation(empty)
            if self.identity_aliases.get(raw.get("me", {}).get("id")) != self.secondary:
                raise ValueError()
            raw_sender = payload.get("from")
            sender = self.identity_aliases.get(raw_sender, raw_sender if self.all_direct else None)
            if (
                payload.get("fromMe") is not False
                or not self.accepts_sender(sender)
                or self.identity_aliases.get(payload.get("to")) != self.secondary
                or payload.get("participant")
                or payload.get("hasMedia") is not False
            ):
                return WahaObservation(empty)
            # WEBJS uses chat in _data.type. Its public body alone could be a media caption.
            data = payload.get("_data")
            if not isinstance(data, dict) or data.get("type") != "chat":
                return WahaObservation(empty)
            body = payload["body"]
            message_id = payload["id"]
            event_id = raw["id"]
            occurred = payload["timestamp"]
            if (
                not isinstance(body, str)
                or not body.strip()
                or len(body.encode()) > 4096
                or not isinstance(message_id, str)
                or not re.fullmatch(
                    r"false_" + re.escape(raw_sender) + r"_[A-Za-z0-9_-]{1,128}", message_id
                )
                or not isinstance(event_id, str)
                or not re.fullmatch(r"evt_[a-zA-Z0-9_-]{1,128}", event_id)
                or type(occurred) is not int
                or abs(self.clock() - occurred) > 300
            ):
                raise ValueError()
            message = InboundMessageReceived(
                provider="waha",
                provider_message_id=message_id.replace(
                    "false_" + raw_sender + "_", "false_" + sender + "_", 1
                ),
                customer_address=sender,
                recipient_address=self.secondary,
                body=body,
                metadata=ProviderEventMetadata(
                    event_id=event_id,
                    origin=EventOrigin.CUSTOMER,
                    occurred_at=datetime.fromtimestamp(timestamp / 1000, UTC),
                    message_occurred_at=datetime.fromtimestamp(occurred, UTC),
                    message_aliases=(MessageReference("waha-wire", message_id),),
                ),
            )
            return WahaObservation(
                ProviderWebhookEventBatch((message,)),
                participant=sender,
                opt_out=is_waha_opt_out(body),
            )
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            raise InvalidWebhookPayload("waha_invalid_envelope") from None


class WahaIdentityError(ValueError):
    """Sanitized read-only verification failure; never a submission outcome."""


class WahaAPI:
    """Private HTTP API; never logs response bodies, session credentials or QR."""

    def __init__(self, *, base_url, api_key, session="default", client=None):
        parsed = urlparse(base_url)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost", "waha"}
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or session != "default"
            or len(api_key) < 32
        ):
            raise ValueError("waha_requires_private_endpoint")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.session = session
        self.client = client

    def _request(self, method, path, *, payload=None, content=None, timeout=5):
        with (
            httpx.Client(trust_env=False) if self.client is None else nullcontext(self.client) as c
        ):
            return c.request(
                method,
                self.base_url + path,
                json=payload,
                content=content,
                headers={
                    "X-Api-Key": self.api_key,
                    **({"Content-Type": "application/json"} if content is not None else {}),
                },
                timeout=timeout,
                follow_redirects=False,
            )

    def request(self, method, path, *, payload=None, content=None, timeout=5):
        try:
            return self._request(method, path, payload=payload, content=content, timeout=timeout)
        except httpx.HTTPError:
            raise OutboundOutcomeUnknown("waha_transport_unknown") from None

    def session_info(self):
        response = self.request("GET", f"/api/sessions/{self.session}")
        if response.status_code != 200:
            raise OutboundPermanentError("waha_session_unavailable")
        try:
            value = response.json()
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except ValueError:
            raise OutboundPermanentError("waha_session_invalid") from None

    def identities_for(self, phone):
        canonical = phone_chat(phone)
        try:
            response = self._request(
                "GET",
                f"/api/contacts/check-exists?phone={phone[1:]}&session={self.session}",
                timeout=WAHA_CONTACT_TIMEOUT_SECONDS,
            )
        except httpx.TimeoutException:
            raise WahaIdentityError("waha_contact_timeout") from None
        except httpx.HTTPError:
            raise WahaIdentityError("waha_contact_transport_failed") from None
        if response.status_code != 200:
            raise WahaIdentityError("waha_contact_http_unexpected")
        try:
            data = response.json()
            if data.get("numberExists") is not True:
                raise ValueError()
            aliases = {canonical, data["chatId"]}
            if data.get("pn"):
                aliases.add(data["pn"])
            if not all(
                isinstance(a, str) and re.fullmatch(r"[0-9]{1,20}@(c\.us|lid)", a) for a in aliases
            ):
                raise ValueError()
            return aliases
        except (ValueError, TypeError, KeyError, AttributeError):
            raise WahaIdentityError("waha_contact_identity_unverified") from None


class WahaTextSender(OutboundMessageSender):
    """Transport seam. Runtime store must authorize first; never retries a POST."""

    def __init__(self, *, api, secondary, participants, authorize_http):
        self.api = api
        self.secondary = phone_chat(secondary)
        self.participants = frozenset(phone_chat(p) for p in participants)
        self.authorize_http = authorize_http

    def send(self, message: OutboundMessage, *, timeout_seconds: float) -> ProviderAcceptance:
        if (
            message.sender_address != self.secondary
            or message.recipient_address not in self.participants
            or not message.body.strip()
            or not message.submission_key
            or not self.authorize_http(message)
        ):
            raise OutboundPermanentError("waha_egress_not_authorized")
        info = self.api.session_info()
        if info.get("status") != "WORKING" or (info.get("me") or {}).get("id") != self.secondary:
            raise OutboundPermanentError("waha_session_not_bound")
        response = self.api.request(
            "POST",
            "/api/sendText",
            payload={
                "session": self.api.session,
                "chatId": message.recipient_address,
                "text": message.body,
                "linkPreview": False,
            },
            timeout=timeout_seconds,
        )
        # Even an HTTP error may follow submission; WAHA has no proven idempotent retry.
        if response.status_code not in {200, 201}:
            raise OutboundOutcomeUnknown("waha_submission_unknown")
        try:
            raw = response.json()
            message_id = raw["id"]
            if (
                raw.get("fromMe") is not True
                or raw.get("to") != message.recipient_address
                or not isinstance(message_id, str)
                or not message_id.startswith("true_" + message.recipient_address + "_")
            ):
                raise ValueError()
            return ProviderAcceptance(message_id)
        except (ValueError, TypeError, KeyError, AttributeError):
            raise OutboundOutcomeUnknown("waha_acceptance_invalid") from None
