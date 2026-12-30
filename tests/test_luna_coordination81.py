"""A second reading cannot authorize a write or change the author's words."""

import json

import pytest
from test_luna_free73 import OK, PLAN
from test_luna_identity54 import action
from test_luna_review52 import FACTS, answer, data, vote
from test_luna_two_visits67 import ACCEPT, PAIR, Desk

from rj_studio_ai.livia_pg import dialogue, free_coordination, free_reply

LOOK = dict(PLAN, goal="availability", agenda=None)
WRITE = dict(PLAN, goal="book", agenda=action())
RECONSIDER = dict(goal="book", reconsider=True)
ALLOW = vote("customer", "agenda", action_allowed="book")


def attempt(monkeypatch, *stages, message=ACCEPT):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    desk = Desk()
    calls = []

    def call(stage, wire):
        calls.append((stage, wire))
        if len(calls) <= 4:
            assert not desk.calls
        return json.dumps(stages[len(calls) - 1]), None

    row = dialogue.converse(
        company="ficticia",
        version="5",
        facts=FACTS,
        voice={},
        history=[],
        message=message,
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
    return row, desk, calls


def test_second_reading_keeps_original_evidence_and_requires_authorization(monkeypatch):
    row, desk, calls = attempt(
        monkeypatch, LOOK, RECONSIDER, WRITE, ALLOW, answer(PAIR), dict(OK, reported="book")
    )
    assert [s for s, _ in calls] == [
        "generation",
        "audit",
        "generation",
        "audit",
        "correction",
        "reaudit",
    ], row
    first, check, new, binding, writer, review = [w for _, w in calls]
    assert first["input"] == new["input"]
    assert "goal" in first["text"]["format"]["schema"]["required"]
    assert data(check)["phase"] == "coordination" and data(check)["customer"] == ACCEPT
    assert "proposal" not in data(check)
    assert data(binding)["reading"]["agenda"]["op"] == "book"
    assert data(writer)["result"]["completed"] == "book"
    assert row["coordination"] == dict(initial="availability", revised="book", **RECONSIDER)
    assert desk.calls == [("book", True)]
    assert row["final"] == row["original"] == PAIR
    assert data(review)["proposal"] == answer(PAIR)


def test_replan_does_not_override_independent_denial(monkeypatch):
    row, desk, calls = attempt(
        monkeypatch,
        LOOK,
        RECONSIDER,
        WRITE,
        vote("customer", "agenda", issue="Sem aceite.", action_allowed="only_consult"),
        answer("Qual dia?"),
        OK,
        message="Só queria ver os horários.",
    )
    assert ("book", True) not in desk.calls
    assert data(calls[3][1])["reading"]["agenda"]["op"] == "book"
    assert not row.get("committed")


def test_agreement_does_not_repeat_the_plan(monkeypatch):
    msg = "Qual dessas opções você prefere?"
    row, desk, calls = attempt(
        monkeypatch,
        LOOK,
        dict(goal="availability", reconsider=False),
        vote("customer"),
        answer(msg),
        OK,
    )
    assert row["final"] == msg
    assert not desk.calls
    assert len(calls) == 5
    assert "revised" not in row["coordination"]


@pytest.mark.parametrize(
    "plan",
    [
        WRITE,
        dict(LOOK, agenda=dict(op="cancel")),
        dict(LOOK, cancel_scope={"decision": "cancel"}),
        dict(LOOK, agenda=dict(op="slots", subject="other")),
        dict(LOOK, events=[None]),
        dict(LOOK, events=[dict(kind="refusal", subject="self")]),
        dict(LOOK, agenda=1),
    ],
)
def test_skips_sensitive_or_unambiguous_actions(plan):
    raw, goal = free_coordination.unpack(json.dumps(plan))
    assert free_coordination.check_wire(raw, goal, {"visits": [{}]}, []) is None


def test_skip_unanswered_and_large_context():
    raw, goal = free_coordination.unpack(json.dumps(LOOK))
    assert free_coordination.check_wire(raw, goal, {"unanswered": ["h0"]}, []) is None
    assert (
        free_coordination.check_wire(raw, goal, {"visits": [{}]}, [dict(content="a" * 33000)])
        is None
    )


@pytest.mark.parametrize("reason", ["information", "other", "unclear"])
def test_empty_cancel_scope_does_not_mask_an_ordinary_consultation(reason):
    raw, goal = free_coordination.unpack(json.dumps(dict(LOOK, cancel_scope={"no_order": reason})))
    check = free_coordination.check_wire(
        raw, goal, {"visits": [{}]}, [dict(content="E no dia seguinte?")]
    )
    assert bool(check) == (reason != "unclear")


@pytest.mark.parametrize(
    "lost,shown,needed", [(False, True, False), (True, True, True), (False, False, True)]
)
def test_existing_timing_proof_avoids_extra_read_only_on_current_delivery(lost, shown, needed):
    raw, goal = free_coordination.unpack(json.dumps(LOOK))
    evidence = dict(
        offers=[dict(id="opt", finish="12:15")],
        last_shown=["opt"] if shown else [],
        visits=[],
        unavailable_offers=[{}] if lost else [],
    )
    check = free_coordination.check_wire(raw, goal, evidence, [dict(content="Saio até 12h15?")])
    assert bool(check) == needed


def test_matching_search_goes_straight_to_the_required_audit():
    raw, goal = free_coordination.unpack(
        json.dumps(dict(LOOK, agenda={"op": "slots", "subject": "self"}))
    )
    assert free_coordination.check_wire(raw, goal, {"visits": [{}]}, []) is None


@pytest.mark.parametrize("limit", [dict(departure="11:30"), dict(condition="se couber")])
def test_constrained_search_keeps_the_operation_vote_but_skips_optional_rereading(limit):
    job = dict(op="slots", subject="self", visit="v", **limit)
    raw, goal = free_coordination.unpack(json.dumps(dict(LOOK, goal="reschedule", agenda=job)))
    assert free_coordination.check_wire(raw, goal, {"visits": [{}]}, []) is None
