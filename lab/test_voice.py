"""Offline regression checks for conversational experiments; no private copy required."""

import json
from types import SimpleNamespace

import pytest
import server
from voice import PROFILES, ConversationalContext

from rj_studio_ai.domain import MessageRecord
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.llm_decision import validate_llm_decision
from rj_studio_ai.persistence import RecentContextHistory
from rj_studio_ai.providers.openai_contract import decision_instructions, native_proposal


@pytest.fixture
def publication(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    items = [
        dict(category="service", topic="unhas", statement="Oferecemos serviços de unhas."),
        dict(category="price", topic="unhas", statement="Unha de teste por R$ 15,00."),
        dict(category="service", topic="corte", statement="Fazemos corte."),
        dict(category="service", topic="gloss", statement="Fazemos gloss."),
        dict(category="service", topic="luzes", statement="Fazemos luzes."),
    ]
    doc = dict(personality=dict(response_mode="llm", price_style="conversational"), items=items)
    file = tmp_path / "pub.json"
    file.write_text(json.dumps(dict(version=1, at="2026-12-01", document=doc)))
    return file


def context(profile, query, *previous):
    store = SimpleNamespace(
        profile=profile,
        get_appointment_intake=lambda **kw: None,
        load_recent_context_history=lambda **kw: RecentContextHistory(previous, False),
    )
    return ConversationalContext(store).build(inbound_message_id=1, current_body=query)


@pytest.mark.parametrize("version", PROFILES)
def test_index_preserves_facts_and_separates_recent_topics(publication, version):
    raw = publication.read_bytes()
    profile = server.Copy(server.Action(version=version).version)
    original = server.Copy("Baseline").snapshot()["document"]["facts"]
    result = context(profile, "UNHA, cortes e gloss")
    assert sorted(f.topic for f in result.knowledge) == ["corte", "gloss", "unhas", "unhas"]
    assert all(f.model_dump(mode="json") in original for f in result.knowledge)
    assert profile.snapshot()["document"]["facts"] == original
    assert result.response_mode == "llm" and result.price_style == "conversational"
    assert not context(profile, "luz e glos").knowledge
    assert not context(profile, "punhado").knowledge
    follow = context(profile, "gloss", MessageRecord("inbound", "unha"))
    assert [f.topic for f in follow.knowledge] == ["gloss"]
    assert [f.topic for f in follow.recent_knowledge] == ["unhas", "unhas"]
    assert not context(profile, "quanto?", MessageRecord("outbound", "unha")).knowledge
    assert publication.read_bytes() == raw


def review(profile, question, reply):
    decision = validate_llm_decision(
        native_proposal(
            dict(
                intents=["other"],
                reply_text=reply,
                uncertainty="low",
                handoff=False,
                handoff_reason=None,
                next_action="answer_only",
            )
        ),
        allowed_knowledge_refs=set(),
        allow_unverified_prose=True,
    )
    return finalize_reply(decision, customer_message=question, context=context(profile, question))


def test_latest_runs_native_identity_and_factual_checks(publication):
    profile = server.Copy("V4.2")
    question = "vc é uma pessoa ou é ia?"
    prompt = decision_instructions(context(profile, question), compact_native=True)
    assert "assistente virtual" in prompt and "Nunca finja ser humana" in prompt
    assert not review(profile, question, "Sou a Lívia, assistente virtual. Sou uma IA.").handoff
    assert review(profile, question, "Sou humana.").handoff
    assert review(profile, question, "Pode falar!").handoff
    assert review(profile, "quanto é unha?", "Sai por R$ 77,00.").handoff
    assert not review(profile, "quanto é unha?", "Sai por R$ 15,00.").handoff
    assert review(profile, "Quero falar com uma pessoa", "Vamos conversar.").handoff
