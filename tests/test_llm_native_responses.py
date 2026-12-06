"""The model's whole answer must survive the real finalizer and processing seam."""

from datetime import date

import pytest

from rj_studio_ai.conversation_context import ConversationContext, ConversationTurn
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.llm_decision import LLMDecision
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact


def table():
    return SalonKnowledgeFact.model_validate(
        dict(
            id="precos-sinteticos",
            category="price",
            topic="sobrancelhas",
            status="approved",
            fact_type="operational_commercial",
            statement="Design de sobrancelha: R$ 50,00. Sobrancelha fio a fio: R$ 400,00.",
            source="synthetic",
            reviewed_at=date(2026, 12, 2),
            approved_by="synthetic owner",
        )
    )


def proposal(text, **changes):
    payload = dict(
        surface="agentic",
        intents=["service_information"],
        reply_text=text,
        reply_parts=[],
        uncertainty="low",
        knowledge_refs=[],
        critical_claims=[],
        handoff=False,
        handoff_reason=None,
    )
    payload.update(changes)
    return LLMDecision.model_validate(payload)


@pytest.mark.parametrize("body", ["Vocês fazem sobrancelha fio a fio?", "Como assim?"])
def test_service_answer_is_not_replaced_by_repeated_price_clarification(body):
    source = table()
    answer = "Fazemos fio a fio, sim! Você está pensando em fazer pela primeira vez?"
    decision = proposal(
        answer,
        knowledge_refs=[source.id],
        reply_parts=[dict(kind="fact", knowledge_ref=source.id, wording=answer)],
    )
    context = ConversationContext(
        history=(ConversationTurn("ai_attendant", "Qual opção desse serviço você tem em mente?"),),
        knowledge=(source,),
        price_style="conversational",
        response_mode="llm",
    )
    result = finalize_reply(decision, customer_message=body, context=context)
    assert result.reply_text == answer
    assert not result.handoff
    assert not result.critical_claims


@pytest.mark.parametrize(
    "answer",
    [
        "Simm, nós temos maquiagem!",
        "O design de sobrancelha fica R$ 50. Dá pra conversar com a equipe sobre o acabamento.",
        "Sem pressa! A gente continua quando ficar melhor pra você.",
    ],
)
def test_whole_answer_needs_no_parts_catalog_or_literal_fact_match(answer):
    result = finalize_reply(
        proposal(answer),
        customer_message="Me conta",
        context=ConversationContext((), (table(),), response_mode="llm"),
    )
    assert result.reply_text == answer and not result.handoff


@pytest.mark.parametrize("body", ["Quero falar com uma pessoa", "Meu couro cabeludo está ardendo"])
def test_explicit_human_and_safety_still_have_operational_priority(body):
    result = finalize_reply(
        proposal("Posso continuar?"),
        customer_message=body,
        context=ConversationContext((), (), response_mode="llm"),
    )
    assert result.handoff


def test_native_mode_is_explicit_and_old_snapshots_keep_their_contract():
    from rj_studio_ai.knowledge_versions import Personality

    assert Personality().response_mode == "constrained"
    native = Personality(response_mode="llm", price_style="conversational").instructions()
    assert "resposta completa em reply_text" in native
    assert "fact.wording" not in native


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_real_adapters_receive_native_instructions_and_preserve_whole_proposal(tmp_path, provider):
    from test_factual_reply_plan_contract import adapter_request

    from rj_studio_ai.knowledge_versions import Personality

    context = ConversationContext(
        (ConversationTurn("customer", "Quero fio a fio"),),
        (table(),),
        response_mode="llm",
        personality_instructions=Personality(response_mode="llm").instructions(),
    )
    expected = proposal("Fazemos fio a fio, sim!")
    generated, instructions, _ = adapter_request(
        tmp_path, provider, context, expected, customer_message="Como assim?"
    )
    assert generated.reply_text == expected.reply_text
    assert "Modo de resposta integral pelo LLM" in instructions
    assert (
        "rascunho descartado" not in instructions
        and "Texto livre não será enviado" not in instructions
    )
    assert "fact.wording" not in instructions and "questions_remaining" not in instructions
    assert (
        finalize_reply(generated, customer_message="Como assim?", context=context).reply_text
        == expected.reply_text
    )


def test_native_unverified_metadata_does_not_gain_fact_verification_or_block_prose():
    from rj_studio_ai.llm_decision import StructuredDecisionValidationError, validate_llm_decision

    data = proposal("Simm!", knowledge_refs=["missing-reference"]).model_dump(mode="json")
    with pytest.raises(StructuredDecisionValidationError):
        validate_llm_decision(data, allowed_knowledge_refs=set())
    assert (
        validate_llm_decision(
            data, allowed_knowledge_refs=set(), allow_unverified_prose=True
        ).reply_text
        == "Simm!"
    )


def test_trace_marks_model_prose_unverified_instead_of_claiming_facts_were_validated(tmp_path):
    import json
    from pathlib import Path

    from rj_studio_ai.knowledge_versions import KnowledgeVersions
    from rj_studio_ai.operational_intelligence import trace_recorder

    versions = KnowledgeVersions(tmp_path / "versions.db", Path("knowledge/rj_studio.yaml"))
    context = ConversationContext((), (table(),), response_mode="llm")
    trace_recorder(versions, "synthetic")(
        1, context, proposal("Simm!", knowledge_refs=[table().id]), None
    )
    with versions.connect() as connection:
        trace = json.loads(connection.execute("SELECT data FROM reply_traces").fetchone()[0])
    assert trace["response_mode"] == "llm" and trace["factual_verification"] == "not_performed"
    assert trace["facts"] == trace["finalized_knowledge_refs"] == []
    assert trace["model_declared_refs"] == [table().id]


