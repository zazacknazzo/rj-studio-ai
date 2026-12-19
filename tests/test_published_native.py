from threading import RLock
from types import SimpleNamespace

import pytest

from rj_studio_ai.conversation_context import ConversationContextLimits
from rj_studio_ai.domain import MessageRecord
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.knowledge_versions import LiveKnowledge
from rj_studio_ai.llm_decision import validate_llm_decision
from rj_studio_ai.operational_intelligence import VersionedContext
from rj_studio_ai.persistence import RecentContextHistory
from rj_studio_ai.providers.openai_contract import decision_instructions, native_proposal

pytest.importorskip("psycopg")


def build(
    *,
    approved=True,
    ambiguous=False,
    message="Quanto custa o expresso?",
    history=(),
    limits=None,
    extra=(),
):
    from rj_studio_ai.livia_pg.studio import Document, Published, Voice
    from rj_studio_ai.livia_pg.ycloud import SealedChannel

    items = [
        dict(category="service", topic="entrega rápida expresso", statement="Temos entrega."),
        dict(category="price", topic="entrega rápida", statement="Entrega por R$ 17,00."),
        dict(category="price", topic="encomendas", statement="Encomendas por R$ 34,00."),
    ]
    items.extend(extra)
    if ambiguous:
        items.append(dict(category="service", topic="expresso café", statement="Temos café."))
    doc = Document(
        personality=Voice(response_mode="llm", price_style="conversational"), items=items
    )
    store = SimpleNamespace(
        journal=SimpleNamespace(lock=RLock()),
        get_appointment_intake=lambda **kw: None,
        load_recent_context_history=lambda **kw: RecentContextHistory(history, False),
    )
    profile = Published.__new__(Published)
    profile.store, profile.name = store, "Empresa de teste"
    profile.apply(
        dict(
            active=5,
            revision=8,
            versions=[dict(version=5, at="2026-12-01", document=doc.model_dump())],
        )
    )
    channel = SealedChannel.__new__(SealedChannel)
    channel.profile, channel.allow_native = profile, approved
    assert profile.snapshot()["document"]["personality"]["response_mode"] == "constrained"
    builder = VersionedContext(
        store=store,
        salon_knowledge=LiveKnowledge(channel),
        limits=limits or ConversationContextLimits(use_history_for_knowledge=True),
    )
    return builder.build(inbound_message_id=1, current_body=message)


def test_company_native_contract_links_service_alias_and_keeps_veto():
    context = build()
    assert context.response_mode == "llm" and context.price_style == "conversational"
    assert context.knowledge_version == context.personality_version == 5
    prompt = decision_instructions(context, compact_native=True)
    assert "Empresa de teste" in prompt and "RJ Studio" not in prompt
    assert "reply_text" in prompt and "reply_parts" not in prompt
    assert "17,00" in prompt and "34,00" not in prompt
    for amount, reject in [(17, False), (34, True)]:
        proposal = native_proposal(
            dict(
                intents=["price"],
                reply_text=f"A entrega fica em R$ {amount},00.",
                uncertainty="low",
                handoff=False,
                handoff_reason=None,
                next_action="answer_only",
            )
        )
        decision = validate_llm_decision(
            proposal, allowed_knowledge_refs=set(), allow_unverified_prose=True
        )
        result = finalize_reply(
            decision, customer_message="Quanto custa o expresso?", context=context
        )
        assert result.handoff is reject
        if not reject:
            assert result.reply_text == proposal["reply_text"]


def test_old_or_unapproved_profiles_and_ambiguous_links():
    from rj_studio_ai.livia_pg.studio import Voice

    assert Voice().response_mode == "constrained"
    ctx = build(approved=False)
    assert ctx.response_mode == "constrained" and "reply_parts" in decision_instructions(ctx)
    for sample in [ctx, build(ambiguous=True), build(message="Olá")]:
        assert "17,00" not in decision_instructions(sample)


def customer(body):
    return MessageRecord("inbound", body)


def assistant(body):
    return MessageRecord("outbound", body)


OPTIONS = (
    dict(category="service", topic="embalagem simples premium", statement="Temos embalagem."),
    dict(category="price", topic="embalagem simples premium", statement="Premium por R$ 12,00."),
)
HISTORY = (
    customer("Vocês fazem encomendas?"),
    assistant("Encomendas por R$ 34,00."),
    customer("Quero entrega e embalagem."),
    assistant("Entrega por R$ 17,00. A embalagem é simples ou premium?"),
)


