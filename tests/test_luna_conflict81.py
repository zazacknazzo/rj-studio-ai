"""Reproduce a change of calendar revision between choice and acceptance offline."""

from copy import deepcopy

import pytest
from test_agenda52 import request
from test_luna_earliest68 import Desk

from rj_studio_ai.livia_pg import agenda52, agenda_rules

ACCEPT = "Pode marcar."


def contested(*, occupied=True):
    desk = Desk()
    desk.worker.update(start=600, end=630, days=list(range(1, 8)), breaks=[])
    desk.worker["skills"][0]["minutes"] = 30
    (option,) = desk.find("10:00")["options"]
    assert option["last_of_day"] is True
    desk.previous["shown"] = [option["id"]]
    job = agenda52.Request(**request("book", offer=option["id"], services=[], consent=ACCEPT))
    job._selection = deepcopy(agenda52.bind_offer(job, desk.public()))
    assert job._selection == option
    if occupied:
        item = agenda_rules.service_item(desk.worker, desk.service, 600)
        desk.availability.visits[option["day"]] = [
            dict(customer="another-owner", items=[item], start=600, end=630)
        ]
    desk.view["revision"] += 1
    assert "last_of_day" not in desk.delivered()[job.offer]["public"]
    desk.accept = lambda *_: pytest.fail("An expired order proof cannot authorize a booking")
    return desk, job


def test_occupied_final_slot_returns_only_fresh_alternatives_without_a_receipt():
    desk, job = contested()
    proof = desk.commit(job, ACCEPT)
    assert proof["kind"] == "options" and proof["conflict"] and not proof["exact"]
    assert proof["options"] and "saved" not in proof and "receipt" not in desk.previous
    assert "another-owner" not in str(proof) and not desk.previous["shown"]
    assert not desk.delivered()
    for option in proof["options"]:
        assert option["id"] != job.offer and option["day"] > job.day
        assert option["arrival"] == "10:00" and option["finish"] == "10:30"
        assert option["stages"] == job._selection["stages"]


def test_revision_alone_is_not_a_conflict_and_cannot_authorize_the_stale_choice():
    desk, job = contested(occupied=False)
    assert desk.commit(job, ACCEPT) == dict(kind="expired")


@pytest.mark.parametrize(
    "change",
    [
        dict(last_of_day=False),
        dict(first_after="09:30"),
        dict(day="2032-04-12"),
        dict(finish="10:45"),
        dict(subject="other"),
        dict(id="different"),
    ],
)
def test_different_selected_offer_remains_expired(change):
    desk, job = contested()
    job._selection.update(change)
    desk.slots = lambda *_: pytest.fail("Altered choice cannot trigger a search")
    assert desk.commit(job, ACCEPT) == dict(kind="expired")


@pytest.mark.parametrize(
    "change",
    [
        dict(consent=None),
        dict(subject="other"),
        dict(services=["unrelated"]),
        dict(condition="Só se"),
        dict(start="09:45"),
        dict(staff=["somebody-else"]),
    ],
)
def test_scope_or_authority_mismatch_still_precludes_lookup(change):
    desk, job = contested()
    desk.slots = lambda *_: pytest.fail("Unauthorized choice cannot trigger a search")
    assert desk.commit(job.model_copy(update=change), ACCEPT)["kind"] in {"not_authorized", "scope"}


@pytest.mark.parametrize("stale", ["owner", "staff", "delivery"])
def test_unrelated_or_stale_delivery_can_never_recover_a_search(stale):
    desk, job = contested()
    if stale == "owner":
        desk.customer["version"] += 1
    elif stale == "staff":
        desk.worker["version"] += 1
    else:
        desk.previous["shown"] = []
    desk.slots = lambda *_: pytest.fail("Invalid delivery cannot trigger a search")
    assert desk.commit(job, ACCEPT) == dict(kind="expired")
