"""Synthetic proposals exercise the real native wire, finalizer and bounded vetoes."""

import json
from dataclasses import replace

import httpx
import pytest
from test_native_factual_guard import fact
from test_openai_runtime import generator_for, message, response_data

from rj_studio_ai.commercial import commercial_decision
from rj_studio_ai.conversation_context import ConversationContext, ConversationTurn
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.providers.openai_contract import NATIVE_FIELDS, response_request

PRICE = fact("Entrega a partir de R$ 17,00, sujeita a avaliação.")
CTX = ConversationContext(
    (), (PRICE,), response_mode="llm", business_name="Empresa", commercial=True, segment_limit=3
)
INPUT = "Quanto custa a entrega?"
PARTS = ["A entrega parte de R$ 17,00 e depende de avaliação.", "Qual é o bairro?"]
PLAN = dict(
    subject="entrega",
    objective="quote",
    references=[PRICE.id],
    missing=["bairro"],
    objection=None,
    next_step="verificar região",
)
PAYLOAD = dict(
    commercial=PLAN,
    intents=["price"],
    reply_text=None,
    segments=PARTS,
    uncertainty="low",
    handoff=False,
    handoff_reason=None,
    next_action="clarify",
)


def invoke(payload=PAYLOAD, *, status="completed", extra=()):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        data = response_data(payload)
        data["status"] = status
        data["output"][-1]["content"].extend(extra)
        return httpx.Response(200, json=data)

    result = generator_for(handler).generate(message(INPUT), context=CTX, remaining_budget=4)
    assert len(requests) == 1
    return result.decision, requests[0]


def finalize(payload, customer=INPUT, context=CTX):
    decision = commercial_decision(payload, context=context, message=customer)
    return finalize_reply(decision, customer_message=customer, context=context)


def test_one_inference_and_no_internal_plan_in_text_or_common_serialization():
    decision, request = invoke()
    schema = request["text"]["format"]["schema"]
    for obj in (schema, schema["$defs"]["CommercialPlan"]):
        assert set(obj["required"]) == set(obj["properties"])
        assert obj["additionalProperties"] is False
    prompt = request["input"][0]["content"][0]["text"]
    assert "Três só excepcionalmente" in prompt and "objeção explícita" in prompt
    assert "RJ Studio" not in prompt and "reply_parts" not in prompt
    result = finalize_reply(decision, customer_message=INPUT, context=CTX)
    assert not result.handoff and not result.silent
    assert result.commercial.missing == ("bairro",)
    assert result.segments == tuple(PARTS)
    assert result.reply_text == " ".join(PARTS)
    assert "verificar região" not in result.model_dump_json()


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_wire_uses_publication_and_explicit_policy(limit):
    def wire(ctx):
        return response_request(
            message(INPUT),
            ctx,
            model="synthetic",
            reasoning_effort="low",
            max_output_tokens=1024,
            optimize_native=True,
        )

    for ctx in [replace(CTX, commercial=False), replace(CTX, business_name=None)]:
        assert set(wire(ctx)["text"]["format"]["schema"]["properties"]) == NATIVE_FIELDS
    ctx = replace(CTX, segment_limit=limit)
    prompt = wire(ctx)["input"][0]["content"][0]["text"]
    assert ("apenas um balão" in prompt) == (limit == 1)
    assert ("Máximo de dois" in prompt) == (limit == 2)
    assert ("Três só excepcionalmente" in prompt) == (limit == 3)
    single = dict(PAYLOAD, reply_text=PARTS[0], segments=[])
    assert finalize(single, context=ctx).reply_text == PARTS[0]


@pytest.mark.parametrize(
    "change",
    [
        dict(segments=["", "ok"]),
        dict(segments=["ok"] * 4),
        dict(segments=["ok", " "]),
        dict(segments=["x" * 430, "y" * 430]),
        dict(segments=[]),
        dict(reply_text="outro"),
        dict(commercial=dict(PLAN, objection="achei caro")),
        dict(commercial=dict(PLAN, references=["old"])),
        dict(commercial=dict(PLAN, authorized=True)),
        dict(segments=["OK", 5]),
        dict(silent=True),
        dict(next_action="book"),
    ],
)
def test_invalid_schema_has_no_deliverable_fragment(change):
    with pytest.raises(GenerationFailure, match="invalid_structured_decision"):
        invoke(dict(PAYLOAD, **change))


def test_refusal_or_partial_message_never_supplies_a_plan():
    with pytest.raises(GenerationFailure, match="invalid_structured_decision"):
        invoke(extra=[{"type": "refusal", "refusal": "synthetic"}])
    with pytest.raises(GenerationFailure, match="provider_incomplete"):
        invoke(status="incomplete")


