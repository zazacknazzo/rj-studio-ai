"""Synthetic end-to-end finalizer cases for bounded factual realization."""

from datetime import date

import pytest

from rj_studio_ai.conversation_context import ConversationContext
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.llm_decision import FactReplyPart, LLMDecision, decision_json_schema
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact

STATEMENT = "Escova progressiva: longo, R$ 250,00."


def fact(**changes):
    return SalonKnowledgeFact.model_validate(
        {
            "id": "price-progressiva",
            "category": "price",
            "topic": "progressiva",
            "status": "approved",
            "fact_type": "operational_commercial",
            "statement": STATEMENT,
            "source": "synthetic fixture",
            "reviewed_at": date(2026, 12, 2),
            "approved_by": "synthetic operator",
            **changes,
        }
    )


def finalize(wording, *, source=None, surface="agentic", customer_message="Preço para longo?"):
    source = source or fact()
    decision = LLMDecision.model_validate(
        {
            "surface": surface,
            "intents": ["service_information" if source.category.value == "service" else "price"],
            "reply_text": "Untrusted prose is discarded.",
            "reply_parts": [{"kind": "fact", "knowledge_ref": source.id, "wording": wording}],
            "uncertainty": "low",
            "knowledge_refs": [source.id],
            "critical_claims": [],
            "handoff": False,
            "handoff_reason": None,
        }
    )
    return finalize_reply(
        decision,
        customer_message=customer_message,
        context=ConversationContext((), (source,)),
    )


@pytest.mark.parametrize(
    "wording",
    [
        "Para cabelo longo, o valor da escova progressiva é R$ 250.",
        "Para o cabelo longo o preço da Escova Progressiva fica em R$ 250,00.",
        "A escova progressiva para cabelo longo custa R$ 250,00.",
        "Escova progressiva para cabelo longo fica em R$ 250.",
        "O valor da escova progressiva para cabelo longo é R$ 250,00.",
        "O preço da escova progressiva para o cabelo longo fica em R$ 250.",
    ],
)
def test_model_wording_is_retained_only_for_the_same_simple_price_claim(wording):
    result = finalize(wording)
    assert not result.handoff
    assert result.reply_text == wording
    assert result.knowledge_refs == ("price-progressiva",)
    # Evidence retains the approved source, not a model-authored claim.
    assert result.critical_claims[0].value == STATEMENT


@pytest.mark.parametrize(
    "wording",
    [
        "Para cabelo longo, o valor da escova progressiva é R$ 249.",
        "Para cabelo longo, o valor da escova progressiva não é R$ 250.",
        "Para cabelo longo, o valor da escova progressiva é a partir de R$ 250.",
        "Para cabelo longo, o valor da escova progressiva é só R$ 250.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250 por sessão.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250 com desconto.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250 na promoção.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250 no dinheiro.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250; agendei para amanhã.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250. Temos vaga!",
        "Para cabelo longo, o valor da progressiva é R$ 250.",
        "Para cabelo longo, o valor da escova definitiva é R$ 250.",
        "Para cabelo curto, o valor da escova progressiva é R$ 250.",
        "Para cabelo extra longo, o valor da escova progressiva é R$ 250.",
        "O valor da escova progressiva é R$ 250.",
        "Para cabelo longo, o valor é R$ 250.",
        "Para cabelo longo ou curto, o valor da escova progressiva é R$ 250.",
        "Para cabelo longo, o valor da escova progressiva é US$ 250.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250,01.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250.00.",
        "Para cabelo longo, o valor da escova progressiva é R$ 0250.",
        "Para cabelo longo, o valor da escova progressiva é R$ 250?",
        "Para cabelo longo, o valor da escova progressiva é R$ 250.\n",
        "Para cabelo longo, o valor da escova progressiva é R$ 250\u202e.",
        "R$ 250",
        "",
        None,
    ],
)
def test_invalid_or_absent_wording_falls_back_to_exact_source_without_extra_claims(wording):
    result = finalize(wording)
    assert not result.handoff
    assert result.reply_text == STATEMENT
    assert result.critical_claims[0].value == STATEMENT


