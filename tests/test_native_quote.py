from dataclasses import replace
from types import SimpleNamespace

import pytest
from test_native_factual_guard import fact

from rj_studio_ai.conversation_context import ConversationContext, ConversationTurn
from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.handoff import HandoffReason
from rj_studio_ai.llm_decision import validate_llm_decision
from rj_studio_ai.native_factual_guard import native_factual_violation
from rj_studio_ai.native_quote import combined_quote
from rj_studio_ai.operational_intelligence import trace_recorder
from rj_studio_ai.providers.openai_contract import native_proposal, response_request

FIRST = fact("Entrega comum: R$ 18,90. Entrega expressa: R$ 37,80.").model_copy(
    update={"topic": "entrega comum expressa", "id": "delivery"}
)
SECOND = fact("Embalagem custa a partir de R$ 12,35. O valor varia conforme o tamanho.").model_copy(
    update={"topic": "embalagem pacote", "id": "wrapping"}
)
QUERY = "No fim do dia, quanto custa?"
CTX = ConversationContext(
    history=tuple(
        ConversationTurn(role, body)
        for role, body in (
            ("customer", "Expressa"),
            ("customer", "Quero entrega e embalagem"),
            ("ai_attendant", "Qual é o melhor dia?"),
            ("customer", "Quarta"),
            ("ai_attendant", "E o período?"),
        )
    ),
    knowledge=(FIRST, SECOND),
    response_mode="llm",
    business_name="Loja sintética",
)
GOOD = (
    "Entrega expressa por R$ 37,80 e embalagem a partir de R$ 12,35 conforme o tamanho. "
    "No total, a partir de R$ 50,15. Vou verificar se temos horário disponível."
)


def finish(text, ctx=CTX, query=QUERY):
    proposal = native_proposal(
        dict(
            intents=["price", "appointment_interest"],
            reply_text=text,
            handoff=False,
            handoff_reason=None,
            uncertainty="low",
            next_action="answer_only",
        )
    )
    decision = validate_llm_decision(
        proposal, allowed_knowledge_refs=set(), allow_unverified_prose=True
    )
    return finalize_reply(decision, customer_message=query, context=ctx)


def test_verified_sum_reaches_the_compact_model_request_and_preserves_free_wording():
    req = response_request(
        InboundMessage("synthetic", "1", "a", "b", QUERY),
        CTX,
        model="synthetic",
        reasoning_effort="low",
        max_output_tokens=1024,
        optimize_native=True,
    )
    prompt = req["input"][0]["content"][0]["text"]
    assert "Total a partir de R$ 50,15" in prompt
    assert "O valor varia conforme o tamanho" in prompt
    assert not req["store"]
    result = finish(GOOD)
    assert result.reply_text == GOOD and not result.handoff
    assert (
        finish("O total fica a partir de R$ 50,15. O horário ainda não está confirmado.").handoff
        is False
    )


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("Total de R$ 50,15.", "missing_minimum_qualifier"),
        ("No total, a partir de R$ 50,16.", "incorrect_total"),
        ("A entrega custa R$ 50,15.", "unlabeled_total"),
        ("A embalagem fica em R$ 777,00.", "unsupported_monetary_amount"),
        ("Entrega expressa por R$ 18,90.", "wrong_price_variant"),
    ],
)
def test_wrong_price_is_rebuilt_from_approved_items_only(draft, reason):
    result = finish(draft)
    assert not result.handoff and draft not in result.reply_text
    assert "Total a partir de R$ 50,15." in result.reply_text
    assert "conforme o tamanho" in result.reply_text
    assert "verificar a disponibilidade" in result.reply_text
    saved = []
    trace_recorder(SimpleNamespace(trace=lambda *args: saved.append(args[-1])), "test")(
        1, CTX, result, None
    )
    assert saved[0]["guard_code"] == reason and saved[0]["quote_rebuilt"] is True
    assert draft not in str(saved) and "guard_code" not in result.model_dump()


@pytest.mark.parametrize(
    "question",
    [
        "Entrega ou embalagem?",
        "Sem embalagem",
        "Quero só entrega.",
        "Trocar a entrega",
        "Entrega comum e expressa e embalagem",
        "Duas entregas e embalagem",
        "Duas opções de entrega e embalagem",
        "2x entrega e embalagem",
    ],
)
def test_ambiguous_or_changed_orders_do_not_authorize_arithmetic(question):
    assert combined_quote(CTX.knowledge, CTX.history, question) is None


def test_prior_prices_assistant_suggestions_other_tenants_and_unresolved_variants_are_excluded():
    for ctx in [
        replace(CTX, history=CTX.history[1:]),
        replace(CTX, history=(ConversationTurn("ai_attendant", "Expressa"), *CTX.history[1:])),
        replace(CTX, knowledge=(FIRST,), recent_knowledge=(SECOND,)),
        replace(CTX, knowledge=(FIRST, fact(SECOND.statement, status="pending"))),
        replace(
            CTX,
            knowledge=(
                FIRST,
                SECOND.model_copy(update={"statement": "Embalagem: R$ 12,35 por unidade."}),
            ),
        ),
        replace(CTX, business_name=None),
    ]:
        assert finish(GOOD, ctx).handoff


def test_equal_amounts_count_independently_and_fixed_total_is_permitted():
    second = SECOND.model_copy(update={"statement": "Embalagem: R$ 37,80."})
    ctx = replace(CTX, knowledge=(FIRST, second))
    result = finish("O total é R$ 75,60.", ctx)
    assert not result.handoff and result.reply_text == "O total é R$ 75,60."


@pytest.mark.parametrize(
    ("draft", "reason"),
    [
        ("Vou verificar se temos horário. Já agendei.", "unavailable_operational_confirmation"),
        ("A vaga está disponível.", "unavailable_operational_confirmation"),
        ("Total a partir de R$ 50,15 em 12x.", "unsupported_payment_term"),
        ("O procedimento é totalmente seguro.", "unsafe_universal_technical_claim"),
    ],
)
def test_real_veto_keeps_handoff_and_specific_diagnostic(draft, reason):
    result = finish(draft)
    assert result.handoff and result.handoff_reason == "unsupported_critical_claim"
    saved = []
    trace_recorder(SimpleNamespace(trace=lambda *args: saved.append(args[-1])), "test")(
        1, CTX, result, HandoffReason.UNSUPPORTED_CLAIM
    )
    assert saved[0]["guard_code"] == reason and saved[0]["quote_rebuilt"] is False
    assert draft not in str(saved)


def test_human_request_and_other_modes_keep_existing_controls():
    assert (
        finish(GOOD, query="Quero falar com uma pessoa").handoff_reason == "explicit_human_request"
    )
    assert (
        native_factual_violation("Vou verificar se temos horário.", [])
        == "unavailable_operational_confirmation"
    )
    assert finish("O total é R$ 200,00.", query="Bom dia").handoff
