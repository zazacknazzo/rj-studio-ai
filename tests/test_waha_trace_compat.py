"""Finalized trace evidence must follow the renderer's compatibility semantics."""

from datetime import date
from types import SimpleNamespace

from rj_studio_ai.conversation_context import ConversationContext
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.llm_decision import LLMDecision
from rj_studio_ai.operational_intelligence import trace_recorder
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact


def fact(identifier, category, statement, **changes):
    return SalonKnowledgeFact(
        id=identifier,
        category=category,
        topic="synthetic",
        statement=statement,
        status="approved",
        fact_type="operational_commercial",
        source="synthetic fixture",
        reviewed_at=date(2026, 12, 2),
        approved_by="synthetic operator",
        **changes,
    )


def finalized_trace(parts, facts, *, intent):
    context = ConversationContext((), facts)
    proposal = LLMDecision.model_validate(
        {
            "surface": "legacy",
            "intents": [intent],
            "reply_text": "discarded",
            "reply_parts": parts,
            "uncertainty": "low",
            "knowledge_refs": [p["knowledge_ref"] for p in parts if p["kind"] == "fact"],
            "critical_claims": [],
            "handoff": False,
            "handoff_reason": None,
        }
    )
    decision = finalize_reply(proposal, customer_message="Quero informações", context=context)
    assert not decision.handoff
    captured = []
    versions = SimpleNamespace(trace=lambda *args: captured.append(args))
    trace_recorder(versions, "synthetic")(1, context, decision, None)
    return decision, captured[0][2]


def test_legacy_tag_with_conversational_parts_tracks_the_rendered_price_wording():
    price = fact("price-synthetic", "price", "Escova progressiva: longo, R$ 250,00.")
    wording = "Para cabelo longo, o valor da escova progressiva é R$ 250."
    decision, trace = finalized_trace(
        [
            {"kind": "conversation", "purpose": "acknowledgement", "text": "Claro."},
            {"kind": "fact", "knowledge_ref": price.id, "wording": wording},
        ],
        (price,),
        intent="price",
    )
    assert decision.surface == "legacy"
    assert decision.reply_text == "Claro. " + wording
    assert [f["id"] for f in trace["facts"]] == [price.id]
    assert trace["facts"][0]["statement"] == price.statement


def test_legacy_mandatory_policy_added_by_finalizer_is_reported_as_used():
    service = fact(
        "service-synthetic",
        "service",
        "Oferecemos corte.",
        mandatory_policy_ids=("policy-synthetic",),
    )
    policy = fact("policy-synthetic", "policy", "O orçamento é confirmado na avaliação.")
    decision, trace = finalized_trace(
        [{"kind": "fact", "knowledge_ref": service.id}],
        (service, policy),
        intent="service_information",
    )
    assert policy.statement in decision.reply_text
    assert [part.knowledge_ref for part in decision.reply_parts] == [service.id]
    assert {claim.knowledge_ref for claim in decision.critical_claims} == {service.id, policy.id}
    assert {f["id"] for f in trace["facts"]} == {service.id, policy.id}
