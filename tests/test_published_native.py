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
    assert profile.snapshot()["document"]["personality"]["response_mode"] == "llm"
    builder = VersionedContext(
        store=store,
        salon_knowledge=LiveKnowledge(channel),
        limits=limits or ConversationContextLimits(total_input_token_budget=32768),
    )
    return builder.build(inbound_message_id=1, current_body=message)


def test_company_native_contract_links_service_alias_and_keeps_veto():
    context = build()
    assert context.response_mode == "llm" and context.price_style == "conversational"
    assert context.knowledge_version == context.personality_version == 5
    prompt = decision_instructions(context, compact_native=True)
    assert "Empresa de teste" in prompt and "RJ Studio" not in prompt
    assert "reply_text" in prompt and "reply_parts" not in prompt
    assert "17,00" in prompt and "34,00" in prompt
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

    assert Voice().response_mode == "llm"
    for sample in [build(approved=False), build(ambiguous=True), build(message="Olá")]:
        assert sample.response_mode == "llm"
        assert "17,00" in decision_instructions(sample)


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
    assert all(prompt.count(x) == 1 for x in ["12,00", "17,00", "34,00"])
    assert prompt.count("12,00") == 1
    assert prompt == decision_instructions(build(extra=OPTIONS))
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
    assert "17,00" in decision_instructions(ctx)


def test_excess_publication_fails_before_io_and_history_is_cut_by_exchange():
    from rj_studio_ai.conversation_context import ConversationContextTooLarge

    with pytest.raises(ConversationContextTooLarge):
        build(history=HISTORY, limits=ConversationContextLimits(total_input_token_budget=960))
    ctx = build(
        history=HISTORY,
        limits=ConversationContextLimits(total_input_token_budget=32768, history_token_budget=220),
    )
    assert [t.body for t in ctx.history] == [t.body for t in HISTORY[2:]]
    assert ctx.history_may_be_incomplete


def test_all_approved_facts_stay_available_across_paraphrases():
    reference = build().knowledge
    for msg in ("E de preço, dá pra ter uma ideia?", "ah, deixa", "PO\u0301", "Olá"):
        assert build(message=msg, history=HISTORY).knowledge == reference


def test_record_separates_current_evidence_and_continuity_without_copying_the_dialogue():
    from rj_studio_ai.operational_intelligence import trace_recorder

    ctx = build(message="Premium", history=HISTORY, extra=OPTIONS)
    traces = []
    recorder = trace_recorder(
        SimpleNamespace(trace=lambda scope, msg, data: traces.append(data)), "test"
    )
    recorder(1, ctx, None, None)
    (trace,) = traces
    assert "recent_topic_ids" not in trace
    assert [f["id"] for f in trace["selected_facts"]] == [f.id for f in ctx.knowledge]
    assert HISTORY[0].body not in str(trace)