def test_short_answer_keeps_the_other_service_and_previous_topics_in_the_actual_request():
    from rj_studio_ai.domain import InboundMessage
    from rj_studio_ai.providers.openai_contract import response_request

    ctx = build(message="Premium", history=HISTORY, extra=OPTIONS)
    request = response_request(
        InboundMessage("synthetic", "one", "synthetic", "synthetic", "Premium"),
        ctx,
        model="synthetic",
        reasoning_effort="low",
        max_output_tokens=1024,
        optimize_native=True,
    )
    prompt = request["input"][0]["content"][0]["text"]
    assert [x["content"] for x in request["input"][1:]] == [x.body for x in HISTORY] + ["Premium"]
    assert prompt.index("12,00") < prompt.index("17,00") < prompt.index("34,00")
    assert prompt.count("12,00") == 1
    assert "última pergunta" in prompt and "retratação" in prompt
    assert {f.id for f in ctx.knowledge}.isdisjoint(f.id for f in ctx.recent_knowledge)
    assert request["store"] is False


def test_recent_prices_do_not_validate_a_different_service_or_leak_from_assistant_turns():
    ctx = build(message="Premium", history=HISTORY, extra=OPTIONS)
    proposal = native_proposal(
        dict(
            intents=["price"],
            reply_text="A embalagem custa R$ 34,00.",
            uncertainty="low",
            handoff=False,
            handoff_reason=None,
            next_action="answer_only",
        )
    )
    decision = validate_llm_decision(
        proposal, allowed_knowledge_refs=set(), allow_unverified_prose=True
    )
    assert finalize_reply(decision, customer_message="Premium", context=ctx).handoff
    ctx = build(
        message="Premium", history=(customer("Olá"), assistant("E a entrega?")), extra=OPTIONS
    )
    assert not ctx.recent_knowledge
    assert "17,00" not in decision_instructions(ctx)


def test_implicit_price_uses_nearest_customer_topic_and_respects_context_limits():
    from rj_studio_ai.conversation_context import _current_message_cost, _knowledge_cost, _turn_cost

    history = HISTORY[:2] + (customer("Preciso do expresso"), assistant("Temos entrega."))
    ctx = build(message="E o valor?", history=history)
    assert any("17,00" in f.statement for f in ctx.knowledge)
    assert all("34,00" not in f.statement for f in ctx.knowledge)
    assert any("34,00" in f.statement for f in ctx.recent_knowledge)
    limits = ConversationContextLimits(total_input_token_budget=960, use_history_for_knowledge=True)
    ctx = build(message="Premium", history=HISTORY, extra=OPTIONS, limits=limits)
    assert any("12,00" in f.statement for f in ctx.knowledge)
    assert ctx.history[-1].body == HISTORY[-1].body
    assert (
        _current_message_cost("Premium")
        + sum(map(_turn_cost, ctx.history))
        + _knowledge_cost(ctx.knowledge)
        + _knowledge_cost(ctx.recent_knowledge)
        <= 560
    )
    assert not ctx.recent_knowledge


def test_context_is_scoped_to_visible_customer_turns_and_native_mode():
    for limits in [
        ConversationContextLimits(),
        ConversationContextLimits(history_token_budget=1, use_history_for_knowledge=True),
    ]:
        ctx = build(message="Premium", history=HISTORY, extra=OPTIONS, limits=limits)
        assert not ctx.recent_knowledge
    assert not build(
        message="Premium", history=HISTORY, extra=OPTIONS, approved=False
    ).recent_knowledge
    assert not build(message="Premium", extra=OPTIONS).recent_knowledge


def test_short_topic_and_price_question_do_not_select_unrelated_facts():
    extra = (
        dict(category="service", topic="bebida moagem pó", statement="Temos bebidas."),
        dict(category="price", topic="bebida moagem", statement="Bebidas por R$ 9,00."),
        dict(category="other", topic="onde fica endereço", statement="Aqui."),
    )
    history = (customer("Encomendas"), assistant("Posso ajudar?"))
    for msg in ("E o pó?", "PO\u0301"):
        ctx = build(message=msg, history=history, extra=extra)
        assert any("9,00" in f.statement for f in ctx.knowledge)
        assert not any("34,00" in f.statement for f in ctx.knowledge)
    ctx = build(message="E quanto fica?", history=history, extra=extra)
    assert [f.statement for f in ctx.knowledge] == ["Encomendas por R$ 34,00."]
    ctx = build(message="Onde fica?", history=history, extra=extra)
    assert [f.statement for f in ctx.knowledge] == ["Aqui."]


def test_record_separates_current_evidence_and_continuity_without_copying_the_dialogue():
    from rj_studio_ai.operational_intelligence import trace_recorder

    ctx = build(message="Premium", history=HISTORY, extra=OPTIONS)
    traces = []
    recorder = trace_recorder(
        SimpleNamespace(trace=lambda scope, msg, data: traces.append(data)), "test"
    )
    recorder(1, ctx, None, None)
    (trace,) = traces
    assert trace["recent_topic_ids"] == [f.id for f in ctx.recent_knowledge]
    assert [f["id"] for f in trace["selected_facts"]] == [f.id for f in ctx.knowledge]
    assert all(turn.body not in str(trace) for turn in HISTORY)
