"""Calendar assertions stay bound across punctuation, owners and multiple days."""

import pytest

from rj_studio_ai.livia_pg import slot_proof as proof

V1 = dict(
    id="v1",
    day="2027-02-10",
    stages=[dict(id="a", service="Penteado", professional="Vera", at="08:30")],
    finish="09:30",
)
V2 = dict(
    id="v2",
    day="2027-02-11",
    stages=[dict(id="b", service="Tonalização", professional="Iara", at="15:00")],
    finish="16:30",
)
OPT = dict(V2, id="x", action="book", arrival="15:00")
MOVE = dict(
    OPT, action="reschedule", visit="v1", stages=[dict(V1["stages"][0], at="15:00")], finish="16:00"
)
VOTE = dict(
    claims=[dict(category="appointment_slot", references=["result"])],
    references=["result", "agenda"],
)


@pytest.mark.parametrize("date", ["11/02", "11/02/27", "11/02/2027"])
def test_date_does_not_consume_the_next_time(date):
    line = f"Na quinta, {date}: 15h."
    assert proof.review_clocks(line) == ["15:00"]
    assert proof.bind(line, ["x"], dict(result=dict(kind="options", options=[OPT]))) == (line, None)


def test_each_professional_is_checked_against_the_stage():
    both = dict(V1, stages=V1["stages"] + [V2["stages"][0]], finish="16:30")
    line = "Penteado com a Vera às 8h30 e Tonalização com a Iara às 15h."
    assert proof.confirmation_error(line, both) is None
    for changed in (
        line.replace("Iara", "Vera"),
        line.replace("Vera", "Iara"),
        line.replace("15h", "14h"),
    ):
        assert proof.confirmation_error(changed, both)


@pytest.mark.parametrize("source", ["h1", "h2", "customer", None])
def test_deadlines_quoted_from_a_previous_message_need_the_actual_user_source(source):
    data = dict(
        result=dict(kind="options", options=[OPT]),
        h1=dict(role="user", content="Preciso sair antes das 16h50."),
        h2=dict(role="assistant", content="16h50."),
        customer="E se eu fizer só a cor?",
    )
    text = "Pode vir às 15h, termina às 16h30. Dá tempo antes das 16h50."
    line, problem = proof.bind(text, ["x"], data)
    assert problem
    evidence = dict(data, proposal=dict(shown=["x"], message=line))
    vote = dict(VOTE, clock_roles=["arrival", "departure", "limit"], references=["result", source])
    assert (proof.review_offer(problem, vote, evidence) is None) == (source == "h1")
    for other in ("16h10", "17h10"):
        bad = text.replace("16h50", other)
        line, issue = proof.bind(bad, ["x"], data)
        assert issue and proof.review_offer(
            issue, vote, dict(evidence, proposal=dict(shown=["x"], message=line))
        )


def test_old_day_with_existing_arrival_and_destination_can_both_be_visible():
    text = "Já está marcado dia 10 às 8h30. Dá pra mudar pro dia 11 às 15h."
    data = dict(agenda=dict(visits=[V1]), result=dict(kind="options", options=[MOVE]))
    vote = dict(VOTE, clock_roles=["previous", "arrival"], date_roles=["current", "destination"])
    message, problem = proof.bind(text, ["x"], data)
    evidence = dict(data, proposal=dict(shown=["x"], message=message))
    assert problem and not proof.review_offer(problem, vote, evidence)
    for override in (
        dict(date_roles=["destination", "current"]),
        dict(clock_roles=["arrival", "arrival"]),
        dict(references=["result"]),
    ):
        assert proof.review_offer(problem, dict(vote, **override), evidence)


@pytest.mark.parametrize(
    "a,b,ok",
    [
        ("[[inicio:2]]", "[[inicio:1]]", True),
        ("[[inicio]]", "[[inicio]]", True),
        ("[[inicio:1]]", "[[inicio:2]]", False),
        ("[[inicio:2]]", "[[inicio:2]]", False),
        ("[[inicio:3]]", "[[inicio:1]]", False),
    ],
)
def test_list_in_any_order_with_a_separate_binding_per_day(a, b, ok):
    line = f"11/02 às {a}.\n10/02 às {b}."
    data = dict(result=dict(kind="list", visits=[V1, V2]), proposal=dict(shown=[]), authored=line)
    vote = dict(claims=[dict(category="visit_status", references=["result"])])
    text, error = proof.bind(line, [], data)
    assert (error is None) == ok
    if ok:
        assert text == "11/02 às 15h.\n10/02 às 8h30."
        assert proof.report_error(text, vote, data) is None
        assert proof.report_error(text.replace("15h", "17h"), vote, data)
