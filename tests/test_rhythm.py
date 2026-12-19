from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from test_commercial import CTX, INPUT, PARTS, PAYLOAD, finalize
from test_ycloud_batching import receive, runtime  # noqa: F401

from rj_studio_ai.rhythm import pause_seconds, quiet_seconds, validated_bubbles


def test_conditional_price_and_one_question():
    result = finalize(PAYLOAD)
    assert validated_bubbles(result, context=CTX, message=INPUT) == tuple(PARTS)
    for cap in (1, True, 4):
        assert validated_bubbles(
            result, context=replace(CTX, segment_limit=cap), message=INPUT
        ) == (result.reply_text,)
    assert (
        validated_bubbles(
            finalize(dict(PAYLOAD, segments=["Já marquei!", "Qual é o bairro?"])),
            context=CTX,
            message=INPUT,
        )
        == ()
    )


@pytest.mark.parametrize(
    "parts",
    [
        ["A entrega parte de R$ 17,00.", "O preço depende de avaliação."],
        ["A entrega parte de R$", "17,00 e depende de avaliação."],
        ["Oi!", "Qual é o bairro?"],
        ["A primeira opção é simples.", "Mas tem uma ressalva."],
        ["Me conta mais.", "Me conta mais!"],
        ["Qual o bairro?", "Qual o período?"],
        ["A primeira opção é simples.", "A segunda é flexível.", "Qual prefere?"],
    ],
)
def test_fallback_never_reorders_or_splits(parts):
    result = finalize(dict(PAYLOAD, segments=parts))
    assert not result.handoff
    assert validated_bubbles(result, context=CTX, message=INPUT) == (" ".join(parts),)


def test_exceptional_three_and_rhythm():
    parts = [
        "Você quer comparar as duas opções antes de decidir.",
        "Posso organizar as diferenças pelo que for mais importante para você.",
        "Qual é a sua prioridade?",
    ]
    result = finalize(dict(PAYLOAD, segments=parts))
    assert validated_bubbles(result, context=CTX, message=INPUT) == tuple(parts)
    assert (
        0.5 <= pause_seconds(elapsed=1, urgent=True) < pause_seconds(elapsed=1, urgent=False) <= 1.5
    )
    assert pause_seconds(elapsed=3, urgent=False) == 0


def test_complete_open_controls():
    assert quiet_seconds("Qual o endereço?") == 1
    assert quiet_seconds("urgente") == 0
    assert quiet_seconds("sexta*") == 1
    assert all(4 <= quiet_seconds(x) <= 7 for x in ("Oii", "queria saber", "e com", "Sábado"))


def test_adaptive_batch_uses_durable_leader(runtime):  # noqa: F811
    _, app, _, _ = runtime
    store = app.state.store
    store.commercial = True
    now = datetime.now(UTC)

    def at(t):
        return now + timedelta(seconds=t)

    burst = ("Oii", "queria saber", "quanto tá a progressiva", "cabelo bem grande")
    for i, t in enumerate([0, 2.4, 5, 5.95]):
        receive(app, burst[i], f"frag-{i}", at=at(t))
        assert not store.list_pending_generations(now=at(t + 0.2))
    assert not store.list_pending_generations(now=at(6.99))
    (pending,) = store.list_pending_generations(now=at(7))
    inbound = store.load_recoverable_inbound_message(inbound_message_id=pending.inbound_message_id)
    assert store.claim_generation(inbound).inbound_body == "\n".join(burst)


def test_neutral_turn_uses_one_short_pause_without_splitting_a_slow_opening():
    assert quiet_seconds("Quero conhecer os planos") == 1.15
    assert quiet_seconds("Queria saber") > 4
