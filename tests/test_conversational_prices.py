from datetime import date

import pytest

from rj_studio_ai.conversation_context import ConversationContext
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.knowledge_versions import KnowledgeVersions, Personality
from rj_studio_ai.llm_decision import LLMDecision
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact


def fact(statement):
    return SalonKnowledgeFact.model_validate(
        {
            "id": "price-synthetic",
            "category": "price",
            "topic": "synthetic",
            "status": "approved",
            "fact_type": "operational_commercial",
            "statement": statement,
            "source": "synthetic approved source",
            "reviewed_at": date(2026, 12, 2),
            "approved_by": "synthetic owner",
        }
    )


def finish(statement, wording=None, question=None, body="Quanto fica?", history=()):
    price = fact(statement)
    parts = [{"kind": "fact", "knowledge_ref": price.id, "wording": wording}]
    if question:
        parts.append(
            {
                "kind": "conversation",
                "purpose": "clarification",
                "text": question,
                "information_targets": ["clarification"],
            }
        )
    decision = LLMDecision.model_validate(
        {
            "surface": "agentic",
            "intents": ["price"],
            "reply_text": "discarded",
            "reply_parts": parts,
            "uncertainty": "low",
            "knowledge_refs": [price.id],
            "critical_claims": [],
            "handoff": False,
            "handoff_reason": None,
        }
    )
    return finalize_reply(
        decision,
        customer_message=body,
        context=ConversationContext(
            history=history, knowledge=(price,), price_style="conversational"
        ),
    )


def test_unknown_hair_length_asks_model_question_without_dumping_any_price():
    result = finish(
        "Alisamento: curto, R$ 180,00; longo, R$ 250,00.",
        question="Oi! Me conta como é o comprimento do seu cabelo?",
    )
    assert result.reply_text == "Oi! Me conta como é o comprimento do seu cabelo?"
    assert not result.handoff and not result.critical_claims and not result.knowledge_refs
    assert "R$" not in result.reply_text and ":" not in result.reply_text


@pytest.mark.parametrize(
    "wording",
    [None, "Alisamento: longo, R$ 250,00.", "Para cabelo longo, o valor de alisamento é R$ 1."],
)
def test_known_length_fallback_is_a_faithful_sentence_not_catalog(wording):
    source = "Alisamento: longo, R$ 250,00."
    result = finish(source, wording, body="Meu cabelo é longo")
    assert "250,00" in result.reply_text and ":" not in result.reply_text
    assert "1." not in result.reply_text and not result.handoff
    assert result.critical_claims[0].value == source


def test_valid_model_wording_is_preserved_without_inserting_a_script():
    wording = "O valor de alisamento para cabelo longo é R$ 250."
    assert finish("Alisamento: longo, R$ 250,00.", wording).reply_text == wording


def test_fixed_price_can_be_expressed_naturally_by_model():
    wording = "O corte feminino custa R$ 100,00."
    result = finish("Corte feminino: R$ 100,00.", wording)
    assert result.reply_text == wording
    assert result.critical_claims[0].value == "Corte feminino: R$ 100,00."


def test_fixed_price_fallback_keeps_approved_conditions():
    result = finish(
        "Tratamento: a partir de R$ 150,00 por sessão. O orçamento depende de avaliação."
    )
    assert ":" not in result.reply_text
    assert "a partir de R$ 150,00 por sessão" in result.reply_text
    assert "O orçamento depende de avaliação." in result.reply_text


def test_complex_table_does_not_become_unqualified_minimum_or_wrong_price():
    result = finish(
        "Alongamento: técnica A, a partir de R$ 400,00; técnica B, a partir de R$ 500,00. "
        "O valor varia conforme a quantidade.",
        wording="O alongamento custa R$ 400.",
    )
    assert "R$" not in result.reply_text and ":" not in result.reply_text
    assert "?" in result.reply_text and not result.handoff


def test_missing_variant_without_model_question_still_does_not_leak_catalog():
    result = finish("Alisamento: curto, R$ 180,00; longo, R$ 250,00.")
    assert "?" in result.reply_text and "R$" not in result.reply_text
    assert not result.handoff and not result.critical_claims


def test_human_request_keeps_priority_over_price_personality():
    result = finish("Alisamento: longo, R$ 250,00.", body="Quero falar com uma pessoa")
    assert result.handoff and "250" not in result.reply_text


def test_personality_price_style_is_explicit_and_legacy_snapshots_stay_readable():
    assert Personality().price_style == "catalog"
    prompt = Personality(price_style="conversational").instructions()
    assert "wording" in prompt and "comprimento" in prompt


def test_personality_only_publication_preserves_all_approved_facts(tmp_path):
    from pathlib import Path

    versions = KnowledgeVersions(
        tmp_path / "versions.db", Path(__file__).parents[1] / "knowledge/rj_studio.yaml"
    )
    active = versions.get()
    doc = active["document"]
    original = doc["facts"]
    doc["personality"].update(
        tone="acolhedor",
        price_style="conversational",
        strategy="Acolher e conduzir sem interrogatório.",
    )
    draft = versions.save(doc, base=active["id"], actor="synthetic owner")
    published = versions.publish(draft["id"], revision=active["revision"], actor="synthetic owner")
    assert published["document"]["facts"] == original
    assert published["document"]["personality"]["price_style"] == "conversational"


