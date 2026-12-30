"""A lookup is evidence in this turn, independent of permission to write."""

from copy import deepcopy

import pytest
from test_luna_facts77 import calendar, lookup

from rj_studio_ai.livia_pg import dialogue, free_facts


def both(facts):
    original = deepcopy(facts)
    plan = free_facts.planning(facts)
    speech = free_facts.present(facts, None)
    assert facts == original
    assert speech["operation_now"] is None
    assert "agenda" not in speech["reading"]
    return plan, speech


@pytest.mark.parametrize("second_worker", [True, False])
def test_current_search_can_have_a_redundant_worker_filter(second_worker):
    desk = calendar()
    if second_worker:
        desk.add_worker()
    agenda = desk.public()
    staff = [agenda["team"][0]["id"]]
    result = desk.find("09:15", staff=staff)
    command = dict(op="slots", services=["verb"], staff=staff)
    facts = dict(agenda=agenda, result=result, reading=dict(agenda=command))
    for data in both(facts):
        proof = data["result"]
        assert proof["lookup_now"] == "availability" and proof["exact"]
        assert bool(proof.get("staff_filter_redundant")) is not second_worker
        assert dialogue.option_ids(data) == dialogue.option_ids(facts)
    reduced = dict(facts, effects_denied=True, reading=dict(events=[]))
    speech = free_facts.present(reduced, None)
    assert speech["result"]["lookup_now"] == "availability"
    assert speech["search"]["exact_found"] and speech["effects_denied"]
    assert not speech["operation_now"] and "agenda" not in speech["reading"]


def test_lost_start_was_checked_independently_of_the_search_for_other_times():
    desk = calendar()
    (lost,) = desk.find("09:00")["options"]
    desk.previous["shown"] = [lost["id"]]
    assert desk.public()["offers"] == [lost]
    desk.availability.blocks[lost["day"]] = [dict(all=True, start=540, end=585)]
    desk.view["revision"] += 1
    agenda = desk.public()
    assert not agenda["offers"]
    result = desk.find(None)
    for data in both(dict(agenda=agenda, result=result)):
        (prior,) = data["agenda"]["unavailable_offers"]
        assert prior["rechecked_now"] == "exact_composition"
        assert prior["arrival"] == "09:00" and prior["still_available"] is False
        assert "id" not in prior and "command" not in prior
        assert data["result"]["lost_offers_on_requested_day"] == ["09:00"]
        assert data["result"]["exact"] is None
        assert data["result"]["options"][0]["arrival"] == "09:45"
        assert lost["id"] not in dialogue.option_ids(data)


def test_empty_owner_list_after_cancel_survives_without_a_write_or_slot_search():
    agenda = calendar().public()
    agenda["last_operation"] = dict(completed="cancel", cancelled=True)
    facts = dict(agenda=agenda, result=dict(kind="list", visits=[]))
    for data in both(facts):
        assert data["result"]["lookup_now"] == "owner_visits"
        assert data["result"]["visit_count"] == 0
        assert data["agenda"]["owner_visit_state_now"] == "none_upcoming"
        assert "search" not in data
    reduced = dict(agenda=agenda, effects_denied=True)
    for data in both(reduced):
        assert data["agenda"]["owner_visit_state_now"] == "none_upcoming"
        assert "result" not in data and "search" not in data
    agenda["identity"] = dict(source="declared_contact")
    for data in both(reduced):
        assert "owner_visit_state_now" not in data["agenda"]


def test_before_image_never_proves_the_current_owner_list_after_a_write():
    facts = dict(
        agenda=calendar().public(),
        result=dict(kind="receipt", completed="book"),
    )
    data = free_facts.present(facts, None)
    assert data["operation_now"] == "book"
    assert "lookup_now" not in data["result"]
    assert "owner_visit_state_now" not in data["agenda"]


@pytest.mark.parametrize(
    "start,finish,inside",
    [("12:15", "13:15", False), ("13:00", "14:00", True), ("13:15", "14:15", True)],
)
def test_infeasible_start_and_pause_are_distinct_from_an_offer(start, finish, inside):
    desk = calendar()
    desk.worker["skills"][0]["minutes"] = 60
    command = dict(op="slots", services=["verb"])
    facts = dict(
        agenda=desk.public(),
        reading=dict(agenda=command),
        result=desk.find(start, earliest=start, latest=start),
    )
    plan, speech = both(facts)
    for evidence in (plan["result"], speech["search"]):
        assert evidence["hypothetical_start"] == start
        assert evidence["requested_fit"] == dict(impediment="break", finish=finish)
        assert evidence["break_conflict"] == dict(
            start="13:00", end="14:00", starts_in_break=inside
        )
    assert not dialogue.option_ids(speech)


@pytest.mark.parametrize("limit,strict,delta", [("12:45", False, 15), ("13:00", True, 0)])
def test_deadline_difference_is_about_service_end_only(limit, strict, delta):
    plan, speech = both(lookup("12:15", departure=limit, strict_departure=strict))
    for evidence in (plan["result"], speech["search"]):
        assert evidence["finish_minus_limit_minutes"] == delta
        assert evidence["applied_finish_limit"]["operator"] == ("<" if strict else "<=")
        assert "break_conflict" not in evidence
    plan, speech = both(lookup("12:15", departure="13:00"))
    for evidence in (plan["result"], speech["search"]):
        assert "hypothetical_start" not in evidence and "finish_minus_limit_minutes" not in evidence
