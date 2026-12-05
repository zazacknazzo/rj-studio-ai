"""YCloud composition of the existing durable processing, outbox and operator controls."""

import fcntl
import hashlib
import hmac
import json
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import time
from uuid import uuid4

import anyio
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import Field

from rj_studio_ai.application import MessageResponder
from rj_studio_ai.automation_operations import OperationConflict
from rj_studio_ai.conversation_context import ConversationContextLimits
from rj_studio_ai.delivery import OutboundDeliveryExecutor
from rj_studio_ai.domain import InboundMessageReceived
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.knowledge_versions import KnowledgeVersions, LiveKnowledge
from rj_studio_ai.operational_intelligence import (
    OperationalControlsMixin,
    VersionedContext,
    trace_recorder,
)
from rj_studio_ai.persistence import DeliveryState, PersistenceUnavailable, SqliteConversationStore
from rj_studio_ai.processing import ProcessingExecutor, ProcessingRunner
from rj_studio_ai.providers.base import (
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    OutboundOutcomeUnknown,
    ProviderWebhookRequest,
)
from rj_studio_ai.providers.waha import is_waha_opt_out
from rj_studio_ai.providers.ycloud import YCloudAdapter, YCloudAPI, YCloudSender, timestamp
from rj_studio_ai.waha_live import BudgetedOpenAI, WahaSettings
from rj_studio_ai.waha_safety import WahaConversationStore, WahaSafetyError, WahaSafetyJournal
from rj_studio_ai.whatsapp_policy import ConsentEvidence, InboundWindowEvidence, evaluate_free_form


class YCloudSettings(WahaSettings):
    ycloud_api_key: str = Field(default="", repr=False, exclude=True)
    ycloud_webhook_secret: str = Field(default="", repr=False, exclude=True)
    ycloud_phone: str = Field(default="", repr=False, exclude=True)
    ycloud_waba_id: str = Field(default="", repr=False, exclude=True)
    ycloud_participants: tuple[str, ...] = Field(default=(), repr=False, exclude=True)
    ycloud_state: Path = Path(".local/ycloud")
    ycloud_provider_root: Path = Path(".local")
    ycloud_authorized_at: datetime
    ycloud_authorized_until: datetime
    ycloud_witness_url: str = ""
    ycloud_witness_runtime_key: str = Field(default="", repr=False, exclude=True)
    ycloud_witness_operator_key: str = Field(default="", repr=False, exclude=True)


