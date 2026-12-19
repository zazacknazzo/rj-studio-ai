from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import replace
from math import isfinite
from time import monotonic, sleep

from rj_studio_ai.appointment_intake import (
    AppointmentIntakeUpdate,
    apply_cancellation_recovery_policy,
    appointment_change_requested,
    intake_handoff_reason,
    intake_question,
    plan_appointment_intake,
    reconcile_agentic_intake,
)
from rj_studio_ai.conversation_context import (
    ConversationContext,
    ConversationContextBuilder,
    ConversationContextTooLarge,
    ConversationForgotten,
)
from rj_studio_ai.deadline import ExecutionDeadline
from rj_studio_ai.domain import AIReply, InboundMessage
from rj_studio_ai.generation import (
    GenerationFailure,
    GenerationMetric,
    ReplyGenerator,
    TransientGenerationError,
)
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.handoff import HandoffReason, handoff_confirmation, safe_handoff_reason
from rj_studio_ai.livia_persona import LiviaPersona, PersonaValidationError
from rj_studio_ai.llm_decision import (
    FactReplyPart,
    Intent,
    PhraseReplyPart,
    ReplyPhrase,
    uses_agentic_surface,
)
from rj_studio_ai.persistence import (
    DeliveryState,
    GenerationClaimResult,
    GenerationState,
    SqliteConversationStore,
)
from rj_studio_ai.rhythm import validated_bubbles


class RetryableWebhookError(RuntimeError):
    """The provider should retry because no safe acknowledgement is ready."""


