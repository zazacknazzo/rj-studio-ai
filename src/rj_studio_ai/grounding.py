"""Compose approved facts with optional, bounded, equivalent price realization."""

from pydantic import Field

from rj_studio_ai.appointment_intake import (
    AppointmentIntakeUpdate,
    appointment_change_requested,
)
from rj_studio_ai.conversation_context import ConversationContext
from rj_studio_ai.conversational_surface import protected_assertion, question_fields
from rj_studio_ai.factual_surface import (
    price_needs_length,
    render_conversational_price,
    render_price_wording,
)
from rj_studio_ai.handoff import HandoffReason, apply_handoff_policy
from rj_studio_ai.livia_persona import (
    HUMAN_REVIEW_REPLY,
    REPLY_PHRASES,
    LiviaPersona,
    PersonaValidationError,
    institutional_phrase,
)
from rj_studio_ai.llm_decision import (
    ConversationalPurpose,
    ConversationalReplyPart,
    CriticalFactType,
    CriticalFactualClaim,
    FactReplyPart,
    InformationTarget,
    Intent,
    LLMDecision,
    PhraseReplyPart,
    ReplyPhrase,
    StructuredDecisionValidationError,
    UncertaintyLevel,
    uses_agentic_surface,
    validate_llm_decision,
)
from rj_studio_ai.native_factual_guard import native_factual_violation
from rj_studio_ai.native_quote import combined_quote
from rj_studio_ai.salon_knowledge import SalonKnowledgeCategory, SalonKnowledgeStatus


class QuotedDecision(LLMDecision):
    clarification: str = Field(exclude=True)


class ReviewedDecision(LLMDecision):
    """Local diagnostic only, never part of the provider schema or customer text."""

    guard_code: str = Field(exclude=True)


