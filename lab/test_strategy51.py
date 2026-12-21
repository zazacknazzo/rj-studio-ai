"""Synthetic contracts for the exact provider request and fact selection."""

import json

import strategy51
from interests import project
from test_experiment import call, lab  # noqa: F401

from rj_studio_ai.conversation_context import ConversationContext
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact


def price(topic, n):
    return SalonKnowledgeFact(
        id="test-" + topic,
        category="price",
        topic=topic,
        status="approved",
        fact_type="operational_commercial",
        statement=f"{topic} custa R$ {n},00.",
        source="sintético",
        reviewed_at="2026-12-10",
        approved_by="fixture",
    )


def test_price_scope():
    a, b = price("mechas", 21), price("corte", 36)
    ctx = ConversationContext(history=(), knowledge=(a,), recent_knowledge=(b,))

    def selection(body):
        return strategy51.select(
            ctx, project([("a", 1, "Quero mechas e corte"), ("b", 2, body)], 2)
        )

    assert not selection("quanto tempo?").knowledge
    assert not selection("quanto tempo?").recent_knowledge
    assert selection("Quanto fica só o corte?").knowledge == (b,)
    assert selection("Quanto fica sem corte?").knowledge == (a,)
    assert selection("Quanto ficam os dois juntos?").knowledge == (a, b)
    assert not selection("Quanto custa a manicure?").knowledge


def test_one_wire_per_turn(lab):  # noqa: F811
    st = call("new", version="V5.1")
    assert st["chats"][0]["version"] == "V5.1"
    for text in ("oi", "quero fazer luzes e corte, talvez escova", "na verdade só corte"):
        prev = st["turns"][-1]["id"] if st["turns"] else ""
        st = call("send", cid=st["cid"], body=text, tid=prev, version="V5.1")
        turn = st["turns"][-1]
        trace = turn["trace"]
        assert "proposal" not in trace
        assert turn["calls"] == 1
        wire = lab.calls[-1]
        assert trace["wire_bytes"] == len(json.dumps(wire, ensure_ascii=False).encode())
        assert wire["input"][-1] == {"role": "user", "content": text}
        assert "informe os valores individuais" not in str(wire)
    assert len(lab.calls) == 3
    assert "interesse corte" in trace["summary"]
    assert "interesse luzes" not in trace["summary"]
    assert lab.calls[0]["input"][0]["content"][0] == lab.calls[1]["input"][0]["content"][0]


def test_new_gate_does_not_spend(lab):  # noqa: F811
    cid = call("new")["cid"]
    row = call("send", cid=cid, body="Posso conversar com alguém da equipe?")["turns"][-1]
    assert row["calls"] == 0 and not lab.calls
    assert row["trace"]["handoff"] == "explicit_human_request"