@pytest.mark.parametrize(
    "statement,query,expected",
    [
        ("Corte feminino: R$ 100,00. Corte masculino: R$ 60,00.", "Quero corte feminino", "100,00"),
        (
            "Coloração de raiz: R$ 140,00. Coloração completa: R$ 170,00.",
            "Quanto é coloração completa?",
            "170,00",
        ),
        (
            "Depilação: axila, R$ 40,00; perna completa, R$ 80,00.",
            "Depilação perna completa",
            "80,00",
        ),
    ],
)
def test_exact_approved_variant_is_selected_before_rendering(statement, query, expected):
    from rj_studio_ai.factual_surface import select_price_variant

    narrowed = select_price_variant(fact(statement), query)
    result = finish(narrowed.statement, body=query)
    assert expected in result.reply_text
    assert result.reply_text.count("R$") == 1 and ":" not in result.reply_text


@pytest.mark.parametrize(
    "query", ["Quanto é corte?", "corte feminino ou corte masculino", "não quero corte feminino"]
)
def test_ambiguous_or_negated_variant_does_not_pick_a_random_price(query):
    from rj_studio_ai.factual_surface import select_price_variant

    source = fact("Corte feminino: R$ 100,00. Corte masculino: R$ 60,00.")
    assert select_price_variant(source, query) == source


def test_price_question_ignores_unused_table_reference():
    source = fact("Alisamento: curto, R$ 180,00; longo, R$ 250,00.")
    decision = LLMDecision.model_validate(
        {
            "surface": "agentic",
            "intents": ["price"],
            "reply_text": "discarded",
            "reply_parts": [
                {
                    "kind": "conversation",
                    "purpose": "clarification",
                    "text": "Como é o comprimento do seu cabelo?",
                    "information_targets": ["clarification"],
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
        customer_message="Quanto é alisamento?",
        context=ConversationContext((), (source,), price_style="conversational"),
    )
    assert result.reply_text == "Como é o comprimento do seu cabelo?"
    assert not result.knowledge_refs and not result.handoff


def test_versioned_pipeline_pins_new_price_style_and_exact_cell(tmp_path):
    from pathlib import Path

    from test_waha_b1 import envelope, settings
    from test_waha_b1 import request as webhook_request

    from rj_studio_ai.waha_live import build_waha_pipeline

    baseline = Path(__file__).parents[1] / "knowledge/rj_studio.yaml"
    versions_path = tmp_path / "intelligence.db"
    versions = KnowledgeVersions(versions_path, baseline)
    old = versions.get()
    old["document"]["personality"]["price_style"] = "conversational"
    draft = versions.save(old["document"], base=old["id"], actor="synthetic owner")
    published = versions.publish(draft["id"], revision=old["revision"], actor="synthetic owner")
    configured = settings(tmp_path).model_copy(
        update={"salon_knowledge_versions_path": versions_path}
    )
    adapter, journal, store, _, _, context, _ = build_waha_pipeline(configured)
    try:
        event = adapter.receive(
            webhook_request(envelope("Qual o valor da progressiva para cabelo longo?", "NEW-STYLE"))
        ).events[0]
        store.record_webhook_events((event,), require_message_provenance=True)
        identifier = store.get_generation(
            provider="waha", provider_message_id=event.provider_message_id
        ).inbound_message_id
        built = context.build(inbound_message_id=identifier, current_body=event.body)
        assert built.price_style == "conversational"
        assert built.personality_version == published["id"]
        price = next(f for f in built.knowledge if f.id == "precos-progressiva")
        assert price.statement == "Escova progressiva: longo, R$ 250,00."
        assert "não apresente um catálogo" in built.personality_instructions
    finally:
        journal.close()


def test_trace_keeps_natural_price_evidence_for_legacy_surface(tmp_path):
    import json
    from pathlib import Path

    from rj_studio_ai.operational_intelligence import trace_recorder

    source = fact("Tratamento: longo, R$ 250,00.")
    context = ConversationContext((), (source,), price_style="conversational")
    decision = LLMDecision.model_validate(
        {
            "surface": "legacy",
            "intents": ["price"],
            "reply_text": "discarded",
            "reply_parts": [{"kind": "fact", "knowledge_ref": source.id}],
            "uncertainty": "low",
            "knowledge_refs": [source.id],
            "critical_claims": [],
            "handoff": False,
            "handoff_reason": None,
        }
    )
    finalized = finalize_reply(decision, customer_message="Meu cabelo é longo", context=context)
    versions = KnowledgeVersions(
        tmp_path / "trace.db", Path(__file__).parents[1] / "knowledge/rj_studio.yaml"
    )
    trace_recorder(versions, "synthetic")(1, context, finalized, None)
    with versions.connect() as c:
        trace = json.loads(c.execute("SELECT data FROM reply_traces").fetchone()[0])
    assert [f["id"] for f in trace["facts"]] == [source.id]
    assert ":" not in finalized.reply_text
