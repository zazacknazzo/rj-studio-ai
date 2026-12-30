"""Time-window evidence for the tool reviewer, author and independent reviewer."""

from copy import deepcopy

import pytest
from test_luna_facts77 import calendar, lookup

from rj_studio_ai.livia_pg import free_facts


@pytest.mark.parametrize(
    "strict,field,operator,found",
    [(False, "required_finish_by", "<=", True), (True, "required_finish_before", "<", False)],
)
def test_only_the_inclusive_service_finish_fits_an_equal_deadline(strict, field, operator, found):
    facts = lookup("17:45", departure="18:30", strict_departure=strict)
    facts["reading"]["agenda"].update(op="slots", departure="18:30", strict_departure=strict)
    original = deepcopy(facts)
    proposal = free_facts.planning(facts)
    reviewed = proposal["reading"]["agenda"]
    assert reviewed[field] == "18:30" and "strict_departure" not in reviewed
    speech = free_facts.present(facts, None)
    for evidence in (proposal["result"], speech["search"]):
        assert evidence["applied_finish_limit"] == dict(
            required=True, operator=operator, time="18:30"
        )
        assert evidence["deadline_inclusive"] is found
    assert speech["search"]["exact_found"] is found
    assert original == facts


def test_required_deadline_excludes_a_still_visible_offer_even_after_a_plan_veto():
    facts = lookup("18:00", earliest="18:00", latest="18:00", departure="18:30")
    facts["reading"]["agenda"].update(op="slots", departure="18:30", strict_departure=False)
    offer = lookup("18:00")["result"]["options"][0]
    facts["agenda"]["offers"] = [offer]
    evidence = free_facts.planning(facts)
    assert evidence["agenda"]["current_offer_times"]
    assert evidence["agenda"]["finish_scope"] == "estimated_service_end"
    assert evidence["result"]["requested_fit"] == dict(impediment="deadline", finish="18:45")
    assert not evidence["result"]["prior_offer_deadline"]["meets_deadline"]
    reduced = dict(facts, reading=dict(events=[]), effects_denied=True)
    speech = free_facts.present(reduced, None)
    assert speech["search"]["applied_finish_limit"]["time"] == "18:30"
    assert speech["result"]["options"] == []
    assert "agenda" not in speech["reading"] and not speech["operation_now"]


@pytest.mark.parametrize("exact", [True, False])
def test_break_at_a_lower_bound_is_distinct_from_an_exact_start(exact):
    facts = lookup("12:30" if exact else None, earliest="12:30")
    speech = free_facts.present(facts, None)
    for result in (free_facts.planning(facts)["result"], speech["search"]):
        assert result["options_scope"] == "sample"
        if exact:
            assert result["alternatives_only"] and result["requested_fit"]["impediment"] == "break"
            assert "boundary_fit" not in result
        else:
            assert result["boundary_fit"] == dict(at="12:30", impediment="break", finish="13:15")
            assert "requested_fit" not in result and "alternatives_only" not in result
    assert speech["search"]["exact_found"] is (False if exact else None)
    assert speech["result"]["options"][0]["arrival"] == "14:00"


@pytest.mark.parametrize("gap", [0, 60])
def test_stage_ends_are_proven_and_only_positive_waits_are_pauses(gap):
    team = [dict(id="a", minutes={"colour": 210}), dict(id="b", minutes={"nails": 45})]
    option = dict(
        action="book",
        day="2027-01-22",
        arrival="09:00",
        finish="14:15" if gap else "13:15",
        stages=[
            dict(id="colour", staff="a", at="09:00"),
            dict(id="nails", staff="b", at="13:30" if gap else "12:30"),
        ],
    )
    facts = dict(
        agenda=dict(visits=[], team=team, offers=[option]),
        result=dict(kind="options", options=[option]),
    )
    original = deepcopy(facts)
    for data in (free_facts.planning(facts), free_facts.present(facts, None)):
        for slot in (data["result"]["options"][0], data["agenda"]["offers"][0]):
            first = slot["stages"][0]
            assert first["finish"] == "12:30"
            assert bool(slot.get("contiguous_stages")) is (gap == 0)
            assert first.get("gap_after_minutes", 0) == gap
    assert facts == original


def test_a_pause_in_an_explicit_gap_does_not_cross_either_service():
    agenda = calendar().public()
    agenda["team"] = [dict(id="a", minutes={"colour": 60, "nails": 45})]
    facts = dict(
        agenda=agenda,
        result=dict(kind="options", requested_start="12:00", exact=False, options=[]),
        reading=dict(agenda=dict(op="slots", services=["colour", "nails"], offsets=[])),
    )
    search = free_facts.present(facts, None)["search"]
    assert search["requested_fit"] == dict(impediment="break", finish="13:45")
    facts["reading"]["agenda"]["offsets"] = [0, 120]
    assert "requested_fit" not in free_facts.present(facts, None)["search"]
    assert free_facts.present(facts, None)["result"]["options"] == []


@pytest.mark.parametrize("kind", ["unbound_staff", "unbound_catalog"])
def test_configuration_failure_is_not_availability_evidence(kind):
    facts = dict(result=dict(kind=kind))
    for data in (free_facts.planning(facts), free_facts.present(facts, None)):
        assert data["result"]["availability_checked"] is False
        assert "search" not in data
    assert facts == dict(result=dict(kind=kind))
