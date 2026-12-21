"""The published PG contract, exercised at the HTTP seam without network access."""

import json

import httpx
import pytest
from test_native_quote import salon_context

from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.providers.openai import OpenAIReplyGenerator


def exchange(customer, text, *, duplicate=False):
    requests = []

    def intercept(request):
        requests.append(json.loads(request.content))
        data = Simulator.response(text).json()
        if duplicate:
            data["output"] *= 2
        return httpx.Response(200, json=data)

    generator = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(intercept)),
    )
    ctx = salon_context()
    result = generator.generate(
        InboundMessage("test", "message", "sender", "recipient", customer),
        context=ctx,
        remaining_budget=5,
    )
    (wire,) = requests
    assert wire["text"] == {"format": {"type": "text"}}
    assert wire["model"] == "gpt-6-luna" and wire["reasoning"] == {"effort": "low"}
    assert wire["store"] is False and "tools" not in wire
    assert wire["input"][-1] == dict(role="user", content=customer)
    assert all(field not in str(wire) for field in ("clarification", "intents", "reply_text"))
    assert result.trusted_reply is None
    assert result.decision.model_dump() == dict(reply_text=text, handoff=False, handoff_reason=None)
    return finalize_reply(result.decision, customer_message=customer, context=ctx)


@pytest.mark.parametrize(
    ("customer", "text"),
    [
        ("Só quero saber se tem vaga", "Pra que dia?"),
        ("já falei que era amanhã", "Amanhã de manhã ou à tarde?"),
        ("não consigo mandar foto", "Seu cabelo passa dos ombros?"),
        ("valor do corte feminino?", "O corte feminino tá R$ 102."),
        ("Oi!", "Bom dia!\nTudo bem por aí?"),
        ("E a raiz?", "É de cor ou de progressiva?"),
        ("já tá reservado?", "A reserva ainda não está confirmada."),
    ],
)
def test_prose_survives_verbatim(customer, text):
    accepted = exchange(customer, text)
    assert not accepted.handoff and accepted.reply_text == text


@pytest.mark.parametrize(
    ("customer", "text"),
    [
        ("Me passa pra uma pessoa", "Em que posso ajudar?"),
        ("Tem vaga?", "Já reservei pra você."),
        ("Tem vaga?", "Ainda não tenho uma vaga confirmada, mas reservei pra você."),
        ("viu a foto?", "Analisei sua foto."),
        ("quanto sai o corte feminino?", "O corte feminino custa R$ 62."),
        ("E pra amanhã?", "Conferi a agenda e tem vaga."),
        ("é uma IA?", "Sou humana!"),
    ],
)
def test_text_cannot_authorize_operational_effects(customer, text):
    blocked = exchange(customer, text)
    assert blocked.handoff and text not in blocked.reply_text


@pytest.mark.parametrize("text", [" ", "x" * 801, '{"reply_text":"Oi"}', None])
def test_invalid_prose_retains_usage(text):
    with pytest.raises(GenerationFailure) as failure:
        exchange("oi", text)
    assert failure.value.metric.total_tokens == 0


def test_ambiguous_output_is_never_delivered():
    with pytest.raises(GenerationFailure):
        exchange("oi", "Olá!", duplicate=True)
