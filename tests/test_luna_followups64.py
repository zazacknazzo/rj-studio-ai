"""Let the reviewer read a follow-up, and prove its dates against live data."""

import pytest
from test_luna_bindings62 import OPT, V1, V2

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def fields(data):
    audit = dialogue.wire("audit52", dialogue.Verdict, "", data)
    return audit["text"]["format"]["schema"]["properties"]


def offer(text, **kwargs):
    return dict(
        agenda=dict(offers=[OPT], last_shown=["x"], **kwargs),
        reading=dict(groups=[["b"]], agenda=None),
        proposal=dict(shown=["x"], message=text),
    )


FINISH = dict(
    clock_roles=["departure"],
    finish_requested=True,
    claims=[dict(category="appointment_slot", references=["agenda"])],
)


def test_previous_choice_can_answer_a_question_without_another_search():
    text = "Você termina às 16h30."
    data = offer(text)
    assert "finish_requested" in fields(data)
    visible, problem = proof.bind(text, ["x"], data)
    assert visible == text and problem
    assert not proof.review_offer(problem, FINISH, data)
    assert not dialogue.operational_error(FINISH, data)
    for bad in (
        dict(finish_requested=False),
        dict(claims=[]),
        dict(clock_roles=["arrival"]),
        dict(clock_roles=["duration"]),
        dict(clock_roles=["departure", "departure"]),
    ):
        assert proof.review_offer(problem, dict(FINISH, **bad), data)
    assert proof.review_offer(None, dict(FINISH, finish_requested=False), data)
    data["agenda"]["last_shown"].append("y")
    assert "finish_requested" not in fields(data)
    assert proof.review_offer(problem, FINISH, data)


@pytest.mark.parametrize(
    "text",
    [
        "Até 16h.",
        "Dia 10 às 16h30.",
        "Termina às 16h30 ou às 16h35.",
        "Termina às 16h30, antes das 16h30.",
        "Termina às 16h30 ou na sexta.",
    ],
)
def test_finish_review_does_not_certify_unrelated_facts(text):
    data = offer(text)
    _, error = proof.bind(text, ["x"], data)
    assert error and proof.review_offer(error, FINISH, data)


def move(text):
    last = dict(
        completed="reschedule",
        status="confirmed",
        finish="16:30",
        slot=dict(day=V2["day"], stages=[dict(at="15h00", professional="Iara")]),
        replaced_slot=dict(day=V1["day"], start="08:30", finish="09:30"),
    )
    return dict(
        agenda=dict(last_operation=last),
        result=dict(kind="list", visits=[dict(V2, status="confirmed")]),
        proposal=dict(shown=[], message=text),
    )


MOVED = dict(
    date_roles=["current", "destination"],
    clock_roles=["arrival"],
    claims=[
        dict(category="operation", references=["agenda"]),
        dict(category="visit_status", references=["result"]),
    ],
)
TEXT = "A do dia 10 foi substituída. Agora é dia 11 às 15h."


@pytest.mark.parametrize("claim", [None, "reschedule"])
def test_explain_the_replaced_day_with_both_sources(claim):
    data = move(TEXT)
    assert "date_roles" in fields(data)
    vote = dict(MOVED, booking_claim=claim)
    assert not proof.report_error(TEXT, vote, data)
    assert not dialogue.operational_error(vote, data)
    for bad in (
        dict(date_roles=["destination", "current"]),
        dict(claims=MOVED["claims"][:1]),
        dict(claims=MOVED["claims"][1:]),
        dict(clock_roles=["previous"]),
    ):
        assert proof.report_error(TEXT, dict(vote, **bad), data)
    text = "Mudou do dia 10 às 8h30 para o dia 11 às 15h."
    assert not proof.report_error(text, dict(vote, clock_roles=["previous", "arrival"]), move(text))


@pytest.mark.parametrize("bad", ["dia 12", "dia 10 às 15h", "dia 11 às 16h", "dia 11 às 8h30"])
def test_explanation_cannot_invent_the_original_or_move_the_new_visit(bad):
    text = (
        TEXT.replace("dia 10", "dia 12") if bad == "dia 12" else TEXT.replace("dia 11 às 15h", bad)
    )
    assert proof.report_error(text, MOVED, move(text))


@pytest.mark.parametrize(
    "changes", [dict(finish="17:00"), dict(status="cancelled"), dict(stages=V1["stages"])]
)
def test_no_reuse_of_receipt_for_other_visits(changes):
    data = move(TEXT)
    data["result"]["visits"][0].update(changes)
    assert not proof.move_labels(data)
    assert proof.report_error(TEXT, MOVED, data)
