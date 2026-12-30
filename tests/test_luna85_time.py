"""Real scheduler boundaries and the time evidence shared by the two Lunas."""

from copy import deepcopy

import pytest
from test_luna_facts77 import calendar, lookup
from test_luna_new_time67 import search

from rj_studio_ai.livia_pg import agenda52, free_facts


def _views(facts):
    original = deepcopy(facts)
    yield free_facts.planning(facts)
    yield free_facts.present(facts, None)
    assert original == facts


def test_a_follow_up_has_a_service_end_estimate_but_no_departure_evidence():
    previous = lookup("11:30", departure="12:30")["result"]["options"]
    facts = dict(agenda=dict(visits=[], offers=previous))
    for view in _views(facts):
        agenda = view["agenda"]
        assert agenda["offers"][0]["finish"] == "12:15"
        assert agenda["finish_scope"] == "estimated_service_end"
        assert "original_offer_limits" not in agenda
        assert "result" not in view and "minutes_to_deadline" not in agenda


def test_zero_margin_is_a_scheduling_fact_not_a_guarantee_of_departure():
    for view in _views(lookup("17:45", departure="18:30")):
        result = view["result"]
        assert result["exact"]
        assert result["minutes_to_deadline"] == {result["options"][0]["id"]: 0}
        assert result["margin_from"] == "estimated_service_end"
        assert "departure_guaranteed" not in result


def _delivered():
    desk = calendar()
    desk.worker["skills"][0]["minutes"] = 60
    request = agenda52.Request(**dict(search("17:45"), departure="18:30"))
    request._nearby = True
    options = desk.read(request)["options"]
    desk.previous["shown"] = [o["id"] for o in options]
    return desk


def test_each_delivered_offer_recovers_its_own_margin_without_a_new_search():
    desk = _delivered()
    prior = deepcopy(desk.previous)
    facts = dict(agenda=desk.public(), reading=dict(agenda=None), result=dict(kind="conversation"))
    for view in _views(facts):
        evidence = view["agenda"]["original_offer_limits"]
        assert {v["arrival"]: v["minutes_to_deadline"] for v in evidence.values()} == {
            "17:30": 0,
            "17:15": 15,
            "17:00": 30,
        }
        for offer in view["agenda"]["offers"]:
            proof = evidence[offer["id"]]
            assert proof["original_departure_limit"] == "18:30"
            assert proof["day"] == offer["day"] and proof["estimated_finish"] == offer["finish"]
            assert "original_departure_limit" not in offer
        assert not view["result"].get("search_limits") and "search" not in view
    assert desk.previous == prior


def test_hidden_and_no_longer_available_options_have_no_margin(monkeypatch):
    desk = _delivered()
    desk.previous["shown"].pop()
    active = desk.previous["shown"][0]
    monkeypatch.setattr(desk, "available", lambda entries: {active: entries[active]})
    assert set(desk.public()["original_offer_limits"]) == {active}


@pytest.mark.parametrize("kind", ["options", "list", "receipt"])
def test_a_new_result_does_not_inherit_an_earlier_filter_or_exit_warning(kind):
    facts = dict(agenda=_delivered().public(), result=dict(kind=kind))
    if kind == "options":
        facts["result"] = lookup("16:00")["result"]
    for view in _views(facts):
        assert "original_offer_limits" not in view["agenda"]
        for part in (view["agenda"], view["result"]):
            assert {"departure_guaranteed", "actual_departure", "minutes_to_deadline"}.isdisjoint(
                part
            )


def test_changing_a_day_does_not_move_the_previous_deadline():
    facts = dict(
        agenda=_delivered().public(), reading=dict(agenda=dict(op="slots", day="2032-04-17"))
    )
    for view in _views(facts):
        assert "original_offer_limits" not in view["agenda"]
        assert not view["reading"].get("agenda", {}).get("departure")


def test_a_strict_margin_is_measured_to_the_actual_limit_not_the_last_permitted_minute():
    desk = calendar()
    request = agenda52.Request(**dict(search("17:45", strict=True), departure="18:30"))
    request._nearby = True
    options = desk.read(request)["options"]
    desk.previous["shown"] = [options[0]["id"]]
    agenda = desk.public()
    (evidence,) = agenda["original_offer_limits"].values()
    assert evidence["operator"] == "<" and evidence["minutes_to_deadline"] == 15
    for view in _views(dict(agenda=dict(agenda, offers=[]))):
        assert "original_offer_limits" not in view["agenda"]


def test_rejected_offer_has_its_own_signed_margin_separate_from_alternatives():
    facts = lookup("17:45", departure="18:20")
    facts["agenda"]["offers"] = lookup("17:45")["result"]["options"]
    for view in _views(facts):
        evidence = view.get("search", view["result"])
        assert evidence["prior_offer_minutes_to_deadline"] == -10
        assert all(x >= 0 for x in view["result"]["minutes_to_deadline"].values())


def _options(start, duration, departure, *, nearby=True, **limits):
    desk = calendar()
    desk.worker["skills"][0]["minutes"] = duration
    request = agenda52.Request(**(search(start) | dict(departure=departure, **limits)))
    if nearby:
        request._nearby = True
    assert "_nearby" not in request.model_dump()
    result = desk.read(request)
    assert not result["exhaustive_day"]
    return [o["arrival"] for o in result["options"]]


def test_nearby_samples_last_viable_grid_without_affecting_the_regular_protocol():
    assert _options("14:45", 60, "15:35") == ["14:30", "14:15", "14:00"]
    assert _options("14:45", 60, "15:35", nearby=False) == ["09:00", "09:15", "09:30"]
    assert _options("14:15", 60, "15:35") == ["14:15"]


def test_nearby_respects_departure_and_the_lower_bound_without_inventing_availability():
    assert _options("15:15", 105, "16:45") == ["15:00", "14:45", "14:30"]
    assert _options("15:15", 105, "16:45", strict_departure=True) == ["14:45", "14:30", "14:15"]
    assert _options("15:15", 105, "16:45", earliest="14:45") == ["15:00", "14:45"]
    assert _options("15:15", 105, "16:45", earliest="15:15") == []


@pytest.mark.parametrize("nearby", [False, True])
def test_a_break_still_rules_out_overlapping_alternatives(nearby):
    # The last possible start by elapsed minutes alone is during the lunch break.
    options = _options("15:15", 105, "15:00", nearby=nearby)
    assert options and all(t <= "11:15" for t in options)
    if nearby:
        assert options[0] == "11:15"


def test_multiple_teams_do_not_crowd_out_alternative_times():
    desk = calendar()
    desk.add_worker()
    desk.add_worker()
    request = agenda52.Request(**dict(search("15:15"), departure="15:45"))
    request._nearby = True
    assert [o["arrival"] for o in desk.read(request)["options"]] == ["15:00", "14:45", "14:30"]


def test_deadline_exclusion_does_not_establish_occupancy():
    source = lookup("17:45", departure="18:20")
    plan, delivery = _views(source)
    for info in (plan["result"], delivery["search"]):
        assert info["excluded_by_deadline"] == dict(
            day=source["result"]["requested_day"],
            start="17:45",
            estimated_finish="18:30",
            latest_finish="18:20",
            occupancy="not_established_by_filtered_search",
        )
