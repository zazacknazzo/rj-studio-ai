"""Dates are reviewed as a whole, and every verified service start needs a role."""

import pytest
from test_luna_bindings62 import MOVE, V1, VOTE
from test_luna_followups64 import MOVED, move
from test_luna_two_visits67 import ITINERARY, Desk

from rj_studio_ai.livia_pg import slot_proof as proof

FIRST = "2031-03-14"
SECOND = "2031-03-21"


def test_same_weekday_move_keeps_the_visible_date_labels_and_the_review_order():
    data = dict(
        agenda=dict(visits=[dict(V1, day=FIRST)]),
        result=dict(kind="options", options=[dict(MOVE, day=SECOND)]),
    )
    text = "Sexta, 14/03, às 8h30. Posso mudar para sexta-feira, dia 21 de março, às 15h."
    message, error = proof.bind(text, ["x"], data)
    evidence = dict(data, proposal=dict(message=message, shown=["x"]))
    assert message == text and error
    assert proof.move_labels(evidence) == [
        ("Sexta, 14/03", "current"),
        ("sexta-feira, dia 21 de março", "destination"),
    ]
    ballot = dict(VOTE, clock_roles=["previous", "arrival"], date_roles=["current", "destination"])
    assert not proof.review_offer(error, ballot, evidence)
    expanded = ["current", "current", "destination", "destination"]
    assert not proof.review_offer(error, dict(ballot, date_roles=expanded), evidence)
    for wrong in (["destination", "current"], ["current", "destination"] * 2):
        assert proof.review_offer(error, dict(ballot, date_roles=wrong), evidence)


def test_reversed_parenthesized_dates_are_returned_intact():
    text = "Sexta (21/03) no lugar de 14/03 (sexta)."
    assert proof._paired_dates(text, SECOND, dict(day=FIRST)) == [
        ("Sexta (21/03)", "destination"),
        ("14/03 (sexta)", "current"),
    ]


def test_recorded_move_keeps_one_label_per_component_after_disambiguation():
    text = "A de sexta, 14/03, foi substituída. Agora é sexta-feira, dia 21 de março, às 15h."
    data = move(text)
    last = data["agenda"]["last_operation"]
    last["replaced_slot"]["day"] = FIRST
    last["slot"]["day"] = data["result"]["visits"][0]["day"] = SECOND
    assert proof.move_labels(data) == [
        ("sexta", "current"),
        ("14/03", "current"),
        ("sexta-feira", "destination"),
        ("dia 21 de março", "destination"),
    ]
    ballot = dict(MOVED, date_roles=["current", "current", "destination", "destination"])
    assert not proof.report_error(text, ballot, data)
    assert proof.report_error(text, MOVED, data)


@pytest.mark.parametrize(
    "text, destination",
    [
        ("Sexta às 9h e sexta, 21/03, às 15h.", SECOND),
        ("Sexta, 14/03 e sexta, 14/03.", SECOND),
        ("Sexta, 14/03 e sexta, 21 de maio.", SECOND),
        ("Quinta (14/03) e sexta, 21/03.", SECOND),
        ("14/03 (quinta) e sexta, 21/03.", SECOND),
        ("Quarta, 14/03 e sexta, 19/03.", "2031-03-19"),
    ],
)
def test_unresolved_or_crossed_dates_never_supply_both_roles(text, destination):
    source = dict(day=FIRST)
    assert not proof._date_bindings(text, destination, source)
    assert not proof._paired_dates(text, destination, source)


def test_written_day_month_and_year_are_checked_without_rewriting_the_confirmation():
    slot = dict(MOVE, day=SECOND)
    text = "Sexta, dia 21 de MARÇO de 2031, às 15h."
    assert not proof.confirmation_error(text, slot)
    for wrong in ("28 de março", "21 de maio", "21 de março de 2032", "31 de fevereiro"):
        assert proof.confirmation_error(f"Em {wrong} às 15h.", slot)


@pytest.mark.parametrize("reverse", [False, True])
def test_each_verified_start_requires_its_own_arrival_and_the_existing_visit_claim(reverse):
    desk = Desk()
    desk.first["end"] = 690
    desk.first["items"].append(dict(service="dry", name="Escova", staff="a", start=630))
    option = dict(desk.offer, day=SECOND)
    data = dict(
        agenda=desk.context_for_review() | dict(offers=[], last_shown=[]),
        result=dict(kind="options", requested_day=SECOND, options=[option]),
        reading=dict(agenda=dict(op="slots", subject="self", services=["verb"])),
    )
    new = "Coloração com a Sol disponível para sexta, 21 de março, às 15h."
    text = new + " " + ITINERARY if reverse else ITINERARY + " " + new
    ballot = dict(
        VOTE,
        claims=[*VOTE["claims"], dict(category="visit_status", references=["agenda"])],
        date_roles=["destination", "current"] if reverse else ["current", "destination"],
        clock_roles=["arrival"] * 3,
    )

    def issue(line, vote):
        message, error = proof.bind(line, ["xy1"], data)
        evidence = dict(data, proposal=dict(message=message, shown=["xy1"]))
        return proof.review_offer(error, vote, evidence)

    assert not issue(text, ballot)
    assert not issue(text.replace(" de março", "/03"), ballot)
    assert issue(text, dict(ballot, claims=VOTE["claims"]))
    for roles in (["arrival"] * 2, ["arrival", "other", "arrival"]):
        assert issue(text, dict(ballot, clock_roles=roles))
    for old, wrong in [
        ("10h30", "10h45"),
        ("escova", "design"),
        ("Nara", "Sol"),
        ("14 de março", "14 de maio"),
        ("21 de março", "21 de março de 2032"),
    ]:
        assert issue(text.replace(old, wrong), ballot)
