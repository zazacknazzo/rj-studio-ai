from threading import RLock
from types import SimpleNamespace

import pytest

from rj_studio_ai.conversation_context import ConversationContextLimits
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.knowledge_versions import LiveKnowledge
from rj_studio_ai.llm_decision import validate_llm_decision
from rj_studio_ai.operational_intelligence import VersionedContext
from rj_studio_ai.persistence import RecentContextHistory
from rj_studio_ai.providers.openai_contract import decision_instructions, native_proposal

pytest.importorskip("psycopg")


def build(*, approved=True, ambiguous=False, message="Quanto custa o expresso?"):
    from rj_studio_ai.livia_pg.studio import Document, Published, Voice
    from rj_studio_ai.livia_pg.ycloud import SealedChannel

    items = [
        dict(category="service", topic="entrega rápida expresso", statement="Temos entrega."),
        dict(category="price", topic="entrega rápida", statement="Entrega por R$ 17,00."),
        dict(category="price", topic="encomendas", statement="Encomendas por R$ 34,00."),
    ]
    if ambiguous:
        items.append(dict(category="service", topic="expresso café", statement="Temos café."))
    doc = Document(
        personality=Voice(response_mode="llm", price_style="conversational"), items=items
    )
    store = SimpleNamespace(
        journal=SimpleNamespace(lock=RLock()),
        get_appointment_intake=lambda **kw: None,
        load_recent_context_history=lambda **kw: RecentContextHistory((), False),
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
        store=store, salon_knowledge=LiveKnowledge(channel), limits=ConversationContextLimits()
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