@pytest.mark.parametrize(
    "statement",
    [
        "Escova progressiva: longo, a partir de R$ 250,00.",
        "Escova progressiva: longo, R$ 250,00, sujeito a avaliação.",
        "Escova progressiva: curto, R$ 150,00; longo, R$ 250,00.",
        "Escova progressiva: longo, R$ 250,00 por sessão.",
        "Escova progressiva: longo, R$ 250,00. Orçamento na avaliação.",
        "Escova progressiva: longo e volumoso, R$ 250,00.",
        "Escova progressiva: R$ 250,00.",
    ],
)
def test_complex_or_conditional_source_is_never_paraphrased(statement):
    result = finalize(
        "Para cabelo longo, o valor da escova progressiva é R$ 250.",
        source=fact(statement=statement),
    )
    assert result.reply_text == statement


def test_other_fact_categories_and_legacy_mode_keep_exact_source():
    wording = "Para cabelo longo, o valor da escova progressiva é R$ 250."
    assert finalize(wording, source=fact(category="service")).reply_text == STATEMENT
    assert STATEMENT in finalize(wording, surface="legacy").reply_text


def test_wording_cannot_bypass_draft_or_human_safety_rules():
    wording = "Para cabelo longo, o valor da escova progressiva é R$ 250."
    result = finalize(wording, source=fact(status="draft", approved_by=None))
    assert result.handoff and "250" not in result.reply_text
    result = finalize(wording, customer_message="Quero falar com uma pessoa")
    assert result.handoff and "250" not in result.reply_text


@pytest.mark.parametrize("length", ["curto", "médio", "extra longo", "curto a médio"])
def test_each_approved_length_and_nonzero_cents_remain_exact(length):
    statement = f"Coloração capilar: {length}, R$ 129,90."
    wording = f"O preço da coloração capilar para cabelo {length} é R$ 129,90."
    result = finalize(wording, source=fact(statement=statement))
    assert result.reply_text == wording
    assert result.critical_claims[0].value == statement
    changed = finalize(wording.replace("129,90", "129"), source=fact(statement=statement))
    assert changed.reply_text == statement


def test_conditions_attached_as_mandatory_policy_cannot_be_replaced_by_wording():
    source = fact()
    service = fact(
        id="service-progressiva",
        category="service",
        statement="Oferecemos escova progressiva.",
        mandatory_policy_ids=("policy-evaluation",),
    )
    policy = fact(
        id="policy-evaluation", category="policy", statement="Orçamento confirmado na avaliação."
    )
    decision = LLMDecision.model_validate(
        {
            "surface": "agentic",
            "intents": ["price"],
            "reply_text": "discarded",
            "reply_parts": [
                {
                    "kind": "fact",
                    "knowledge_ref": source.id,
                    "wording": "Para cabelo longo, o valor da escova progressiva é R$ 250.",
                }
            ],
            "uncertainty": "low",
            "knowledge_refs": [source.id],
            "critical_claims": [],
            "handoff": False,
            "handoff_reason": None,
        }
    )
    result = finalize_reply(
        decision,
        customer_message="Quanto custa para longo?",
        context=ConversationContext((), (source, service, policy)),
    )
    assert result.reply_text == (
        "Para cabelo longo, o valor da escova progressiva é R$ 250. " + policy.statement
    )


def test_legacy_python_fact_parts_are_readable_and_strict_provider_schema_requires_nullable_slot():
    assert FactReplyPart(kind="fact", knowledge_ref="price-progressiva").wording is None
    schema = decision_json_schema()["$defs"]["FactReplyPart"]
    assert set(schema["required"]) == set(schema["properties"])
    assert "default" not in schema["properties"]["wording"]
    assert {branch.get("type") for branch in schema["properties"]["wording"]["anyOf"]} == {
        "string",
        "null",
    }
