import json

import httpx
import pytest
from test_factual_reply_plan_contract import FACTS

from rj_studio_ai.conversation_context import ConversationContext, ConversationTurn
from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.knowledge_versions import Personality
from rj_studio_ai.llm_decision import decision_json_schema
from rj_studio_ai.providers.openai import OpenAIReplyGenerator
from rj_studio_ai.providers.openai_contract import NATIVE_FIELDS, response_request


def context(**changes):
    return ConversationContext(
        (ConversationTurn("customer", "Cabelo longo"),),
        FACTS,
        personality_instructions=Personality(response_mode="llm").instructions(),
        response_mode="llm",
        **changes,
    )


MESSAGE = InboundMessage("synthetic", "one", "synthetic", "synthetic", "Qual o preço?")


def wire(ctx, optimized=True):
    return response_request(
        MESSAGE,
        ctx,
        model="gpt-6.1-sol",
        reasoning_effort="low",
        max_output_tokens=1024,
        optimize_native=optimized,
    )


def test_native_payload_preserves_history_personality_all_fact_fields_and_core_gates():
    ctx = context()
    before, after = wire(ctx, False), wire(ctx)
    developer = after["input"][0]
    assert developer["role"] == "developer" and "instructions" not in after
    block = developer["content"][0]
    assert ctx.personality_instructions in block["text"]
    assert block["prompt_cache_breakpoint"] == {"mode": "explicit"}
    assert after["prompt_cache_options"] == {"mode": "explicit"}
    rows = json.loads(block["text"].split("mandatory_policy_ids):\n", 1)[1])
    assert rows == [
        [
            f.id,
            f.category.value,
            f.topic,
            f.fact_type.value,
            f.statement,
            f.requires_human_consultation,
            sorted(f.mandatory_policy_ids),
        ]
        for f in FACTS
    ]
    assert after["input"][1:] == before["input"]
    assert after["model"] == before["model"] and after["reasoning"] == before["reasoning"]
    assert after["max_output_tokens"] == 1024 and after["store"] is False
    assert set(after["text"]["format"]["schema"]["properties"]) == NATIVE_FIELDS
    assert len(json.dumps(after)) < len(json.dumps(before)) * 0.65
    assert "Não pode executar reserva" in block["text"]
    assert "Use reply_parts=" not in block["text"]


def test_incomplete_history_warning_does_not_invalidate_stable_approved_prefix():
    normal = wire(context())["input"][0]
    incomplete = wire(context(history_may_be_incomplete=True))["input"]
    assert incomplete[0] == normal
    assert "pode estar incompleto" in incomplete[1]["content"]


def test_constrained_and_frozen_eval_request_keep_existing_contract():
    constrained = ConversationContext((), FACTS)
    assert wire(constrained) == wire(constrained, False)
    assert wire(context(), False)["text"]["format"]["schema"] == decision_json_schema()


@pytest.mark.parametrize("handoff", [False, True])
def test_runtime_decodes_compact_native_response_without_changing_advisory_handoff(handoff):
    requests = []
    proposal = {
        "intents": ["human_request" if handoff else "price"],
        "reply_text": "Resposta sintética.",
        "uncertainty": "low",
        "handoff": handoff,
        "handoff_reason": "Pedido de humano" if handoff else None,
        "next_action": "request_human_attention" if handoff else "answer_only",
    }

    def transport(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "model": "gpt-6.1-sol",
                "service_tier": "default",
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": json.dumps(proposal)}],
                    }
                ],
                "usage": {
                    "input_tokens": 100,
                    "output_tokens": 20,
                    "total_tokens": 120,
                    "input_tokens_details": {"cached_tokens": 10, "cache_write_tokens": 0},
                },
            },
        )

    generator = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(transport)),
    )
    result = generator.generate(MESSAGE, context=context(), remaining_budget=5)
    assert requests == [wire(context())]
    assert result.decision.reply_text == proposal["reply_text"]
    assert result.decision.handoff is handoff and result.decision.surface == "agentic"
    assert not result.decision.reply_parts and not result.decision.knowledge_refs
    assert result.decision.appointment_preferences is None


def test_native_output_cannot_smuggle_legacy_metadata_or_operations():
    from rj_studio_ai.llm_decision import StructuredDecisionValidationError
    from rj_studio_ai.providers.openai_contract import native_proposal

    with pytest.raises(StructuredDecisionValidationError):
        native_proposal({"reply_text": "ok", "appointment_preferences": {"confirmed": True}})