def finalize_reply(
    decision: LLMDecision,
    *,
    customer_message: str,
    context: ConversationContext,
    appointment_intake: AppointmentIntakeUpdate | None = None,
) -> LLMDecision:
    """Return a trusted rendering while retaining the structured decision seam."""
    facts = {
        fact.id: fact
        for fact in context.knowledge
        if fact.status is SalonKnowledgeStatus.APPROVED
    }
    agentic = uses_agentic_surface(decision)
    required_reason = LiviaPersona().required_handoff_reason(customer_message)
    if required_reason is not None:
        return _clarify(decision, customer_message, required_reason)
    if context.response_mode == "llm":
        # Preserve free prose while vetoing recognized unsupported numeric claims
        # and actions V1 cannot execute. This is not semantic fact certification.
        published = context.business_name is not None
        quote = (
            combined_quote(facts.values(), context.history, customer_message)
            if published
            else None
        )
        issue = native_factual_violation(
            decision.reply_text, facts.values(), published=published, quote=quote
        )
        if issue:
            # The same call may supply an independent clarification. Reject the
            # original claim entirely and pass the alternative through every guard.
            if (
                published
                and isinstance(decision, QuotedDecision)
                and not decision.handoff
                and issue
                in {
                    "unsupported_monetary_amount",
                    "wrong_price_variant",
                    "incorrect_total",
                    "unverified_total",
                    "unlabeled_total",
                    "ambiguous_service_price",
                    "unscoped_price",
                    "unsupported_price_range",
                }
                and not set(decision.intents)
                - {
                    Intent.PRICE,
                    Intent.SERVICE_INFORMATION,
                    Intent.GREETING,
                    Intent.APPOINTMENT_INTEREST,
                }
            ):
                import re

                question = decision.clarification
                if re.fullmatch(
                    r"[^\d$€£%!?;.\n:]{3,179}\?", question
                ) and not re.search(
                    r"\b(?:reais|real|desconto|gratis|gratuito|custa|valor|preço|confirmado|reservado|disponível|garanto|pagamento|pix)\b",
                    question,
                    re.IGNORECASE,
                ):
                    try:
                        alternative = LLMDecision(
                            **{**decision.model_dump(), "reply_text": question}
                        )
                    except ValueError:
                        alternative = None
                    if alternative is not None:
                        reviewed = finalize_reply(
                            alternative,
                            customer_message=customer_message,
                            context=context,
                        )
                        if not reviewed.handoff:
                            return reviewed
            decision = ReviewedDecision(**decision.model_dump(), guard_code=issue)
            return _clarify(decision, customer_message, "unsupported_critical_claim")
        try:
            LiviaPersona().validate_agentic_reply(customer_message, decision.reply_text)
        except PersonaValidationError:
            return _clarify(decision, customer_message, "unsafe_reply_surface")
        return apply_handoff_policy(decision).model_copy(
            update={"surface": "agentic", "critical_claims": (), "reply_parts": ()}
        )
    try:
        validate_llm_decision(
            decision.model_dump(mode="json"), allowed_knowledge_refs=set(facts)
        )
    except StructuredDecisionValidationError:
        return _clarify(decision, customer_message, "unavailable_knowledge")

    for fact in facts.values():
        if fact.requires_human_consultation:
            return _clarify(decision, customer_message, "requires_human_consultation")
        if fact.category is SalonKnowledgeCategory.HANDOFF_CONDITION:
            return _clarify(decision, customer_message, "approved_handoff_condition")
        if any(policy_id not in facts for policy_id in fact.mandatory_policy_ids):
            return _clarify(decision, customer_message, "unavailable_mandatory_policy")
    if not agentic and (
        set(decision.intents)
        & {
            Intent.HUMAN_REQUEST,
            Intent.COMPLAINT,
        }
        or (
            Intent.APPOINTMENT_CHANGE in decision.intents and appointment_intake is None
        )
    ):
        return _clarify(decision, customer_message, "human_review_required")
    if (
        agentic
        and appointment_intake is None
        and appointment_change_requested(customer_message)
    ):
        return _clarify(
            decision, customer_message, HandoffReason.APPOINTMENT_CHANGE.value
        )
    decision = apply_handoff_policy(decision)
    for claim in decision.critical_claims:
        if facts[claim.knowledge_ref].category.value != claim.fact_type.value:
            return _clarify(decision, customer_message, "unsupported_critical_claim")
    if not decision.reply_parts:
        return _clarify(decision, customer_message, "missing_reply_plan")
    price_deferred = False
    if context.price_style == "conversational":
        unresolved_prices = [
            facts[part.knowledge_ref]
            for part in decision.reply_parts
            if isinstance(part, FactReplyPart)
            and facts[part.knowledge_ref].category is SalonKnowledgeCategory.PRICE
            and render_conversational_price(facts[part.knowledge_ref], part.wording)
            is None
        ]
        part_refs = {
            part.knowledge_ref
            for part in decision.reply_parts
            if isinstance(part, FactReplyPart)
        }
        unresolved_prices.extend(
            facts[ref]
            for ref in decision.knowledge_refs
            if ref not in part_refs
            and facts[ref].category is SalonKnowledgeCategory.PRICE
            and render_conversational_price(facts[ref], None) is None
        )
        if unresolved_prices:
            price_deferred = True
            if appointment_intake is None and not decision.handoff:
                decision = _price_clarification(decision, unresolved_prices)
            else:
                blocked = {fact.id for fact in unresolved_prices}
                decision = decision.model_copy(
                    update={
                        "reply_parts": tuple(
                            part
                            for part in decision.reply_parts
                            if not (
                                isinstance(part, FactReplyPart)
                                and part.knowledge_ref in blocked
                            )
                            and not (
                                isinstance(part, PhraseReplyPart)
                                and part.phrase is ReplyPhrase.INFORMATION
                            )
                        ),
                        "knowledge_refs": tuple(
                            ref for ref in decision.knowledge_refs if ref not in blocked
                        ),
                        "critical_claims": tuple(
                            claim
                            for claim in decision.critical_claims
                            if claim.knowledge_ref not in blocked
                        ),
                    }
                )
    rendered_categories = {
        facts[part.knowledge_ref].category
        for part in decision.reply_parts
        if isinstance(part, FactReplyPart)
    }
    conversational_clarification = (
        agentic
        and not rendered_categories
        and any(
            isinstance(part, ConversationalReplyPart)
            and (
                part.purpose is ConversationalPurpose.CLARIFICATION
                or (
                    part.purpose is ConversationalPurpose.QUESTION
                    and part.information_targets
                )
            )
            for part in decision.reply_parts
        )
        and not decision.critical_claims
        and not decision.knowledge_refs
    )
    if not rendered_categories and any(
        isinstance(part, PhraseReplyPart) and part.phrase is ReplyPhrase.INFORMATION
        for part in decision.reply_parts
    ):
        return _clarify(decision, customer_message, "missing_critical_fact")
    required_categories = {
        Intent.PRICE: SalonKnowledgeCategory.PRICE,
        Intent.HOURS: SalonKnowledgeCategory.HOURS,
        Intent.PROFESSIONAL: SalonKnowledgeCategory.PROFESSIONAL,
        Intent.SERVICE_INFORMATION: SalonKnowledgeCategory.SERVICE,
        Intent.LOCATION: SalonKnowledgeCategory.LOCATION,
        Intent.PROMOTION_OR_DISCOUNT: SalonKnowledgeCategory.POLICY,
    }
    clarification = _commercial_clarification(decision, context, rendered_categories)
    if clarification is not None:
        if LiviaPersona().requires_identity_transparency(customer_message):
            clarification = (
                institutional_phrase(ReplyPhrase.IDENTITY) + " " + clarification
            )
        return decision.model_copy(
            update={
                "reply_text": clarification,
                "uncertainty": UncertaintyLevel.HIGH,
            }
        )
    if (
        any(
            intent in required_categories
            and required_categories[intent] not in rendered_categories
            and not (price_deferred and intent is Intent.PRICE)
            for intent in decision.intents
        )
        and not conversational_clarification
    ):
        return _clarify(decision, customer_message, "missing_critical_fact")

    persona = LiviaPersona()
    prior_replies = tuple(
        turn.body for turn in context.history if turn.role == "ai_attendant"
    )
    rendered: list[str] = []
    claims: list[CriticalFactualClaim] = []
    references: list[str] = []
    parts = list(decision.reply_parts)
    for fact in facts.values():
        # Mandatory policies apply to selected Services, even if the model omits
        # the Service and its policy references from its proposal.
        for policy_id in fact.mandatory_policy_ids:
            if not any(
                isinstance(part, FactReplyPart) and part.knowledge_ref == policy_id
                for part in parts
            ):
                parts.append(FactReplyPart(kind="fact", knowledge_ref=policy_id))
    free_text = " ".join(
        part.text for part in parts if isinstance(part, ConversationalReplyPart)
    )
    if protected_assertion(free_text) is not None:
        return _clarify(decision, customer_message, "unsupported_critical_claim")
    untargeted_text = " ".join(
        part.text
        for part in parts
        if isinstance(part, ConversationalReplyPart) and not part.targets
    )
    undeclared_preference = appointment_intake is not None and bool(
        question_fields(untargeted_text)
    )
    # General information questions confer no preference/intake authority.
    known_service = (
        appointment_intake.desired_service
        if appointment_intake is not None
        else context.appointment_intake.desired_service
        if context.appointment_intake is not None
        and context.appointment_intake.state == "collecting"
        else decision.appointment_preferences.desired_service
        if decision.appointment_preferences is not None
        and decision.appointment_preferences.desired_service
        and decision.appointment_preferences.desired_service in customer_message
        else None
    )
    emitted_parts = []
    for part in parts:
        if isinstance(part, ConversationalReplyPart):
            if (
                context.price_style == "conversational"
                and Intent.PRICE in decision.intents
                and ":" in part.text
            ):
                continue
            if protected_assertion(part.text) is not None:
                return _clarify(
                    decision, customer_message, "unsupported_critical_claim"
                )
            if (
                appointment_intake is not None
                and undeclared_preference
                and not part.targets
            ):
                continue  # recognizable preference requests cannot bypass the durable counter
            if part.targets and (
                appointment_intake is None
                or not set(part.targets) <= set(appointment_intake.question_targets)
            ):
                continue  # denied question: no wording substitution or budget charge
            if InformationTarget.SERVICE in part.information_targets and known_service:
                continue
            emitted_parts.append(part)
            rendered.append(part.text)
        elif isinstance(part, PhraseReplyPart):
            # The bounded intake owns its single question. Keep approved facts
            # and acknowledgements, but never append a second catalog question.
            if appointment_intake is not None and "?" in REPLY_PHRASES[part.phrase]:
                continue
            emitted_parts.append(part)
            rendered.append(
                persona.phrase(
                    part.phrase,
                    customer_message=customer_message,
                    prior_ai_replies=prior_replies,
                )
            )
        elif isinstance(part, FactReplyPart):
            fact = facts[part.knowledge_ref]
            if fact.id in references:
                continue
            emitted_parts.append(part)
            references.append(fact.id)
            if len(fact.statement) > 800:
                return _clarify(decision, customer_message, "unsafe_reply_surface")
            rendered.append(
                render_conversational_price(fact, part.wording)
                if context.price_style == "conversational"
                and fact.category is SalonKnowledgeCategory.PRICE
                else render_price_wording(fact, part.wording)
                if agentic
                else fact.statement
            )
            if fact.category.value in CriticalFactType:
                claims.append(
                    CriticalFactualClaim(
                        fact_type=CriticalFactType(fact.category.value),
                        value=fact.statement,
                        knowledge_ref=fact.id,
                    )
                )
    if persona.requires_identity_transparency(customer_message):
        rendered.insert(0, institutional_phrase(ReplyPhrase.IDENTITY))
    if agentic and not rendered:
        # Denied conversational action, not a new safety/terminal policy.
        return decision.model_copy(
            update={
                "reply_text": "Posso ajudar com outra dúvida?",
                "reply_parts": (),
                "knowledge_refs": (),
                "critical_claims": (),
            }
        )
    text = (
        " ".join(rendered)
        if agentic
        else persona.compose_reply(
            rendered,
            customer_message=customer_message,
            prior_ai_replies=prior_replies,
            commercial_answer=appointment_intake is None
            and bool(rendered_categories)
            and not set(decision.intents)
            & {
                Intent.APPOINTMENT_INTEREST,
                Intent.APPOINTMENT_CHANGE,
                Intent.TECHNICAL_GUIDANCE,
                Intent.COMPLAINT,
            },
        )
    )
    try:
        validator = (
            persona.validate_agentic_reply if agentic else persona.validate_reply
        )
        validator(
            customer_message,
            text,
            prior_ai_replies=tuple(
                turn.body for turn in context.history if turn.role == "ai_attendant"
            ),
        )
    except PersonaValidationError:
        return _clarify(decision, customer_message, "unsafe_reply_surface")
    return decision.model_copy(
        update={
            "reply_text": text,
            "reply_parts": tuple(emitted_parts) if agentic else decision.reply_parts,
            "critical_claims": tuple(claims),
            "knowledge_refs": tuple(
                dict.fromkeys((*decision.knowledge_refs, *references))
            ),
            "uncertainty": decision.uncertainty if rendered else UncertaintyLevel.HIGH,
        }
    )