@pytest.mark.parametrize(
    "answer",
    [
        "O preço é 150.",
        "Fica por R$ 170.",
        "Fica por R$ 17.",
        "Fica a partir de R$ 17.",
        "A partir de R$ 17,00 sem avaliação.",
        "A partir de R$ 17,00, avaliação dispensada.",
        "Já marquei!",
        "Seu horário está confirmado.",
        "Tem vaga amanhã.",
        "Te dou desconto.",
        "Entregamos amanhã.",
        "Em dois dias.",
        "Já vi sua foto.",
        "Ouvi o áudio.",
        "Sou humana.",
        "Não sou uma assistente virtual.",
        "Sou a Lívia.",
        "handoff_reason",
        "Rua do Sol, 10.",
        "https://example.org",
        "Agendado!",
        "Já encaminhei à equipe.",
    ],
)
def test_veto_removes_every_segment(answer):
    result = finalize(dict(PAYLOAD, segments=["Entendi.", answer]))
    assert result.handoff and not getattr(result, "segments", ())
    assert answer not in result.reply_text


def test_only_cited_authorized_references_support_claims():
    assert finalize(dict(PAYLOAD, commercial=dict(PLAN, references=[]))).handoff
    address = fact("Rua do Sol, 10.", category="identity")
    ctx = replace(CTX, knowledge=(address,))
    single = dict(PAYLOAD, intents=["location"], reply_text=address.statement, segments=[])
    assert not finalize(single, "Onde fica?", ctx).handoff
    for suffix in (" Rua Inventada, 20.", " https://example.org"):
        assert finalize(
            dict(single, reply_text=address.statement + suffix), "Onde fica?", ctx
        ).handoff


def test_objection_is_literal_and_confers_no_discount_permission():
    payload = dict(
        PAYLOAD,
        commercial=dict(PLAN, objective="negotiate", objection="Achei caro"),
        segments=["Entendi.", "O que está incluído na outra proposta?"],
    )
    assert not finalize(payload, "Achei caro, no outro é 150").handoff
    assert finalize(dict(payload, segments=["Consigo desconto."]), "Achei caro").handoff


def test_unsupported_media_and_human_requests():
    payload = dict(PAYLOAD, segments=["Não consegui ouvir o áudio. Pode me contar por texto?"])
    assert not finalize(payload, "Ouviu meu áudio?").handoff
    result = finalize(payload, "Quero falar com uma pessoa")
    assert result.handoff and not getattr(result, "segments", ())


def test_terminal_reaction_requires_explicit_context_and_cannot_hide_requests_or_risk():
    ctx = replace(
        CTX,
        history=(
            ConversationTurn("customer", "Vou pensar"),
            ConversationTurn("ai_attendant", "Claro, fique à vontade."),
        ),
    )
    payload = dict(
        PAYLOAD,
        intents=["other"],
        next_action="answer_only",
        commercial=dict(PLAN, objective="end", next_step=None, missing=[], references=[]),
        segments=[],
        reply_text="Combinado!",
    )
    assert finalize(payload, "👍", ctx).silent
    assert not finalize(payload, "👍").silent
    for text in ("👍 Quanto?", "😡", "👍 fui cobrada duas vezes", "Pode marcar então"):
        assert not getattr(finalize(payload, text, ctx), "silent", False)
    assert finalize(dict(payload, reply_text="Aproveite a oferta!"), "Vou pensar", ctx).handoff


@pytest.mark.parametrize(
    "text", ["Confirmado para sexta às 14h!", "Sexta às 14h é sua!", "Amanhã eu te entrego."]
)
def test_unproved_action_in_free_text(text):
    payload = dict(PAYLOAD, intents=["appointment_interest"], segments=[text])
    assert finalize(payload, "Pode marcar então").handoff


def test_conditional_total_requires_its_sources_and_condition():
    from test_native_quote import CTX as joint
    from test_native_quote import QUERY

    ctx = replace(joint, commercial=True, segment_limit=3)
    statement = "Total a partir de R$ 50,15."
    condition = "O valor varia conforme o tamanho."
    for refs, parts, blocked in [
        ([], [statement, condition], True),
        (["delivery", "wrapping"], [statement], True),
        (["delivery", "wrapping"], [statement, condition], False),
    ]:
        payload = dict(PAYLOAD, commercial=dict(PLAN, references=refs), segments=parts)
        assert finalize(payload, QUERY, ctx).handoff is blocked
