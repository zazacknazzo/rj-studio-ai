"""Calendar and CRM facts used by both Lunas, independent of their wording."""

from copy import deepcopy

import pytest
from test_luna_earliest68 import Desk

from rj_studio_ai.livia_pg import agenda52, free_facts


def calendar():
    desk = Desk()
    desk.previous = {}
    desk.view["pairs"] = []
    desk.worker["skills"][0]["minutes"] = 45
    return desk


def lookup(start, **limits):
    desk = calendar()
    proof = desk.find(start, **limits)
    assert proof["kind"] == "options"
    return dict(
        capabilities={},
        agenda=desk.public(),
        reading=dict(agenda=dict(services=["verb"], subject="self", offsets=[])),
        result=proof,
    )


@pytest.mark.parametrize(
    "start,impediment,finish",
    [
        ("08:30", "before_opening", "09:15"),
        ("12:30", "break", "13:15"),
        ("13:30", "break", "14:15"),
        ("18:30", "closing", "19:15"),
    ],
)
def test_duration_and_common_pause_are_not_proof_of_occupancy(start, impediment, finish):
    facts = lookup(start)
    raw = deepcopy(facts)
    review = free_facts.planning(facts)
    speech = free_facts.present(facts, None)
    for context in (review["result"], speech["search"]):
        assert context["requested_fit"] == dict(impediment=impediment, finish=finish)
        assert context["requested_weekday"] == "sábado"
    assert not speech["search"]["exact_found"]
    assert not speech["operation_now"]
    assert facts == raw


@pytest.mark.parametrize("departure,strict", [("18:15", False), ("18:30", True)])
def test_a_previously_offered_start_can_fail_a_new_deadline(departure, strict):
    facts = lookup("17:45", departure=departure, strict_departure=strict)
    previous = lookup("17:45")["result"]["options"][0]
    assert previous["arrival"] == "17:45"
    previous.update(action="reschedule", visit="old")
    facts["reading"]["agenda"]["visit"] = "old"
    facts["agenda"]["offers"] = [dict(previous, id="else", visit="other"), previous]
    search = free_facts.present(facts, None)["search"]
    assert search["deadline_inclusive"] is not strict
    assert search["requested_fit"] == dict(impediment="deadline", finish="18:30")
    assert search["prior_offer_deadline"] == dict(
        id=previous["id"], finish="18:30", meets_deadline=False
    )


def test_inclusive_deadline_and_boundaries_do_not_create_false_impediments():
    for start, end in (("12:15", "13:00"), ("14:00", "14:45"), ("18:15", "19:00")):
        data = free_facts.present(lookup(start, departure=end), None)
        assert "requested_fit" not in data["search"] and data["search"]["exact_found"]
        assert data["search"]["deadline_inclusive"]


def test_unverified_duration_or_different_shifts_do_not_invent_a_cause():
    facts = lookup("12:30")
    facts["agenda"]["team"].append(dict(id="other", minutes={"verb": 30}))
    assert "requested_fit" not in free_facts.present(facts, None)["search"]
    desk = calendar()
    desk.add_worker(breaks=[])
    assert "common_hours" not in desk.public()


def test_published_parallel_policy_is_distinct_from_a_request_or_an_opening():
    facts = lookup(None)
    facts["reading"]["agenda"].update(services=["a", "b"], offsets=[0, 0])
    original = deepcopy(facts)
    assert free_facts.planning(facts)["result"]["simultaneous_requested"]
    data = free_facts.present(facts, None)
    assert data["capabilities"]["parallel_stages"] == "disabled"
    assert data["search"]["simultaneous_requested"]
    assert facts == original
    facts["agenda"]["approved_pairs"] = [["a", "b"]]
    assert free_facts.planning(facts)["capabilities"]["parallel_stages"] == (
        "requires_approved_pair_and_distinct_staff"
    )
    facts["agenda"].pop("approved_pairs")
    assert free_facts.present(facts, None)["capabilities"]["parallel_stages"] == "unknown"
    assert not free_facts.schedule(dict(pairs=[["a", "b"]] * 100))


def test_common_schedule_and_pair_changes_invalidate_cited_facts():
    desk = calendar()
    public = desk.public()
    assert free_facts.same_schedule(public, desk.view, desk.future)
    desk.view["pairs"] = [["a", "b"]]
    assert not free_facts.same_schedule(public, desk.view, desk.future)
    desk.view["pairs"] = []
    desk.worker["breaks"][0]["end"] += 1
    assert not free_facts.same_schedule(public, desk.view, desk.future)


def test_the_owner_list_is_unfiltered_and_a_name_is_not_a_registration():
    event = dict(kind="introduction", subject="self", value="Ana Luz", condition=None)
    facts = dict(
        agenda=calendar().public(),
        reading=dict(events=[event], agenda=dict(op="list", services=["a"])),
        result=dict(kind="list", visits=[]),
        care_context=dict(hold=["a"], blocked=["*"]),
    )
    for data in (free_facts.planning(facts), free_facts.present(facts, None)):
        assert data["agenda"]["visits_scope"] == "all_upcoming_for_owner"
        assert data["care_context"]["blocked_scope"] == "unsolicited_outreach"
        assert data["care_context"]["blocked"] == ["*"]
    assert free_facts.present(facts, None)["agenda_change_pending"] is False
    facts["agenda"]["identity"] = dict(full_name_on_file=False, source=None)
    projected = free_facts.present(facts, None)["agenda"]
    assert projected["name_declared_in_chat"] and not projected["identity"]["full_name_on_file"]
    assert "visits_scope" not in projected
    event["subject"] = "other"
    assert "name_declared_in_chat" not in free_facts.present(facts, None)["agenda"]


def test_historical_stage_ends_and_gaps_use_saved_items_and_preserve_proof():
    desk = calendar()
    items = [dict(start=a, end=b, staff="w", service="verb") for a, b in ((615, 645), (690, 750))]
    visit = dict(id="local", version=2, day="2032-04-10", items=items, end=750, status="confirmed")
    desk.future = [visit]
    agenda = desk.public()
    assert agenda["visit_stage_ends"] == {agenda52._ref(visit): ["10:45", "12:30"]}
    original = deepcopy(agenda)
    data = free_facts.present(
        dict(agenda=agenda, result=dict(kind="list", visits=agenda["visits"])), None
    )
    assert "visit_stage_ends" not in data["agenda"]
    for section in (data["agenda"], data["result"]):
        first, last = section["visits"][0]["stages"]
        assert first["finish"] == "10:45" and first["gap_after_minutes"] == 45
        assert last["finish"] == "12:30" and "gap_after_minutes" not in last
    assert agenda == original
    items[0]["end"] += 1
    assert not free_facts.same_schedule(agenda, desk.view, desk.future)


def test_parallel_overlap_and_midnight_are_not_gaps_and_prices_use_reais():
    option = dict(
        day="2027-01-19",
        action="book",
        finish="24:00",
        stages=[dict(id=s, staff=s, at="23:00") for s in ("a", "b")],
    )
    data = free_facts.present(
        dict(
            agenda=dict(team=[dict(id=s, minutes={s: 60}) for s in ("a", "b")]),
            result=dict(kind="options", options=[option]),
            prices=[dict(max_cents=38000, total_cents=47500)],
        ),
        None,
    )
    assert data["prices"][0]["max_brl"] == "R$ 380,00"
    assert data["prices"][0]["total_brl"] == "R$ 475,00"
    slot = data["result"]["options"][0]
    assert slot["weekday_name"] == "terça"
    for stage in slot["stages"]:
        assert stage["finish"] == "24:00" and "gap_after_minutes" not in stage
