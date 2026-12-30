"""Verify adjacent date labels, two-day offers and customer-sourced questions."""

import json

import pytest
from test_luna_bindings62 import MOVE, OPT, V1, VOTE
from test_luna_followups64 import FINISH, offer
from test_luna_review52 import vote

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def evaluate(data, line, ballot):
    shown = ["x"]
    visible, error = proof.bind(line, shown, data)
    ctx = dict(data, proposal=dict(shown=shown, message=visible))
    return visible, proof.review_offer(error, ballot, ctx)


def test_proof_groups_a_number_and_its_weekday_without_ignoring_disagreement():
    data = dict(agenda=dict(visits=[V1]), result=dict(kind="options", options=[MOVE]))
    line = "Está pra quarta, 10/02, às 8h30. Na quinta, 11/02, tenho às [[vaga]]."
    ballot = dict(VOTE, clock_roles=["previous", "arrival"], date_roles=["current", "destination"])
    text, error = evaluate(data, line, ballot)
    assert not error and text == line.replace("[[vaga]]", "15h")
    labels = proof.move_labels(dict(data, proposal=dict(shown=["x"], message=text)))
    assert labels == [("quarta, 10/02", "current"), ("quinta, 11/02", "destination")]
    for bad in [
        line.replace("quarta", "quinta"),
        line.replace("11/02", "10/02"),
        line.replace("8h30", "8h45"),
    ]:
        assert evaluate(data, bad, ballot)[1]
    for bad in (["current"], ["current", "destination", "destination", "destination"]):
        assert evaluate(data, line, dict(ballot, date_roles=bad))[1]


@pytest.mark.parametrize("different", [True, False])
def test_two_independent_dates_must_be_proven_from_the_correct_sources(different):
    first = V1["day"] if different else OPT["day"]
    facts = dict(
        agenda=dict(visits=[] if different else [V1]),
        reading=dict(agenda=dict(op="slots", day=first, start="12:30")),
        result=dict(
            kind="options",
            requested_day=first,
            requested_start="12:30",
            exact=False,
            team_search_truncated=False,
            options=[OPT],
        ),
    )
    prior = (
        "Na quarta, 10/02, às 12h30 não encontrei." if different else "O do dia 10 está mantido."
    )
    line = prior + " Na quinta, 11/02, tenho às [[vaga]]."
    claim = (
        dict(category="search_result", references=["result"])
        if different
        else dict(category="visit_status", references=["agenda"])
    )
    roles = ["requested" if different else "current", "destination"]
    ballot = dict(
        VOTE,
        claims=[*VOTE["claims"], claim],
        date_roles=roles,
        clock_roles=["unmatched", "arrival"] if different else ["arrival"],
    )
    msg, issue = evaluate(facts, line, ballot)
    assert msg == line.replace("[[vaga]]", "15h") and not issue
    for bad in (
        dict(claims=VOTE["claims"]),
        dict(date_roles=roles[::-1]),
        dict(clock_roles=["other"]),
        dict(date_roles=None),
    ):
        assert evaluate(facts, line, dict(ballot, **bad))[1]
    for invalid in (
        line.replace("10", "13"),
        line.replace("quinta", "quarta"),
        line.replace("[[vaga]]", "16h"),
        line.replace("Na quinta", "Às 15h. Na quinta"),
    ):
        assert evaluate(facts, invalid, ballot)[1]
    if different:
        assert evaluate(facts, line.replace("12h30", "12h45"), ballot)[1]
        facts["result"]["team_search_truncated"] = True
    else:
        facts["agenda"]["visits"][0] = dict(V1, status="cancelled")
    assert evaluate(facts, line, ballot)[1]


@pytest.mark.parametrize(
    "excerpt,asked",
    [("que horas eu saio", True), ("quando fica pronto", False), (None, False), ("  ", False)],
)
def test_end_time_question_must_come_from_current_customer(excerpt, asked):
    raw = json.dumps(vote("customer", "agenda", finish_requested=excerpt))
    decision, _ = dialogue._check(
        raw, {"customer", "agenda"}, customer="Quanto que fica e que horas eu saio?"
    )
    assert decision["finish_requested"] is asked


def test_finish_can_coincide_with_a_cited_deadline_but_neither_is_an_arrival():
    line = "Começando às 15h, termina às 16h30. Bem no limite das 16h30."
    facts = offer(line)
    facts["h1"] = dict(role="user", content="Tenho até 16h30 hoje.")
    ballot = dict(
        FINISH,
        clock_roles=["arrival", "departure", "limit"],
        references=["agenda", "h1", "customer"],
    )
    assert not evaluate(facts, line, ballot)[1]
    assert evaluate(facts, line, dict(ballot, finish_requested=False))[1]
    assert evaluate(facts, line, dict(ballot, references=["agenda"]))[1]
    assert evaluate(facts, line.replace("termina às 16h30", "termina às 16h"), ballot)[1]
    assert evaluate(facts, line.replace("limite das 16h30", "limite das 16h45"), ballot)[1]


def test_visit_calendar_is_projected_to_both_readers_without_picking_a_target():
    days = {"2029-01-01": "segunda", "2029-01-08": "segunda", "2029-01-09": "terça"}
    visits = [dict(V1, day=day, id=str(i)) for i, day in enumerate(days)]
    ctx = dict(timeline={}, agenda=dict(visits=visits), clock=dict(dates=[["2028-04-01", 6]]))
    for stage, model in [
        ("reading52", dialogue.Internal),
        ("audit52", dialogue.Verdict),
        ("answer52", dialogue.Answer),
    ]:
        wire = dialogue.wire(stage, model, "", ctx)
        facts = json.loads(wire["input"][0]["content"])
        assert facts["agenda"]["visits"] == visits
        assert facts["clock"] == dict(ctx["clock"], visit_days=days)
    assert "visit_days" not in ctx["clock"]