class MessageResponder:
    def __init__(
        self,
        *,
        store: SqliteConversationStore,
        generator: ReplyGenerator,
        safe_failure_reply: str,
        context_builder: ConversationContextBuilder | None = None,
        sleeper: Callable[[float], None] = sleep,
        ordering_poll_seconds: float = 0.05,
        maximum_ordering_wait_seconds: float = 1.0,
        retry_backoff_seconds: float = 0.1,
        minimum_generation_budget_seconds: float = 0.1,
        completion_delivery_state: DeliveryState = DeliveryState.UNKNOWN,
        on_finalized: Callable | None = None,
        transient_failure_reply: str | None = None,
        processing_total_seconds: float = ExecutionDeadline.DEFAULT_TOTAL_SECONDS,
    ) -> None:
        if not safe_failure_reply.strip():
            raise ValueError("Safe failure reply must not be empty")
        self._store = store
        self._generator = generator
        self._safe_failure_reply = safe_failure_reply
        self._context_builder = context_builder
        self._sleeper = sleeper
        self._ordering_poll_seconds = ordering_poll_seconds
        self._maximum_ordering_wait_seconds = maximum_ordering_wait_seconds
        self._retry_backoff_seconds = retry_backoff_seconds
        self._minimum_generation_budget_seconds = minimum_generation_budget_seconds
        if completion_delivery_state not in {
            DeliveryState.PENDING,
            DeliveryState.UNKNOWN,
            DeliveryState.ACCEPTED_LEGACY,
        }:
            raise ValueError("Invalid initial Outbound Delivery state")
        self._completion_delivery_state = completion_delivery_state
        self._on_finalized = on_finalized
        if transient_failure_reply is not None and not transient_failure_reply.strip():
            raise ValueError("Transient failure reply must not be empty")
        if (
            type(processing_total_seconds) not in {int, float}
            or not isfinite(processing_total_seconds)
            or processing_total_seconds <= ExecutionDeadline.DEFAULT_FINALIZATION_MARGIN_SECONDS
        ):
            raise ValueError("Processing budget must leave time for finalization")
        self._transient_failure_reply = transient_failure_reply
        self._processing_total_seconds = processing_total_seconds

    def handle(
        self,
        message: InboundMessage,
        *,
        deadline: ExecutionDeadline,
    ) -> AIReply | None:
        lifecycle = self._store.admit_generation(
            message,
            lock_timeout=deadline.work_budget(),
        )
        if lifecycle.state is GenerationState.SUPPRESSED:
            return None
        terminal_reply = self._terminal_reply(lifecycle)
        if terminal_reply is not None:
            return terminal_reply
        canonical_message = replace(message, body=lifecycle.inbound_body)

        ordering_wait_started_with: float | None = None
        while True:
            if lifecycle.state is GenerationState.SUPPRESSED:
                return None

            if lifecycle.state is GenerationState.RETRYABLE and lifecycle.attempt_count >= 2:
                lifecycle = self._claim_exhausted_finalization(lifecycle, deadline)
                terminal_reply = self._terminal_reply(lifecycle)
                if terminal_reply is not None:
                    return terminal_reply
                if lifecycle.acquired:
                    return self._complete_failure(lifecycle, canonical_message, deadline)
            elif not lifecycle.acquired:
                self._require_generation_budget(deadline)
                lifecycle = self._store.claim_generation(
                    canonical_message,
                    lock_timeout=self._claim_lock_timeout(deadline),
                )

            terminal_reply = self._terminal_reply(lifecycle)
            if terminal_reply is not None:
                return terminal_reply

            if lifecycle.acquired:
                return self._generate_and_complete(canonical_message, lifecycle, deadline)

            if lifecycle.blocked_by_predecessor or lifecycle.state is GenerationState.PROCESSING:
                if ordering_wait_started_with is None:
                    ordering_wait_started_with = deadline.remaining_budget()
                self._wait_once(deadline, ordering_wait_started_with)
                continue

            if lifecycle.state is GenerationState.RETRYABLE and lifecycle.attempt_count >= 2:
                continue

            raise RetryableWebhookError("Generation claim is not currently available")

    def process_persisted(
        self,
        message: InboundMessage,
        *,
        monotonic_clock: Callable[[], float] = monotonic,
        preclaimed: GenerationClaimResult | None = None,
        execution_deadline: ExecutionDeadline | None = None,
    ) -> AIReply | None:
        """Process already-durable work once, without waiting for a predecessor."""
        lifecycle = preclaimed or self._store.claim_generation(message)
        if lifecycle.state in {GenerationState.COMPLETED, GenerationState.SUPPRESSED}:
            return None
        if lifecycle.blocked_by_predecessor:
            return None
        canonical_message = replace(message, body=lifecycle.inbound_body)
        deadline = execution_deadline or ExecutionDeadline.start(
            clock=monotonic_clock, total_seconds=self._processing_total_seconds
        )
        if lifecycle.state is GenerationState.RETRYABLE and lifecycle.attempt_count >= 2:
            lifecycle = self._claim_exhausted_finalization(lifecycle, deadline)
            if lifecycle.acquired:
                return self._complete_failure(lifecycle, canonical_message, deadline)
            return None
        if not lifecycle.acquired:
            return None
        return self._generate_and_complete(
            canonical_message, lifecycle, deadline, safe_permanent_failure=True
        )

    def _generate_and_complete(
        self,
        message: InboundMessage,
        claim: GenerationClaimResult,
        deadline: ExecutionDeadline,
        safe_permanent_failure: bool = False,
    ) -> AIReply | None:
        if claim.owner_token is None:
            raise RetryableWebhookError("Generation claim owner is unavailable")
        if deadline.work_budget() < self._minimum_generation_budget_seconds:
            released = self._store.mark_generation_retryable(
                inbound_message_id=claim.inbound_message_id,
                owner_token=claim.owner_token,
                lock_timeout=deadline.remaining_budget(),
            )
            if not released:
                raise RetryableWebhookError(
                    "Generation claim with exhausted budget could not be released"
                )
            raise RetryableWebhookError("No useful generation budget remains")
        try:
            context = self._build_context(claim, message, deadline)
        except ConversationForgotten:
            # The pause already suppressed the claim. Do not generate a fallback.
            return None
        except ConversationContextTooLarge:
            return self._complete_failure(claim, message, deadline)
        if not self._store.generation_channel_is_available(
            inbound_message_id=claim.inbound_message_id, lock_timeout=deadline.remaining_budget()
        ):
            raise RetryableWebhookError("Channel is unavailable for generation")
        try:
            memory = getattr(self._store, "relationship_memory", None)
            guard = (
                memory.generation(claim.inbound_message_id, deadline.work_budget())
                if memory is not None
                else nullcontext(True)
            )
            with guard as current:
                if not current:
                    return None
                generated = self._generator.generate(
                    message,
                    context=context,
                    remaining_budget=deadline.work_budget(),
                )
            handoff_reason = None
            intake_update = None
            if generated.trusted_reply is not None:
                reply_body = generated.trusted_reply.body
            else:
                proposal = generated.decision
                native = context.response_mode == "llm"
                if native:
                    proposal = proposal.model_copy(update={"surface": "agentic"})
                agentic = uses_agentic_surface(proposal)
                intake_update = (
                    None
                    if native
                    else plan_appointment_intake(
                        proposal,
                        customer_message=message.body,
                        prior=context.appointment_intake,
                    )
                )
                proposal = apply_cancellation_recovery_policy(proposal, intake_update)
                if (
                    not native
                    and intake_update is None
                    and appointment_change_requested(message.body)
                ):
                    proposal = proposal.model_copy(
                        update={
                            "handoff": True,
                            "handoff_reason": HandoffReason.APPOINTMENT_CHANGE.value,
                            "intents": tuple(
                                dict.fromkeys((*proposal.intents, Intent.APPOINTMENT_CHANGE))
                            ),
                        }
                    )
                if intake_update is not None and not proposal.reply_parts:
                    # An intake question has its own trusted surface. All factual
                    # and handoff validation still runs through Ticket 09 below.
                    proposal = proposal.model_copy(
                        update={
                            "reply_parts": (
                                PhraseReplyPart(kind="phrase", phrase=ReplyPhrase.HELP),
                            )
                        }
                    )
                finalized = finalize_reply(
                    proposal,
                    customer_message=message.body,
                    context=context,
                    appointment_intake=intake_update,
                )
                if intake_update is not None and agentic:
                    intake_update = reconcile_agentic_intake(
                        intake_update, finalized, prior=context.appointment_intake
                    )
                reply_body = finalized.reply_text
                if intake_update is not None and not finalized.handoff:
                    handoff_reason = intake_handoff_reason(intake_update)
                    if handoff_reason is None and not agentic:
                        has_rendered_facts = bool(finalized.critical_claims) or any(
                            isinstance(part, FactReplyPart) for part in finalized.reply_parts
                        )
                        question = intake_question(
                            intake_update, "" if has_rendered_facts else message.body
                        )
                        reply_body = (
                            finalized.reply_text + " " + question
                            if has_rendered_facts
                            else question
                        )
                    elif handoff_reason is not None:
                        reply_body = handoff_confirmation(handoff_reason, message.body)
                if finalized.handoff:
                    handoff_reason = safe_handoff_reason(finalized.handoff_reason or "")
                    reply_body = handoff_confirmation(handoff_reason, message.body)
                if intake_update is not None:
                    try:
                        validator = (
                            LiviaPersona().validate_agentic_reply
                            if agentic
                            else LiviaPersona().validate_reply
                        )
                        validator(message.body, reply_body)
                    except PersonaValidationError:
                        handoff_reason = HandoffReason.UNSAFE_SURFACE
                        reply_body = handoff_confirmation(handoff_reason, message.body)
                    if handoff_reason is not None and intake_update.awaiting_field is not None:
                        # Only committed clarification replies consume the budget.
                        intake_update = replace(
                            intake_update,
                            clarification_count=intake_update.clarification_count - 1,
                            awaiting_field=None,
                        )
            if not isinstance(reply_body, str) or not reply_body.strip():
                raise TransientGenerationError("invalid_generation_result", generated.metric)
            if deadline.work_budget() <= 0.0:
                raise TransientGenerationError("generation_deadline", generated.metric)
            self._record_metric(claim, generated.metric, deadline)
        except TransientGenerationError as error:
            self._record_metric(claim, error.metric, deadline)
            return self._handle_generation_failure(
                message, claim, deadline, error, safe_permanent_failure=safe_permanent_failure
            )
        except GenerationFailure as error:
            self._record_metric(claim, error.metric, deadline)
            if safe_permanent_failure:
                return self._complete_failure(claim, message, deadline)
            self._release_for_retryable_failure(claim, deadline)
            raise RetryableWebhookError("Generation provider is unavailable") from error

        if (
            context.commercial
            and generated.trusted_reply is None
            and handoff_reason is None
            and intake_update is None
            and getattr(finalized, "silent", False)
        ):
            if not self._store.finish_reaction(
                claim.inbound_message_id, claim.owner_token, deadline.remaining_budget()
            ):
                raise RetryableWebhookError("Reaction completion lost ownership")
            if self._on_finalized is not None:
                self._on_finalized(claim.inbound_message_id, context, finalized, None)
            return None

        bubbles = ()
        if (
            context.commercial
            and generated.trusted_reply is None
            and handoff_reason is None
            and intake_update is None
            and getattr(self._store, "batching_provider", None) == "synthetic"
            and getattr(self._store, "_plans_installed", False)
        ):
            bubbles = validated_bubbles(finalized, context=context, message=message.body)
        result = self._complete_owned_reply(
            claim,
            reply_body,
            segments=bubbles,
            plan_version=context.knowledge_version,
            deadline=deadline,
            handoff_reason=handoff_reason,
            appointment_intake=intake_update,
        )
        if self._on_finalized is not None:
            self._on_finalized(
                claim.inbound_message_id,
                context,
                None if generated.trusted_reply is not None else finalized,
                handoff_reason,
            )
        return result

    def _build_context(
        self,
        claim: GenerationClaimResult,
        message: InboundMessage,
        deadline: ExecutionDeadline,
    ) -> ConversationContext:
        if self._context_builder is None:
            return ConversationContext(
                history=(),
                knowledge=(),
                appointment_intake=self._store.get_appointment_intake(
                    inbound_message_id=claim.inbound_message_id,
                    lock_timeout=deadline.work_budget(),
                ),
            )
        return self._context_builder.build(
            inbound_message_id=claim.inbound_message_id,
            current_body=message.body,
            lock_timeout=deadline.work_budget(),
        )

    def _complete_failure(
        self,
        claim: GenerationClaimResult,
        message: InboundMessage,
        deadline: ExecutionDeadline,
        *,
        transient: bool = False,
    ) -> AIReply:
        required_reason = LiviaPersona().required_handoff_reason(message.body)
        if transient and self._transient_failure_reply is not None and required_reason is None:
            return self._complete_owned_reply(claim, self._transient_failure_reply, deadline)
        reason = (
            safe_handoff_reason(required_reason)
            if required_reason is not None
            else HandoffReason.GENERATION_UNAVAILABLE
        )
        return self._complete_owned_reply(
            claim,
            handoff_confirmation(reason, message.body),
            deadline,
            handoff_reason=reason,
        )

    def _record_metric(
        self,
        claim: GenerationClaimResult,
        metric: GenerationMetric | None,
        deadline: ExecutionDeadline,
    ) -> None:
        if metric is None:
            return
        self._store.record_generation_metric(
            inbound_message_id=claim.inbound_message_id,
            attempt_number=claim.attempt_count,
            metric=metric,
            lock_timeout=deadline.remaining_budget(),
        )

    def _release_for_retryable_failure(
        self,
        claim: GenerationClaimResult,
        deadline: ExecutionDeadline,
    ) -> None:
        if claim.owner_token is None:
            raise RetryableWebhookError("Generation claim owner is unavailable")
        released = self._store.mark_generation_retryable(
            inbound_message_id=claim.inbound_message_id,
            owner_token=claim.owner_token,
            lock_timeout=deadline.remaining_budget(),
        )
        if not released:
            raise RetryableWebhookError("Generation claim could not be released")

    def _handle_generation_failure(
        self,
        message: InboundMessage,
        claim: GenerationClaimResult,
        deadline: ExecutionDeadline,
        error: TransientGenerationError,
        *,
        safe_permanent_failure: bool = False,
    ) -> AIReply:
        if claim.owner_token is None:
            raise RetryableWebhookError("Generation claim owner is unavailable") from error
        if self._transient_failure_reply is not None and error.error_code in {
            "provider_timeout",
            "provider_connection",
            "provider_rate_limit",
            "provider_unavailable",
            "generation_deadline",
        }:
            # A consumed YCloud model identity cannot be retried. End this turn
            # once, without a permanent technical Human Handoff for future turns.
            return self._complete_failure(claim, message, deadline, transient=True)
        if claim.attempt_count >= 2:
            return self._complete_failure(claim, message, deadline)

        released = self._store.mark_generation_retryable(
            inbound_message_id=claim.inbound_message_id,
            owner_token=claim.owner_token,
            lock_timeout=deadline.remaining_budget(),
        )
        if not released:
            raise RetryableWebhookError("Generation claim could not be released") from error
        if (
            deadline.work_budget()
            < self._retry_backoff_seconds + self._minimum_generation_budget_seconds
        ):
            raise RetryableWebhookError("No budget remains for a generation retry") from error

        self._sleeper(self._retry_backoff_seconds)
        self._require_generation_budget(deadline)
        retry_claim = self._store.claim_generation(
            message,
            lock_timeout=self._claim_lock_timeout(deadline),
        )
        terminal_reply = self._terminal_reply(retry_claim)
        if terminal_reply is not None:
            return terminal_reply
        if retry_claim.acquired:
            return self._generate_and_complete(
                message,
                retry_claim,
                deadline,
                safe_permanent_failure=safe_permanent_failure,
            )
        raise RetryableWebhookError("Generation retry claim is not available") from error

    def _claim_exhausted_finalization(
        self,
        lifecycle: GenerationClaimResult,
        deadline: ExecutionDeadline,
    ) -> GenerationClaimResult:
        if deadline.remaining_budget() <= 0.0:
            raise RetryableWebhookError("No budget remains for safe finalization")
        return self._store.claim_exhausted_finalization(
            inbound_message_id=lifecycle.inbound_message_id,
            lock_timeout=deadline.remaining_budget(),
        )

    def _complete_owned_reply(
        self,
        claim: GenerationClaimResult,
        reply_body: str,
        deadline: ExecutionDeadline,
        *,
        handoff_reason: HandoffReason | None = None,
        appointment_intake: AppointmentIntakeUpdate | None = None,
        segments: tuple[str, ...] = (),
        plan_version: int | None = None,
    ) -> AIReply:
        if claim.owner_token is None:
            raise RetryableWebhookError("Generation claim owner is unavailable")
        completed = self._store.complete_generation(
            inbound_message_id=claim.inbound_message_id,
            owner_token=claim.owner_token,
            reply_body=reply_body,
            handoff_reason=handoff_reason,
            appointment_intake=appointment_intake,
            delivery_state=self._completion_delivery_state,
            **({"segments": segments, "plan_version": plan_version} if segments else {}),
            lock_timeout=deadline.remaining_budget(),
        )
        if not completed:
            raise RetryableWebhookError("Generation completion lost ownership")
        return AIReply(body=reply_body)

    def _wait_once(
        self,
        deadline: ExecutionDeadline,
        wait_started_with: float,
    ) -> None:
        wait_spent = wait_started_with - deadline.remaining_budget()
        wait_remaining = self._maximum_ordering_wait_seconds - wait_spent
        work_budget = deadline.work_budget()
        sleep_budget = work_budget - self._minimum_generation_budget_seconds
        duration = min(self._ordering_poll_seconds, wait_remaining, sleep_budget)
        if duration <= 0.0:
            raise RetryableWebhookError("Conversation predecessor is still active")
        self._sleeper(duration)

    def _require_generation_budget(self, deadline: ExecutionDeadline) -> None:
        if deadline.work_budget() < self._minimum_generation_budget_seconds:
            raise RetryableWebhookError("No useful generation budget remains")

    def _claim_lock_timeout(self, deadline: ExecutionDeadline) -> float:
        return max(
            0.0,
            deadline.work_budget() - self._minimum_generation_budget_seconds,
        )

    @staticmethod
    def _terminal_reply(lifecycle: GenerationClaimResult) -> AIReply | None:
        if lifecycle.state is not GenerationState.COMPLETED:
            return None
        if lifecycle.reply_body is None:
            raise RetryableWebhookError("Completed generation has no durable reply")
        return AIReply(body=lifecycle.reply_body)
