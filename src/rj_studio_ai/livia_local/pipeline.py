"""Wire-level doubles for the synthetic channel and Responses endpoint only."""

import json
import sqlite3
from datetime import UTC, datetime
from threading import Event, Thread
from typing import Literal
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.application import MessageResponder
from rj_studio_ai.conversation_context import ConversationContextLimits
from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.domain import (
    EventOrigin,
    HumanMessageObserved,
    InboundMessageReceived,
    ProviderEventMetadata,
)
from rj_studio_ai.livia_persona import institution
from rj_studio_ai.llm_decision import LLMDecision
from rj_studio_ai.operational_intelligence import VersionedContext
from rj_studio_ai.persistence import DeliveryState, PersistenceUnavailable
from rj_studio_ai.processing import ProcessingRunner
from rj_studio_ai.providers.base import ProviderAcceptance
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

CUSTOMER = "test-customer"
CHANNEL = "local-only"


class ResponsesDouble:
    last_request = None

    def client(self):
        return httpx.AsyncClient(transport=httpx.MockTransport(self.exchange), trust_env=False)

    def exchange(self, request):
        payload = self.last_request = json.loads(request.content)
        # Propose references, never render facts or decide whether to hand off.
        turns = payload["input"]
        current = turns[-1]["content"].casefold()
        hours = "id: local-hours\n" in payload["instructions"] and any(
            word in current for word in ("horário", "horario", "hora", "atendem", "abrem")
        )
        phrase = "help" if len(turns) == 1 else "detail_question"
        proposal = LLMDecision.model_validate(
            dict(
                surface="agentic",
                next_action="answer_only",
                intents=["hours" if hours else "other"],
                reply_text="Proposta sintética",
                uncertainty="low",
                critical_claims=[],
                handoff=False,
                handoff_reason=None,
                knowledge_refs=["local-hours"] if hours else [],
                reply_parts=[{"kind": "fact", "knowledge_ref": "local-hours"}]
                if hours
                else [{"kind": "phrase", "phrase": phrase}],
            )
        )
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "service_tier": "default",
                "model": payload["model"],
                "usage": {
                    "input_tokens": 100,
                    "output_tokens": 20,
                    "total_tokens": 120,
                    "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 0},
                },
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": proposal.model_dump_json()}],
                    }
                ],
            },
        )


class Capture:
    def send(self, message, *, timeout_seconds):
        if (message.sender_address, message.recipient_address) != (CHANNEL, CUSTOMER):
            raise ValueError("unexpected_local_destination")
        return ProviderAcceptance("capture-" + uuid4().hex)


class Pump:
    def __init__(
        self, store, *, model=None, sender=None, generator=None, responder_type=MessageResponder
    ):
        self.store = store
        self.stop = Event()
        self.thread = Thread(target=self.run, name="livia-local")
        self.model = model or ResponsesDouble()
        context = VersionedContext(
            store=store,
            salon_knowledge=store.profile,
            limits=ConversationContextLimits(
                maximum_prior_messages=60,
                history_token_budget=10000,
                total_input_token_budget=32768,
                use_history_for_knowledge=True,
            )
            if getattr(store, "native_conversation", False)
            else ConversationContextLimits(use_history_for_knowledge=True),
        )
        responder = responder_type(
            store=store,
            context_builder=context,
            generator=generator
            or OpenAIReplyGenerator(api_key="offline", client_factory=self.model.client),
            safe_failure_reply="Vou chamar a equipe para te ajudar.",
            completion_delivery_state=DeliveryState.PENDING,
        )
        self.processing = ProcessingRunner(store=store, responder=responder)
        self.delivery = OutboundDeliveryRunner(
            store=store,
            sender=sender or Capture(),
            timeout_seconds=2,
            provider=store.batching_provider,
        )

    def run(self):
        token = institution.set(self.store.profile.name)
        self.store.running = True
        try:
            while not self.stop.wait(0.25):
                if not self.store.delivery_enabled() or not self.store.has_work():
                    continue
                if self.store.available():
                    current = institution.set(self.store.profile.name)
                    try:
                        self.processing.run_once()
                    finally:
                        institution.reset(current)
                with self.store.journal.lock:
                    if self.store.delivery_enabled():
                        self.delivery.run_once()
        except (sqlite3.Error, PersistenceUnavailable):
            # Stop this executor. Never retry an ambiguous effect in a fresh loop.
            self.store.permit = None
        finally:
            self.store.running = False
            institution.reset(token)


class Command(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    operation: str = Field(pattern="^[a-f0-9]{32}$")
    action: Literal["customer", "take", "resolve", "release", "manual"]
    text: str | None = Field(default=None, min_length=1, max_length=1000)
    id: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    review: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    admission: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    confirmed: bool = False


def execute(store, command, source):
    # One process owns this private database. Hold the same lock as batching
    # from review through the core mutation, including the receipt check.
    with store.journal.lock:
        if (command.action in ("manual", "customer")) != bool(command.text):
            raise ValueError("invalid_message")
        with store._connect() as db:
            if db.execute(
                "SELECT 1 FROM inbound_event_receipts WHERE provider_message_id=? "
                "UNION ALL SELECT 1 FROM human_message_context WHERE provider_message_id=? "
                "UNION ALL SELECT 1 FROM automation_operation_receipts WHERE operation_id=? "
                "UNION ALL SELECT 1 FROM local_resolutions WHERE operation=?",
                (command.operation,) * 4,
            ).fetchone():
                raise ValueError("duplicate")
        if command.action == "customer":
            if command.admission != store.admission():
                raise ValueError("stale_admission")
            receive(store, command, source)
        else:
            control(store, command, source)
        return store.view()


def control(store, command, source):
    chat = store.reviewed_chat(command.id)
    if not chat or chat["review"] != command.review:
        raise ValueError("stale_review")
    if command.action == "manual" and chat["manual"]:
        metadata = ProviderEventMetadata(
            command.operation,
            EventOrigin.HUMAN_OPERATOR,
            datetime.now(UTC),
            message_occurred_at=source,
        )
        event = HumanMessageObserved(
            store.batching_provider,
            command.operation,
            store.channel,
            store.customer(command.id),
            metadata,
            body=command.text,
        )
        store.record_webhook_events((event,), require_message_provenance=True)
        return
    if chat["action"] != command.action:
        raise ValueError("invalid_transition")
    state = store.get_automation_state(command.id)
    if command.action == "resolve":
        # Reserve before release. A crash may consume the key, never certify success.
        with store._connect() as db:
            db.execute(
                "INSERT INTO local_resolutions VALUES (?,?)",
                (command.operation, state["handoff_episode"]),
            )
        store.release_operational_handoff(command.id, state["revision"], state["handoff_episode"])
        return
    if command.action == "release" and (not command.confirmed or not store.available()):
        raise ValueError("not_authorized")
    store.change_automation(
        command.id,
        "pause" if command.action == "take" else "resume",
        command.operation,
        state["revision"],
        store.operator,
    )


def receive(store, command, source):
    now = datetime.now(UTC)
    event = InboundMessageReceived(
        store.batching_provider,
        command.operation,
        store.customer(command.id),
        store.channel,
        command.text,
        metadata=ProviderEventMetadata(
            command.operation, EventOrigin.CUSTOMER, now, message_occurred_at=source
        ),
    )
    store.record_webhook_events(
        (event,), require_message_provenance=True, suppress_generation=not store.available()
    )
