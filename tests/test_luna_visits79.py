"""The two Lunas receive the same operation facts. No wording is tested here."""

from copy import deepcopy

import pytest

from rj_studio_ai.livia_pg import free_facts


def both(facts):
    before = deepcopy(facts)
    for projection in (free_facts.planning(facts), free_facts.present(facts, None)):
        assert before == facts
        yield projection


def visit(key="existing", day="2027-01-08", start="09:00", status="confirmed"):
    return dict(id=key, day=day, status=status, stages=[dict(id="a", at=start)])


def receipt():
    return dict(
        completed="cancel",
        cancelled=True,
        status="cancelled",
        slot=dict(day="2027-01-08", stages=[dict(at="09h00"), dict(at="10h00")]),
    )


def test_one_visit_two_services_cancelled_once():
    proof = receipt()
    for data in both(dict(result=dict(kind="receipt", **proof))):
        assert data["result"]["affected_visit_count"] == 1
        assert data["result"]["cancelled_visit_count"] == 1
        assert data["result"]["cancelled_service_count"] == 2
        assert data["result"]["cancel_scope"] == "whole_visit"
    for data in both(
        dict(agenda=dict(last_operation=proof, visits=[]), result=dict(kind="list", visits=[]))
    ):
        assert data["result"]["visit_count"] == 0
        assert data["agenda"]["last_operation"]["cancelled_visit_count"] == 1
        assert data["agenda"]["last_operation"]["cancelled_service_count"] == 2
        assert data.get("operation_now") is None


@pytest.mark.parametrize("variant", ["actual", "old", "time", "removed", "order"])
def test_only_a_matching_partial_receipt_can_reuse_original_end_times(variant):
    stages = [dict(id=k, at=t) for k, t in zip("abc", ["09:00", "09:30", "10:00"], strict=True)]
    original = dict(visit(), stages=stages)
    prior = dict(visits=[original], visit_stage_ends={"existing": ["09:30", "09:45", "10:45"]})
    proof = dict(
        receipt(),
        kind="receipt",
        cancelled=False,
        status="confirmed",
        finish="10:45",
        removed_stage=stages[1],
        remaining_stages=[stages[0], stages[2]],
    )
    if variant == "old":
        original["id"] = "stale"
    if variant == "time":
        original["day"] = "2027-01-09"
    if variant == "removed":
        proof["removed_stage"] = dict(stages[1], id="other")
    if variant == "order":
        proof["remaining_stages"].reverse()
    facts = dict(result=proof, reading=dict(agenda=dict(visit="existing")))
    before = deepcopy((prior, facts))
    result = free_facts.present(facts, prior)["result"]
    assert result["cancel_scope"] == "single_stage"
    assert result["cancelled_visit_count"] == 0 and result["cancelled_service_count"] == 1
    assert result["remaining_service_count"] == 2
    gap = result["remaining_stages"][0].get("gap_after_minutes")
    assert gap == (30 if variant == "actual" else None)
    assert before == (prior, facts)


def test_chronological_limits_are_visits_not_shifts_and_do_not_break_ties():
    visits = [
        visit("last", "2027-01-13", "14:00"),
        visit("first"),
        visit("also"),
        visit("next", start="11:00"),
    ]
    visits[-1]["stages"].append(dict(at="11:30", id="b"))
    for data in both(dict(agenda=dict(visits=visits), result=dict(kind="list", visits=visits))):
        for source in (data["agenda"], data["result"]):
            assert source["visit_count"] == 4
            assert source["visits"][-1]["service_count"] == 2
            assert source["chronological_ids"] == ["first", "also", "next", "last"]
            assert source["first_visit"] == dict(day="2027-01-08", start="09:00")
            assert source["last_visit"] == dict(day="2027-01-13", start="14:00")


@pytest.mark.parametrize(
    "op,ref,kept", [("book", None, 3), ("reschedule", "second", 2), ("reschedule", "stale", None)]
)
def test_offering_a_visit_changes_nothing(op, ref, kept):
    visits = [visit(), visit("second", "2027-01-09"), visit("third", "2027-01-12")]
    option = dict(
        id="o",
        subject="self",
        action=op,
        visit=ref,
        day="2027-01-20",
        arrival="09:00",
        stages=[dict(at="09:00", id="a")],
    )
    for data in both(
        dict(agenda=dict(visits=visits), result=dict(kind="options", options=[option]))
    ):
        assert data["result"]["offer_only"]
        assert data["result"]["unchanged_visit_count"] == 3
        assert data["result"].get("preserved_if_accepted_count") == kept
        assert data.get("operation_now") is None


@pytest.mark.parametrize("change", ["same", "date", "services", "other", "reappeared"])
def test_prior_lost_offer_does_not_become_a_new_search_or_consent(change):
    lost = dict(day="2027-01-08", arrival="09:00", services=["a"])
    offered = dict(
        day="2027-01-08",
        arrival="14:00",
        id="new",
        action="book",
        subject="self",
        stages=[dict(at="14:00", id="a")],
    )
    if change == "date":
        lost.update(day="2027-01-09")
    elif change == "services":
        lost.update(services=["other"])
    elif change == "other":
        offered.update(subject="other")
    elif change == "reappeared":
        lost.update(arrival="14:00")
    result = dict(
        kind="options",
        requested_day="2027-01-08",
        requested_start=None,
        exact=None,
        options=[offered],
    )
    for data in both(dict(agenda=dict(unavailable_offers=[lost], visits=[]), result=result)):
        (unavailable,) = data["agenda"]["unavailable_offers"]
        assert "id" not in unavailable and "action" not in unavailable
        assert (
            dict(lost, previously_offered=True, still_available=False).items()
            <= unavailable.items()
        )
        assert data["result"]["exact"] is None and data["result"]["requested_start"] is None
        assert data["result"].get("lost_offers_on_requested_day") == (
            ["09:00"] if change == "same" else None
        )
        assert [o["id"] for o in data["result"]["options"]] == ["new"]
        assert "visit_count" not in data["agenda"]


@pytest.mark.parametrize(
    "status,subject,confirmed",
    [("pending", "self", False), ("confirmed", "self", True), ("confirmed", "other", False)],
)
def test_status_lookup_is_not_a_receipt(status, subject, confirmed):
    proof = dict(
        kind="check", options=[dict(id="o", action="confirm", visit="existing", subject=subject)]
    )
    for data in both(dict(agenda=dict(visits=[visit(status=status)]), result=proof)):
        assert data["result"].get("already_confirmed", False) is confirmed
        assert "completed" not in data["result"] and data.get("operation_now") is None


@pytest.mark.parametrize("target,expected", [("existing", 1), ("stale", None), (None, 2)])
def test_a_receipt_counts_only_other_verified_visits(target, expected):
    facts = dict(
        reading=dict(agenda=dict(visit=target)),
        result=dict(kind="receipt", completed="reschedule" if target else "book"),
    )
    previous = dict(visits=[visit(), visit("other", "2027-01-12")])
    result = free_facts.present(facts, previous)["result"]
    assert result.get("unchanged_visit_count") == expected
    missing = free_facts.present(facts, dict(visits=[]))["result"]
    assert "unchanged_visit_count" not in missing
