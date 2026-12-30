"""Preserve contact protections when a conditional move or repeated cancellation is vetoed."""

from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_luna_crm76 import move
from test_luna_crm77 import SERVICES, batch, event, search_veto

from rj_studio_ai.livia_pg import crm52

DAY = "2031-03-08"


def verdict(
    case,
    *,
    prior=None,
    scheduled=False,
    calendar=None,
    job=None,
    events=None,
    vote=None,
    proof=None,
    **extra,
):
    if events is None:
        events = {
            "deadline": [],
            "price": [event("query", "cut"), event("choose", "cut", when=DAY, condition="limit")],
            "repeat": [event("withdraw", "cut", when=DAY)],
        }[case]
    row = search_veto(
        dict(
            status="approved",
            events=[e.model_dump() for e in events],
            audit=dict(authorized=case == "repeat", contact=True),
        ),
        slots=False,
    )
    if case == "repeat":
        row["audit"].update(
            decisions={"e0": "unsupported"},
            claims=[dict(category="operation", references=["agenda"])],
        )
    else:
        if case == "deadline":
            row.update(action_allowed="only_consult")
            row["reading"]["agenda"] = dict(
                op="reschedule",
                subject="self",
                visit="appointment",
                services=["cut"],
                start="11:15",
                day=DAY,
                departure="11:30",
                consent=None,
            ) | (job or {})
        if case == "price":
            row["audit"]["references"].append("prices")
            row["audit"].update(claims=[dict(category="price", references=["prices"])])
        if calendar is None:
            calendar = move()
            calendar["offers"][0].update(day=DAY, arrival="11:15", finish="11:45")
        crm52.bind_move_context(row, calendar)
    row.update(extra)

    def execute(sql, params):
        if "care_tasks" in sql:
            found = scheduled
        else:
            assert "agenda_records" in sql and "cancelled" in sql
            found = params == ("old", "owner", DAY, "cut")
        return SimpleNamespace(fetchone=lambda: (1,) if found else None)

    return crm52._search_only_veto(
        SimpleNamespace(execute=execute),
        prior or batch(cancelled_visit="old"),
        row,
        events,
        row["audit"] | (vote or {}),
        row["evidence"]["agenda_proof"] | (proof or {}),
        SERVICES,
    )


@pytest.mark.parametrize("case", ["deadline", "price", "repeat"])
def test_a_denied_operation_grants_no_permission_over_contact(case):
    previous = batch(cancelled_visit="old", blocked=["hair"], hold=["nail"])
    assert verdict(case, prior=previous)
    assert previous.prior == dict(cancelled_visit="old", blocked=["hair"], hold=["nail"])
    assert not verdict(case, scheduled=True)
    assert not verdict(case, prior=batch(cancelled_visit="old", pending=True))
    previous.current["cut"] = dict(stage="requested")
    assert not verdict(case, prior=previous)
    for key, value in [
        ("contact", False),
        ("suspend", True),
        ("identity_confirmed", False),
        ("refusals_respected", False),
        ("removals_confirmed", False),
        ("claims", [dict(category="privacy", references=["agenda"])]),
        ("decisions", {"e0": "customer_decision"}),
        ("references", ["customer"]),
    ]:
        assert not verdict(case, vote={key: value})
    for extra in [
        dict(status="review"),
        dict(reply_review=dict(approved=False)),
        dict(callback_plan=True),
        dict(cancel_return_review=["cut"]),
        dict(field_updates=dict(email=None)),
        dict(proof=dict(completed="cancel")),
        dict(effects_denied=False),
        dict(handoff=True),
    ]:
        assert not verdict(case, **extra)
    for kind in ["callback", "refuse", "uncertain", "revoke", "introduction"]:
        assert not verdict(case, events=[event(kind, "cut")])


@pytest.mark.parametrize("case", ["deadline", "price"])
def test_only_the_current_owners_displayed_move_is_relevant(case):
    for change in [
        dict(id="stale"),
        dict(day="2031-03-09"),
        dict(subject="other"),
        dict(visit="other"),
        dict(stages=[dict(id="hair")]),
        dict(action="book"),
    ]:
        calendar = move()
        calendar["offers"][0].update(day=DAY, arrival="11:15", finish="11:45")
        calendar["offers"][0].update(change)
        assert not verdict(case, calendar=calendar)


def test_do_not_generalize_a_veto_to_a_different_action_or_condition():
    for change in [
        dict(consent="yes"),
        dict(subject="other"),
        dict(start="11:30"),
        dict(departure="11:45"),
        dict(services=["hair"]),
        dict(op="cancel"),
    ]:
        assert not verdict("deadline", job=change)
    assert not verdict("deadline", action_allowed="write")
    assert not verdict("price", vote=dict(claims=[]))
    for change in [
        dict(subject="other"),
        dict(condition=None),
        dict(when=None),
        dict(quote="part"),
    ]:
        choice = event("choose", "cut", when=DAY, condition="limit").model_copy(update=change)
        assert not verdict("price", events=[event("query", "cut"), choice])


def test_repeated_cancellation_requires_the_precise_receipt_and_no_live_interest():
    assert not verdict("repeat", prior=batch())
    assert not verdict("repeat", prior=batch(cancelled_visit="other"))
    assert not verdict("repeat", vote=dict(authorized=False))
    previous = batch(cancelled_visit="old")
    previous.current["hair"] = dict(stage="interest")
    assert not verdict("repeat", prior=previous)
    for change in [
        dict(when=None),
        dict(when="2031-03-09"),
        dict(subject="other"),
        dict(service="nail"),
        dict(condition="conditional"),
        dict(quote="part"),
        dict(field="name"),
    ]:
        assert not verdict(
            "repeat", events=[event("withdraw", "cut", when=DAY).model_copy(update=change)]
        )
