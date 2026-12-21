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
    prompt = req["input"][1]["content"]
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
def test_wrong_price_goes_to_review_without_rewriting(draft, reason):
    result = finish(draft)
    assert result.handoff and draft not in result.reply_text
    saved = []
    trace_recorder(SimpleNamespace(trace=lambda *args: saved.append(args[-1])), "test")(
        1, CTX, result, None
    )
    assert saved[0]["guard_code"] == reason and saved[0]["quote_rebuilt"] is False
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


def test_full_publication_cannot_mix_a_variant_with_a_different_service_or_condition():
    prices = tuple(
        fact(statement).model_copy(update={"topic": topic, "id": str(i)})
        for i, (topic, statement) in enumerate(
            (
                (
                    "corte feminino masculino",
                    "Corte feminino: R$ 40,00. Corte masculino: R$ 30,00.",
                ),
                ("escova cabelo curto longo", "Escova: curto, R$ 30,00; longo, R$ 65,00."),
                (
                    "progressiva escova cabelo",
                    "Escova progressiva: curto, R$ 101,00; médio, R$ 124,00; longo, R$ 167,00.",
                ),
                (
                    "mechas",
                    "Mechas custam a partir de R$ 122,00. O valor varia conforme o comprimento.",
                ),
            )
        )
    )
    ctx = replace(
        CTX, knowledge=prices, history=(ConversationTurn("customer", "queria progressiva e corte"),)
    )
    for answer in (
        "A progressiva varia de R$ 101 a R$ 167 conforme o comprimento.",
        "O corte feminino custa R$ 40.",
    ):
        assert finish(answer, ctx, "qto fica?").reply_text == answer
    for wrong in (
        "A escova fica R$ 167.",
        "A progressiva fica entre R$ 124 e R$ 167.",
        "O corte feminino fica R$ 30.",
        "Tudo junto, no total R$ 167.",
        "Consigo desconto.",
        "Retoca a cada 15 dias.",
        "Tenho horário confirmado.",
    ):
        assert finish(wrong, ctx, "qto fica?").handoff
    for query in ("é corte feminino e meu cabelo é longo", "longo, o corte é feminino"):
        assert not finish("Os dois juntos ficam R$ 207.", ctx, query).handoff
    assert finish("Os dois juntos ficam R$ 207.", ctx, "só a escova").handoff


@pytest.mark.parametrize(
    ("customer", "proposal"),
    [
        ("de quanto em quanto tempo retoca?", "Você tá pensando em qual procedimento?"),
        ("não quero mais", "Tudo bem, sem problema."),
        ("já mandei a foto", "Qual detalhe da referência você mais gostou?"),
        ("o corte é da minha mãe", "E como ela quer deixar o cabelo?"),
        ("só a escova", "Qual dia funciona pra você?"),
        ("já já bato o ponto, mando mais tarde", "Pode mandar quando sair."),
        ("tem uma brecha na sexta?", "Qual período você prefere?"),
        ("rola um desconto?", "Que valor você tinha em mente?"),
    ],
)
def test_free_text_survives_without_mandatory_question_or_quote(customer, proposal):
    result = finish(proposal, query=customer)
    assert not result.handoff and result.reply_text == proposal


def salon_context(*history):
    statements = [
        "Coloração de raiz: R$ 113,00. Coloração completa: R$ 171,00.",
        "Manicure: R$ 33,00. Pedicure: R$ 47,00.",
        "Escova progressiva: curto, R$ 171,00; médio, R$ 203,00; longo, R$ 257,00.",
        "Corte feminino: R$ 102,00. Corte masculino: R$ 62,00.",
    ]
    return replace(
        CTX,
        history=tuple(ConversationTurn("customer", v) for v in history),
        knowledge=tuple(
            fact(v).model_copy(update={"id": str(i), "topic": v.split(":")[0]})
            for i, v in enumerate(statements)
        ),
    )


def test_no_old_quote_or_unconfirmed_combination():
    ctx = salon_context("Coloração de raiz e pedicure")
    for customer in ("Oi, tudo bem?", "bom dia Lu\ntudo bem?"):
        assert combined_quote(ctx.knowledge, ctx.history, customer) is None
        assert not finish("Oi, tudo bem por aí?", ctx, customer).handoff
        # Mentioning a service is an editorial choice, never a reason for human review.
        assert not finish("Oi! Quer falar sobre corte?", ctx, customer).handoff
        assert finish("Oi! Os dois juntos ficam R$ 160.", ctx, customer).handoff
    ctx = salon_context()
    for customer in ("raiz, progressiva, qto sai?", "retocar raiz e fazer o pé"):
        assert combined_quote(ctx.knowledge, (), customer) is None
        assert not finish("Qual dia seria melhor?", ctx, customer).handoff
        assert finish("A coloração de raiz custa R$ 113.", ctx, customer).handoff
    assert not finish("Raiz de coloração ou da progressiva?", ctx, "valor da raiz?").handoff
    assert finish("Tenho vaga amanhã.", ctx, "algum encaixe?").handoff


def test_grouped_prices_and_ranges_keep_conditions():
    ctx = salon_context("pintar a raiz e fazer o pé")
    text = "A coloração de raiz custa R$ 113 e o pé R$ 47. Juntos ficam R$ 160."
    assert finish(text, ctx, "qto?").reply_text == text
    assert finish(text.replace("160", "161"), ctx, "qto?").handoff
    assert finish("O pé fica R$ 33.", salon_context(), "valor do pé?").handoff
    ctx = salon_context("corte feminino e progressiva")
    text = (
        "O corte feminino custa R$ 102,00 e a progressiva varia de R$ 171,00 "
        "a R$ 257,00, conforme o comprimento. Juntos, ficam de R$ 273,00 a R$ 359,00."
    )
    assert finish(text, ctx, "qto?").reply_text == text
    for wrong in (
        text.replace("359", "360"),
        text.replace("171", "203"),
        text.replace("102", "62"),
    ):
        assert finish(wrong, ctx, "qto?").handoff


@pytest.mark.parametrize(
    "draft",
    [
        "O pé com esmaltação fica R$ 47.",
        "A pedicure inclui a cutícula.",
        "A pedicure sai por R$ 47, já com a pintura.",
        "Vou confirmar isso com a equipe.",
        "Não temos informação publicada.",
        "Já falei com a equipe.",
    ],
)
def test_inclusions_and_team_actions_need_evidence(draft):
    ctx = salon_context()
    assert finish(draft, ctx, "fazem o pé?").handoff
    text = "O pé fica R$ 47. Preciso confirmar se inclui a esmaltação."
    assert finish(text, ctx, "fazem o pé?").reply_text == text


@pytest.mark.parametrize(
    "message",
    [
        "Me passa pra uma atendente",
        "Quero um humano",
        "Cobraram duas vezes",
        "Quero reclamar",
        "Meu cabelo quebrou",
        "Está ardendo",
        "Preciso remarcar",
    ],
)
def test_critical_cases_remain_with_people(message):
    assert finish("Que dia?", salon_context(), message).handoff
