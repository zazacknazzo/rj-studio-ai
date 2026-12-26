"""Opt-in, operator-driven Responses access for a single isolated Mac company."""

import json
from datetime import UTC, datetime

import httpx

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.providers.openai import OpenAIReplyGenerator
from rj_studio_ai.providers.openai_contract import response_request
from rj_studio_ai.waha_monthly_budget import (
    MODEL,
    PRICE_VALID_UNTIL,
    microbrl,
    reservation_cost,
)

# The existing PG counter includes failed attempts. Never reset it on restart.
CAP_MICROBRL = 1_000_000
MAX_INPUT = 32768
MAX_OUTPUT = 1024
RESERVE_MICROBRL = microbrl(reservation_cost(MAX_INPUT, MAX_OUTPUT))
MAX_ATTEMPTS = CAP_MICROBRL // RESERVE_MICROBRL


class InteractiveAccess:
    def __init__(self, company, operator, key_reader, *, limit_brl=1, expires_at=None):
        # Local composition only. Changing the ceiling never clears earlier reservations.
        if type(limit_brl) is not int or not 1 <= limit_brl <= 10:
            raise ValueError("private_limit")
        self.limit_brl = limit_brl
        self.max_attempts = limit_brl * 1_000_000 // RESERVE_MICROBRL
        self.company = company
        self.operator = operator
        self.key_reader = key_reader
        self.expires_at = expires_at
        self._session = None
        self.pending = set()

    @property
    def valid(self):
        return self.expires_at is None or datetime.now(UTC) < self.expires_at

    @property
    def session(self):
        return self._session if self.valid else None

    def remaining(self, store):
        if not self.valid:
            return 0
        with store._connect() as db:
            free = db.execute("SELECT simulated FROM private_usage").fetchone()[0]
        return max(0, min(store.settings.limit, self.max_attempts + free) - store.used)

    def check_admission(self, store, member, session, operation, confirmed):
        # A failed or repeated request must never consume another turn's permission.
        if (
            store.channel != "simulation-" + self.company
            or operation in self.pending
            or member["email"] != self.operator
            or member["company"] != self.company
            or member["role"] != "operator"
            or self.remaining(store) < (2 if "catalog" in store.profile.snapshot() else 1)
            or not store.available()
            or (session != self.session and not confirmed)
        ):
            raise ValueError("interactive_authorization_required")

    def admit(self, session, operation):
        self._session = session
        self.pending.add(operation)

    def can_generate(self, store, message):
        # A lease picked up after restart has no authorized session. It cannot
        # consume an offer, even before the first provider call.
        return (
            message.provider_message_id in self.pending
            and store.channel == "simulation-" + self.company
            and store.available()
            and self.remaining(store) >= 2
            and datetime.now(UTC).timestamp() * 1000 < PRICE_VALID_UNTIL
        )

    def generator(self, store):
        access = self

        class Authorized:
            def is_configured(self):
                return True

            def infer_turn(self, message, purpose, wire, remaining_budget):
                with store.journal.lock:
                    if len(json.dumps(wire, ensure_ascii=False).encode()) + 1024 > MAX_INPUT:
                        raise GenerationFailure("interactive_context_limit")
                    if remaining_budget < 1:
                        from rj_studio_ai.generation import GenerationTimeout

                        raise GenerationTimeout("deadline_before_call")
                    if (
                        message.provider_message_id not in access.pending
                        or store.channel != "simulation-" + access.company
                        or not store.available()
                        or wire["max_output_tokens"] > MAX_OUTPUT
                        or datetime.now(UTC).timestamp() * 1000 >= PRICE_VALID_UNTIL
                        or access.remaining(store)
                        < (2 if purpose in {"generation", "correction"} else 1)
                    ):
                        raise GenerationFailure("budget")
                    try:
                        adapter = OpenAIReplyGenerator(api_key=access.key_reader())
                        store.reserve()
                    except (OSError, ValueError, httpx.HTTPError):
                        raise GenerationFailure("interactive_unavailable") from None
                return adapter.infer(wire, remaining_budget)

            def generate(self, message, *, context, remaining_budget):
                with store.journal.lock:
                    identity = message.provider_message_id
                    if (
                        identity not in access.pending
                        or not access.remaining(store)
                        or store.channel != "simulation-" + access.company
                        or not store.available()
                        or context.knowledge_version != store.profile.version
                        or datetime.now(UTC).timestamp() * 1000 >= PRICE_VALID_UNTIL
                    ):
                        raise GenerationFailure("interactive_authorization_required")
                    access.pending.remove(identity)
                    wire = response_request(
                        message,
                        context,
                        model=MODEL,
                        reasoning_effort="low",
                        max_output_tokens=MAX_OUTPUT,
                        optimize_native=True,
                    )
                    if len(json.dumps(wire, ensure_ascii=False).encode()) + 1024 > MAX_INPUT:
                        raise GenerationFailure("interactive_context_limit")
                    try:
                        adapter = OpenAIReplyGenerator(api_key=access.key_reader())
                        store.reserve()
                    except (OSError, ValueError, httpx.HTTPError):
                        raise GenerationFailure("interactive_unavailable") from None
                    return adapter.generate(
                        message, context=context, remaining_budget=remaining_budget
                    )

        return Authorized()
