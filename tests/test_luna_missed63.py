"""A failed exact search may be explained in the same reply as the alternatives."""

from copy import deepcopy

import pytest
from test_luna_bindings62 import OPT, VOTE

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def data():
    return dict(
        agenda=dict(visits=[]),
        reading=dict(agenda=dict(op="slots", day=OPT["day"], services=["b"], start="13:00")),
        result=dict(
            kind="options",
            exact=False,
            requested_day=OPT["day"],
            requested_start="13:00",
            team_search_truncated=False,
            options=[
                deepcopy(OPT),
                dict(
                    OPT,
                    id="y",
                    arrival="17:30",
                    finish="19:00",
                    stages=[dict(OPT["stages"][0], at="17:30")],
                ),
            ],
        ),
    )


SCOPE = dict(
    VOTE,
    clock_roles=["unmatched", "arrival", "arrival"],
    claims=[*VOTE["claims"], dict(category="search_result", references=["result"])],
)
LINE = "Não achei às 13h. Consigo às [[vaga]]."


def evaluate(context, ballot, text=LINE):
    shown = ["x", "y"]
    visible, issue = proof.bind(text, shown, context)
    facts = dict(context, proposal=dict(message=visible, shown=shown))
    return visible, issue, proof.review_offer(issue, ballot, facts)


@pytest.mark.parametrize("line", [LINE, LINE.replace("[[vaga]]", "15h ou 17h30")])
def test_negative_answer_and_actual_arrivals_are_distinct(line):
    visible, issue, problem = evaluate(data(), SCOPE, line)
    assert visible == "Não achei às 13h. Consigo às 15h ou 17h30."
    assert issue and not problem
    facts = dict(
        data(),
        proposal=dict(message=visible, shown=["x", "y"]),
        phase="reply",
        customer="Tenho só a tarde.",
    )
    assert not dialogue.operational_error(SCOPE, facts)


@pytest.mark.parametrize(
    "override",
    [
        dict(claims=VOTE["claims"]),
        dict(claims=SCOPE["claims"][1:]),
        dict(clock_roles=["arrival"] * 3),
        dict(clock_roles=["unmatched", "arrival"]),
        dict(clock_roles=["arrival", "unmatched", "arrival"]),
        dict(clock_roles=["limit", "arrival", "arrival"]),
        dict(clock_roles=None),
    ],
)
def test_neither_approval_nor_matching_numbers_alone_are_sufficient(override):
    assert evaluate(data(), dict(SCOPE, **override))[2]


@pytest.mark.parametrize(
    "override",
    [
        dict(requested_day="2027-02-12"),
        dict(requested_start="12:45"),
        dict(exact=True),
        dict(exact=None),
        dict(team_search_truncated=True),
    ],
)
def test_only_the_exact_search_attempt_can_support_the_negative(override):
    context = data()
    context["result"].update(override)
    assert evaluate(context, SCOPE)[2]


def test_no_crossing_or_inventing_times():
    for line in [
        LINE.replace("13h", "12h"),
        LINE.replace("13h", "15h"),
        LINE.replace("[[vaga]]", "17h30 e 15h"),
        LINE.replace("[[vaga]]", "15h ou 16h30"),
    ]:
        assert evaluate(data(), SCOPE, line)[2]
    for field, value in (("start", "12:45"), ("day", None), ("op", "list")):
        ctx = deepcopy(data())
        ctx["reading"]["agenda"][field] = value
        assert evaluate(ctx, SCOPE)[2]


@pytest.mark.parametrize(
    "origin", ["Dia 10 sua visita continua marcada.", "Dia 10 sua visita continua às 8h30."]
)
def test_one_visit_can_have_multiple_transfer_options(origin):
    from test_luna_bindings62 import V1

    context = data()
    context["agenda"] = dict(visits=[dict(V1, stages=[dict(OPT["stages"][0], at="08:30")])])
    for o in context["result"]["options"]:
        o.update(action="reschedule", visit=V1["id"])
    line = origin + " Dia 11 não achei às 13h. Tenho às [[vaga]]."
    roles = (["previous"] if "8h30" in origin else []) + SCOPE["clock_roles"]
    ballot = dict(SCOPE, clock_roles=roles, date_roles=["current", "destination"])
    text, issue, error = evaluate(context, ballot, line)
    assert issue and not error and "[[" not in text
    assert evaluate(context, dict(ballot, date_roles=["destination", "current"]), line)[2]
    assert evaluate(context, ballot, line.replace("Dia 10", "Dia 12"))[2]
    context["result"]["options"][1]["visit"] = "other"
    assert evaluate(context, ballot, line)[2]