class YCloudWitness:
    """External monotonic, single-consumption gate. Never retries a mutation."""

    def __init__(self, settings):
        self.settings = settings
        if not settings.ycloud_witness_url.startswith("https://"):
            raise ValueError("ycloud_external_witness_required")

    def command(self, action, *, identity="", digest="", operator=False):
        key = (
            self.settings.ycloud_witness_operator_key
            if operator
            else self.settings.ycloud_witness_runtime_key
        )
        wire = json.dumps(
            {
                "action": action,
                "identity": identity,
                "digest": digest,
                "time": int(time()),
                "nonce": uuid4().hex,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        try:
            with httpx.Client(trust_env=False) as c:
                r = c.post(
                    self.settings.ycloud_witness_url,
                    content=wire,
                    timeout=5,
                    headers={
                        "Content-Type": "application/json",
                        "X-Livia-Role": "operator" if operator else "runtime",
                        "X-Livia-Signature": hmac.new(
                            key.encode(), wire, hashlib.sha256
                        ).hexdigest(),
                    },
                    follow_redirects=False,
                )
            if r.status_code != 200:
                raise ValueError()
            return r.json()
        except (httpx.HTTPError, ValueError):
            raise OutboundOutcomeUnknown("ycloud_witness_unavailable_or_consumed") from None

    def consume(self, identity, digest):
        self.command("consume", identity=identity, digest=digest)


class YCloudStore(OperationalControlsMixin, WahaConversationStore):
    """Reuse sealed SQLite plus the same claim/CAS/handoff gates used by Telnyx."""

    def __init__(self, path, *, journal, settings):
        super().__init__(path, journal=journal)
        self.settings = settings

    def active(self):
        return self.settings.ycloud_authorized_at <= datetime.now(
            UTC
        ) < self.settings.ycloud_authorized_until and self.journal.permits_generation("global")

    def list_pending_generations(self, **kwargs):
        if not self.active():
            return []
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT m.id,v.customer_address FROM messages m "
                "JOIN conversations v ON v.id=m.conversation_id WHERE m.provider='ycloud'"
            ).fetchall()
        eligible = {
            identity for identity, customer in rows if self.journal.permits_generation(customer)
        }
        return [
            c
            for c in super().list_pending_generations(**kwargs)
            if c.inbound_message_id in eligible
        ]

    def generation_channel_is_available(self, **kwargs):
        return self.active() and super().generation_channel_is_available(**kwargs)

    def claim_next_delivery(self, **kwargs):
        if kwargs.get("provider") != "ycloud" or not self.active():
            return None
        return super().claim_next_delivery(**kwargs)

    def eligible(self, message):
        now = datetime.now(UTC)
        s = self.settings
        if (
            not self.active()
            or message.sender_address != s.ycloud_phone
            or message.recipient_address not in s.ycloud_participants
            or not self.journal.permits_generation(message.recipient_address)
        ):
            return False
        # Reuse Ticket 10's provider-neutral WhatsApp policy. Event/source times
        # come from the authenticated canonical journal, never webhook arrival alone.
        with self._connect() as c:
            rows = c.execute(
                "SELECT message_occurred_at,occurred_at,received_at FROM inbound_event_receipts "
                "WHERE provider='ycloud' "
                "AND channel_id=? AND customer_address=? ORDER BY received_at DESC LIMIT 50",
                (s.ycloud_phone, message.recipient_address),
            ).fetchall()
        evidence = tuple(
            InboundWindowEvidence(*(timestamp(v) if v else None for v in r)) for r in rows
        )
        return evaluate_free_form(
            channel_id=s.ycloud_phone,
            customer_address=message.recipient_address,
            evidence=evidence,
            consent=ConsentEvidence(
                s.ycloud_phone,
                message.recipient_address,
                "owner-authorized-private-test-20261205",
                s.ycloud_authorized_at,
                s.ycloud_authorized_until,
            ),
            now=now,
        ).eligible

    def authorize_delivery_submission(self, **kwargs):
        message = kwargs.get("message")
        with self.journal.lock:
            if message is None or not self.eligible(message):
                return False
            with self._connect() as c:
                row = c.execute(
                    "SELECT provider FROM outbound_deliveries WHERE id=?", (kwargs["delivery_id"],)
                ).fetchone()
            if row != ("ycloud",):
                return False
            # Existing durable owner, lease, pause revision, ordering and handoff CAS.
            return SqliteConversationStore.authorize_delivery_submission(self, **kwargs)


class WitnessedGenerator:
    def __init__(self, generator, witness):
        self.generator, self.witness = generator, witness

    def is_configured(self):
        return self.generator.is_configured()

    def generate(self, message, **kwargs):
        try:
            # Reserve externally before model I/O; a consumed key never refreshes.
            identity = hashlib.sha256(
                (message.provider + ":" + message.provider_message_id).encode()
            ).hexdigest()
            self.witness.command("model", identity=identity, digest=identity)
        except OutboundOutcomeUnknown:
            raise GenerationFailure("ycloud_external_model_reservation_denied") from None
        return self.generator.generate(message, **kwargs)


def create_ycloud_app(settings=None, *, witness=None, generator=None, api=None):
    if settings is None:
        path = Path(os.environ["YCLOUD_RUNTIME_CONFIG"])
        if path.stat().st_mode & 0o077:
            raise ValueError("private_ycloud_configuration_required")
        settings = YCloudSettings(_env_file=None, **json.loads(path.read_text()))
    s = settings
    if len(s.waha_operator_token) < 32 or (api is None and not s.ycloud_api_key):
        raise ValueError("ycloud_private_credentials_required")
    if not (s.ycloud_provider_root / "b1/control/provider-retired").exists():
        raise ValueError("pause_and_retire_waha_before_ycloud")
    if (
        s.ycloud_authorized_at.utcoffset() is None
        or s.ycloud_authorized_until - s.ycloud_authorized_at > timedelta(hours=1)
        or s.ycloud_authorized_until <= s.ycloud_authorized_at
    ):
        raise ValueError("bounded_ycloud_authorization_required")
    s.ycloud_provider_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    lease = (s.ycloud_provider_root / "provider-egress.lock").open("a+")
    try:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lease.close()
        raise ValueError("another_provider_owns_egress") from None
    adapter = YCloudAdapter(
        secret=s.ycloud_webhook_secret,
        sender=s.ycloud_phone,
        waba_id=s.ycloud_waba_id,
        participants=s.ycloud_participants,
    )
    scope = {
        "provider": "ycloud",
        "sender": s.ycloud_phone,
        "participants": sorted(s.ycloud_participants),
        "authorized_at": s.ycloud_authorized_at.isoformat(),
        "authorized_until": s.ycloud_authorized_until.isoformat(),
    }
    journal = WahaSafetyJournal(
        s.ycloud_state / "control",
        s.ycloud_state / "witness/head.json",
        key=s.waha_journal_key,
        scope=scope,
    )
    store = YCloudStore(s.ycloud_state / "conversations.db", journal=journal, settings=s)
    store.initialize()  # sealed store boots paused; it never resumes from restored SQLite.
    witness = witness or YCloudWitness(s)
    api = api or YCloudAPI(s.ycloud_api_key)
    versions = KnowledgeVersions(s.salon_knowledge_versions_path, s.salon_knowledge_path)
    knowledge = LiveKnowledge(versions)
    context = VersionedContext(
        store=store,
        salon_knowledge=knowledge,
        limits=ConversationContextLimits(
            maximum_prior_messages=s.conversation_context_maximum_messages,
            history_token_budget=s.conversation_context_history_token_budget,
            total_input_token_budget=s.llm_input_token_budget,
            use_history_for_knowledge=True,
        ),
    )
    generator = generator or WitnessedGenerator(BudgetedOpenAI(s, journal), witness)
    responder = MessageResponder(
        store=store,
        generator=generator,
        safe_failure_reply="Vou chamar a equipe para te ajudar.",
        context_builder=context,
        completion_delivery_state=DeliveryState.PENDING,
        on_finalized=trace_recorder(versions, journal.scope),
    )
    sender = YCloudSender(api, eligible=store.eligible, witness=witness)
    outbound = OutboundDeliveryExecutor(
        store=store,
        sender=sender,
        provider="ycloud",
        request_timeout_seconds=5,
        poll_interval_seconds=0.25,
        concurrency=1,
        maximum_attempts=1,
    )
    processing = ProcessingExecutor(
        runner=ProcessingRunner(store, responder),
        poll_interval_seconds=0.25,
        concurrency=1,
        on_completion=outbound.wake,
    )

    @asynccontextmanager
    async def lifespan(app):
        processing.start()
        outbound.start()
        try:
            yield
        finally:
            journal.change("pause")
            processing.stop()
            outbound.stop()
            journal.close()
            lease.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store, app.state.journal = store, journal
    app.state.processing, app.state.outbound = processing, outbound
    app.state.sender, app.state.lease = sender, lease

    @app.middleware("http")
    async def private_ops(request, call_next):
        request_headers = request.scope["headers"]
        for name in (b"ycloud-signature", b"authorization", b"content-type", b"content-length"):
            if sum(k == name for k, _ in request_headers) > 1:
                return Response(status_code=400)
        if request.url.path != "/webhooks/ycloud" and not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + s.waha_operator_token
        ):
            return Response(status_code=401)
        return await call_next(request)

    @app.exception_handler(WahaSafetyError)
    @app.exception_handler(PersistenceUnavailable)
    async def unavailable(request, error):
        return Response(status_code=503)

    @app.get("/ready")
    def ready():
        journal.refresh()
        return {
            "provider": "YCloud",
            "ingress": True,
            "paused": not store.active(),
            "egress": store.active(),
            "calls_reserved": journal.calls,
            "token_reservation": journal.reserved_tokens,
            "cost_reservation_microusd": journal.reserved_microusd,
            "openai_configured": generator.is_configured(),
            "knowledge_version": versions.get()["id"],
            "scope": journal.scope,
            "test_expires_at": s.ycloud_authorized_until.isoformat(),
            "commercial_ready": False,
            "commercial_blockers": ["AUD-01", "AR-02"],
            "control_revision": journal.control_revision,
            "unresolved_model_call": journal.unresolved,
        }

    @app.post("/webhooks/ycloud")
    async def webhook(request: Request):
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return Response(status_code=415)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 262144:
                return Response(status_code=413)
        try:
            batch = adapter.receive(
                ProviderWebhookRequest(
                    "POST",
                    str(request.url),
                    dict(request.headers),
                    b"",
                    "application/json",
                    bytes(body),
                )
            )

            def persist():
                with journal.lock:
                    for event in batch.events:
                        if isinstance(event, InboundMessageReceived) and is_waha_opt_out(
                            event.body
                        ):
                            journal.change("revoke", participant=event.customer_address)
                    store.record_webhook_events(batch.events, require_message_provenance=True)
                    for event in batch.events:
                        if isinstance(event, InboundMessageReceived) and is_waha_opt_out(
                            event.body
                        ):
                            lifecycle = store.get_generation(
                                provider=event.provider,
                                provider_message_id=event.provider_message_id,
                            )
                            opaque = store.automation_identifier(lifecycle.inbound_message_id)
                            control = store.get_automation_state(opaque)
                            if not control["paused"]:
                                store.change_automation(
                                    opaque,
                                    "pause",
                                    uuid4().hex,
                                    control["revision"],
                                    "customer-opt-out",
                                )

            await anyio.to_thread.run_sync(persist)
            processing.wake()
            return Response(status_code=204)
        except InvalidWebhookSignature:
            return Response(status_code=403)
        except InvalidWebhookPayload:
            return Response(status_code=422)

    @app.post("/ops/{action}")
    def control(action: str):
        with journal.lock:
            if action in {"pause", "emergency"}:
                journal.change("pause")
                witness.command("pause", operator=True)
            elif action in {"activate", "resume"}:
                api.account(s.ycloud_phone, s.ycloud_waba_id)
                if not s.ycloud_authorized_at <= datetime.now(UTC) < s.ycloud_authorized_until:
                    raise HTTPException(409, "ycloud_test_expired")
                with store._connect() as c:
                    unresolved = c.execute(
                        "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                        "AND state IN ('sending','unknown','failed')"
                    ).fetchone()[0]
                if unresolved or journal.unresolved:
                    raise HTTPException(409, "unknown_delivery_requires_reconciliation")
                witness.command("activate", operator=True)
                journal.change("resume")
            elif action == "test":
                return api.account(s.ycloud_phone, s.ycloud_waba_id)
            else:
                raise HTTPException(404)
            return ready()

    @app.get("/ops/conversations/{opaque}")
    def conversation(opaque: str):
        return store.get_automation_state(opaque)

    @app.post("/ops/conversations/{opaque}/{action}")
    async def change_conversation(opaque: str, action: str, request: Request):
        data = await request.json()
        try:
            if action == "release-handoff":
                if data.get("confirmed") is not True:
                    raise HTTPException(409, "handoff_release_confirmation_required")
                return store.release_operational_handoff(
                    opaque, data.get("revision"), data.get("episode")
                )
            return store.change_automation(
                opaque,
                action,
                data["operation_id"],
                data.get("expected_revision", data.get("revision")),
                "local-console",
            )
        except (OperationConflict, KeyError):
            raise HTTPException(409, "conversation_revision_conflict") from None

    return app