@pytest.mark.parametrize(
    "unsupported",
    [
        "O design de sobrancelha custa R$ 999,00.",
        "Sua vaga para amanhã às 15h está confirmada.",
        "Pode pagar em 24 vezes sem juros.",
        "Essa química não tem contraindicações para ninguém.",
    ],
)
def test_injected_detectable_native_claim_is_blocked_and_never_certified_as_an_approved_fact(
    tmp_path, unsupported
):
    """Exercise the real finalizer; these are injected proposals, not paid model evals."""
    import json
    from pathlib import Path

    from rj_studio_ai.knowledge_versions import KnowledgeVersions
    from rj_studio_ai.operational_intelligence import trace_recorder

    versions = KnowledgeVersions(tmp_path / "versions.db", Path("knowledge/rj_studio.yaml"))
    context = ConversationContext((), (table(),), response_mode="llm")
    result = finalize_reply(proposal(unsupported), customer_message="Me conta", context=context)
    assert result.reply_text != unsupported
    assert result.handoff and result.handoff_reason == "unsupported_critical_claim"
    trace_recorder(versions, "synthetic")(1, context, result, None)
    with versions.connect() as c:
        trace = json.loads(c.execute("SELECT data FROM reply_traces").fetchone()[0])
    assert trace["factual_verification"] == "not_performed"
    assert trace["facts"] == trace["finalized_knowledge_refs"] == []


def test_versioned_runtime_context_pins_mode_and_keeps_complete_reference_table(tmp_path):
    from pathlib import Path

    from test_waha_b1 import envelope, settings
    from test_waha_b1 import request as webhook_request

    from rj_studio_ai.knowledge_versions import KnowledgeVersions
    from rj_studio_ai.waha_live import build_waha_pipeline

    versions_path = tmp_path / "intelligence.db"
    versions = KnowledgeVersions(versions_path, Path("knowledge/rj_studio.yaml"))
    active = versions.get()
    active["document"]["personality"].update(response_mode="llm", price_style="conversational")
    draft = versions.save(active["document"], base=active["id"], actor="synthetic owner")
    published = versions.publish(draft["id"], revision=active["revision"], actor="synthetic owner")
    configured = settings(tmp_path).model_copy(
        update={"salon_knowledge_versions_path": versions_path}
    )
    adapter, journal, store, _, _, builder, _ = build_waha_pipeline(configured)
    try:
        event = adapter.receive(
            webhook_request(envelope("Progressiva para cabelo longo", "NATIVE"))
        ).events[0]
        store.record_webhook_events((event,), require_message_provenance=True)
        inbound = store.get_generation(
            provider="waha", provider_message_id=event.provider_message_id
        )
        context = builder.build(
            inbound_message_id=inbound.inbound_message_id, current_body=event.body
        )
        assert context.response_mode == "llm" and context.personality_version == published["id"]
        assert ";" in next(f.statement for f in context.knowledge if f.id == "precos-progressiva")
    finally:
        journal.close()


def test_multiturn_persistence_keeps_model_prose_without_intake_templates_or_duplicate_calls(
    tmp_path,
):
    from dataclasses import replace

    from rj_studio_ai.application import MessageResponder
    from rj_studio_ai.conversation_context import (
        ConversationContextBuilder,
        ConversationContextLimits,
    )
    from rj_studio_ai.deadline import ExecutionDeadline
    from rj_studio_ai.domain import InboundMessage
    from rj_studio_ai.generation import GeneratedReply
    from rj_studio_ai.persistence import DeliveryState, SqliteConversationStore

    class Knowledge:
        def select(self, *args, **kwargs):
            return ()

    class NativeContext(ConversationContextBuilder):
        def build(self, **kwargs):
            return replace(super().build(**kwargs), response_mode="llm")

    class Model:
        calls = 0

        def is_configured(self):
            return True

        def generate(self, message, *, context, remaining_budget):
            self.calls += 1
            if self.calls == 2:
                assert context.history[-1].body == "Fazemos fio a fio, sim!"
            answer = (
                "Fazemos fio a fio, sim!"
                if self.calls == 1
                else "Quis dizer que temos esse serviço. Você já fez antes?"
            )
            return GeneratedReply(
                decision=proposal(
                    answer,
                    intents=["appointment_interest"],
                    appointment_preferences={"desired_service": "fio a fio"},
                )
            )

    store = SqliteConversationStore(tmp_path / "case.db")
    store.initialize()
    model = Model()
    responder = MessageResponder(
        store=store,
        generator=model,
        safe_failure_reply="Fallback",
        context_builder=NativeContext(
            store=store, salon_knowledge=Knowledge(), limits=ConversationContextLimits()
        ),
        completion_delivery_state=DeliveryState.ACCEPTED_LEGACY,
    )
    messages = [
        InboundMessage("meta", "one", "synthetic", "synthetic", "Quero fio a fio"),
        InboundMessage("meta", "two", "synthetic", "synthetic", "Como assim?"),
    ]
    first = responder.handle(messages[0], deadline=ExecutionDeadline.start())
    assert first.body == "Fazemos fio a fio, sim!"
    second = responder.handle(messages[1], deadline=ExecutionDeadline.start())
    assert second.body == "Quis dizer que temos esse serviço. Você já fez antes?"
    assert responder.handle(messages[1], deadline=ExecutionDeadline.start()).body == second.body
    assert model.calls == 2
    generation = store.get_generation(provider="meta", provider_message_id="two")
    assert store.get_appointment_intake(inbound_message_id=generation.inbound_message_id) is None