def _clarify(decision: LLMDecision, customer_message: str, reason: str) -> LLMDecision:
    text = REPLY_PHRASES[ReplyPhrase.CLARIFICATION]
    if reason in {
        "requires_human_consultation",
        "approved_handoff_condition",
        "human_review_required",
        "explicit_human_request",
        "personalized_technical_risk",
        "alleged_damage",
        "payment_problem",
        "legal_threat",
        "relevant_complaint",
    }:
        text = HUMAN_REVIEW_REPLY
    if LiviaPersona().requires_identity_transparency(customer_message):
        text = institutional_phrase(ReplyPhrase.IDENTITY) + " " + text
    authorized = apply_handoff_policy(decision, required_reason=HandoffReason(reason))
    return authorized.model_copy(
        update={
            "reply_text": text,
            "reply_parts": (),
            "knowledge_refs": (),
            "critical_claims": (),
            "uncertainty": UncertaintyLevel.HIGH,
        }
    )


def _commercial_clarification(
    decision: LLMDecision,
    context: ConversationContext,
    rendered_categories: set[SalonKnowledgeCategory],
) -> str | None:
    """One controlled question, never an exception for an attempted factual answer."""
    if any(fact.mandatory_policy_ids for fact in context.knowledge):
        return None
    if rendered_categories or decision.critical_claims or decision.knowledge_refs:
        return None
    if len(decision.reply_parts) != 1 or not isinstance(
        decision.reply_parts[0], PhraseReplyPart
    ):
        return None
    phrase = decision.reply_parts[0].phrase
    choices = {
        ReplyPhrase.PRICE_SERVICE_QUESTION: (
            Intent.PRICE,
            SalonKnowledgeCategory.PRICE,
        ),
        ReplyPhrase.DISCOUNT_SERVICE_QUESTION: (
            Intent.PROMOTION_OR_DISCOUNT,
            SalonKnowledgeCategory.POLICY,
        ),
    }
    if phrase not in choices:
        return None
    intent, category = choices[phrase]
    if intent not in decision.intents or set(decision.intents) - {
        intent,
        Intent.GREETING,
        Intent.OTHER,
    }:
        return None
    if any(fact.category is category for fact in context.knowledge):
        return None
    questions = {REPLY_PHRASES[key] for key in choices}
    previous = next(
        (t.body for t in reversed(context.history) if t.role == "ai_attendant"), ""
    )
    if any(question in previous for question in questions):
        return None
    return REPLY_PHRASES[phrase]


def _price_clarification(decision, prices):
    """Keep a valid model-authored qualification instead of emitting a catalog."""
    questions = [
        part
        for part in decision.reply_parts
        if isinstance(part, ConversationalReplyPart)
        and part.purpose
        in {ConversationalPurpose.CLARIFICATION, ConversationalPurpose.QUESTION}
        and part.information_targets
        and not part.targets
        and protected_assertion(part.text) is None
        and ":" not in part.text
        and part.text.count("?") == 1
    ]
    if questions:
        question = questions[0]
    else:
        text = (
            "Qual é o comprimento do seu cabelo?"
            if any(price_needs_length(fact.statement) for fact in prices)
            else "Qual opção desse serviço você tem em mente?"
        )
        question = ConversationalReplyPart(
            kind="conversation",
            purpose=ConversationalPurpose.CLARIFICATION,
            text=text,
            information_targets=(InformationTarget.CLARIFICATION,),
        )
    return decision.model_copy(
        update={
            "reply_parts": (question,),
            "knowledge_refs": (),
            "critical_claims": (),
            "uncertainty": UncertaintyLevel.MEDIUM,
        }
    )
