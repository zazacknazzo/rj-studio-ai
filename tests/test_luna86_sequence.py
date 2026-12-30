"""Sequence disagreements go to a model before a new search can replace an offer."""

import json

import pytest

from rj_studio_ai.livia_pg import free_coordination


@pytest.mark.parametrize(
    "order,decision,day,check",
    [
        (["tail", "head"], "other", "2033-01-05", True),
        (["tail", "head"], "changes", "2033-01-05", False),
        (["head", "tail"], "other", "2033-01-05", False),
        (["head"], "other", "2033-01-05", False),
        (["tail", "head"], "other", "2033-01-06", False),
    ],
)
def test_sequence_review_checks_the_proposal_without_rewriting_it(order, decision, day, check):
    proposal = dict(op="slots", subject="self", day=day, services=order)
    raw = json.dumps(
        dict(agenda=proposal, visit_reply=dict(decision=decision, time_scope="specific_stage"))
    )
    offer = dict(id="opt", day="2033-01-05", stages=[dict(id="head"), dict(id="tail")])
    turns = [dict(content="E a que horas começa o cabelo?")]
    wire = free_coordination.check_wire(raw, "availability", dict(offers=[offer]), turns)
    assert bool(wire) == check
    if wire:
        frame = json.loads(wire["input"][0]["content"])
        assert frame["proposed"] == proposal
        assert frame["agenda"]["offers"] == [offer]
        assert frame["customer"] == turns[0]["content"]
        assert frame["phase"] == "coordination"


def test_truncated_initial_offer_gets_one_new_read_before_any_effect(monkeypatch):
    from test_luna_coordination81 import ACCEPT, ALLOW, FACTS, OK, PAIR, WRITE, Desk, answer
    from test_luna_exhaustion62 import stopped

    from rj_studio_ai.livia_pg import dialogue, free_reply

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    desk = Desk()
    calls = []
    stages = [None, WRITE, ALLOW, answer(PAIR), dict(OK, reported="book")]

    def call(stage, wire):
        calls.append((stage, wire))
        if len(calls) <= 3:
            assert not desk.calls
        if len(calls) == 1:
            raise stopped()
        return json.dumps(stages[len(calls) - 1]), None

    row = dialogue.converse(
        company="ficticia",
        version="5",
        facts=FACTS,
        voice={},
        history=[],
        message=ACCEPT,
        call=call,
        source="simulation",
        current=lambda: True,
        intake=False,
        timestamps=[],
        pending_request=None,
        zone="America/Sao_Paulo",
        tools=desk,
        reply_protocol=free_reply,
    )
    original, retry = (wire for _, wire in calls[:2])
    assert retry["instructions"] != original["instructions"]
    assert original == dict(retry, instructions=original["instructions"])
    assert len(calls) == 5 and row["plan_truncated"] and row["final"] == PAIR
    assert desk.calls == [("book", True)]
