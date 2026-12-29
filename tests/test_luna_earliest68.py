"""Order evidence comes from the calendar search, never from presentation order."""

from contextlib import nullcontext
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from test_luna_new_time67 import Saturday, search

from rj_studio_ai.livia_pg import agenda52, agenda_rules


class Desk(Saturday):
    keep = agenda52._Calendar.keep

    def __init__(self):
        super().__init__()
        self.person = self.customer["id"]
        self.customer["version"] = self.view["pairsVersion"] = self.inbound = 1
        self.store.revision = 1

    def slots(self, command):
        (item,) = command["items"]
        staff = self.availability.staff[item["staff"]]
        stage = agenda_rules.service_item(staff, self.service, item["start"])
        return self.availability.slots(command["day"], [stage], datetime.fromisoformat(self.today))

    def add_worker(self, **changes):
        worker = dict(self.worker, id=str(len(self.view["staff"])), **changes)
        self.view["staff"].append(worker)
        self.availability.staff[worker["id"]] = worker
        return worker

    def remember(self, proof, **state):
        self.previous = dict(state, owner=self.owner(), revision=self.view["revision"])
        return proof

    def last_operation(self):
        return None

    def find(self, start="13:30", **constraints):
        job = dict(search(start), departure=None) | constraints
        return self.read(agenda52.Request(**job))


def test_team_weekdays_are_a_union_without_individual_schedule_or_availability():
    desk = Desk()
    desk.previous = {}
    desk.add_worker(days=[6, 1, 3])
    public = desk.public()
    assert public["team_weekdays"] == [1, 3, 6]
    assert not public["offers"]
    assert all(set(s) == {"id", "name", "minutes"} for s in public["team"])


def test_first_after_is_an_actual_opening_across_staff_even_off_grid():
    desk = Desk()
    desk.add_worker(breaks=[dict(start=780, end=833)])
    result = desk.find()
    assert not result["exact"] and not result["exhaustive_day"]
    first, *others = result["options"]
    assert first["arrival"] == "13:53" and first["first_after"] == "13:30"
    assert all("first_after" not in o for o in others)
    desk.previous["shown"] = [others[0]["id"]]
    assert desk.public()["offers"] == [others[0]]
    desk.previous["shown"].append(first["id"])
    assert desk.public()["offers"] == [others[0], first]


def test_first_after_at_the_end_of_a_break_requires_every_eligible_team(monkeypatch):
    desk = Desk()
    desk.worker["skills"][0]["minutes"] = 45
    options = desk.find(offsets=[0])["options"]
    assert [o["arrival"] for o in options] == ["14:00", "14:15", "14:30"]
    assert options[0]["first_after"] == "13:30"
    extra = desk.add_worker()
    slots = desk.slots

    def partial(command):
        if command["items"][0]["staff"] == extra["id"]:
            raise HTTPException(422)
        return slots(command)

    monkeypatch.setattr(desk, "slots", partial)
    limited = desk.find(None, earliest="13:30", offsets=[0])["options"]
    assert limited and all(not {"first_after", "last_of_day"}.intersection(o) for o in limited)


def test_latest_is_proven_only_at_the_ceiling_across_eligible_staff():
    desk = Desk()
    desk.add_worker(days=[2], end=1200)
    last = desk.find(None)["options"][-1]
    assert last["arrival"] == "15:30" and last["last_of_day"] is True
    later = desk.add_worker(skills=[dict(desk.worker["skills"][0], minutes=195)])
    last = desk.find(None)["options"][-1]
    assert last["arrival"] == "15:45" and last["last_of_day"] is True
    later["breaks"] = [dict(start=1100, end=1140)]
    assert all("last_of_day" not in o for o in desk.find(None)["options"])


@pytest.mark.parametrize(
    "constraints",
    [
        dict(subject="other"),
        dict(departure="19:00"),
        dict(staff=[agenda52._ref(Saturday().worker)]),
        dict(day="2032-04-11", weekday=7),
    ],
)
def test_no_unrestricted_bound_for_a_different_scope_or_day(constraints):
    proof = Desk().find(start=None, earliest="13:30", **constraints)
    assert proof["options"]
    assert all(not {"first_after", "last_of_day"}.intersection(o) for o in proof["options"])


def test_earlier_fallback_and_exact_match_are_not_a_strict_successor():
    desk = Desk()
    for start in ("18:30", "14:00"):
        options = desk.find(start)["options"]
        assert options and all("first_after" not in o for o in options)
    assert "last_of_day" not in desk.find(None, latest="15:30")["options"][-1]


def test_partial_search_cannot_prove_either_bound():
    desk = Desk()
    for _ in range(48):
        desk.add_worker()
    result = desk.find(None, earliest="13:30")
    assert result["team_search_truncated"] and result["options"]
    assert all(not {"first_after", "last_of_day"}.intersection(o) for o in result["options"])


def test_a_free_arrival_after_a_revision_loses_its_order_evidence(monkeypatch):
    desk = Desk()
    first, _, last = desk.find(None, earliest="13:30")["options"]
    shown = desk.previous["shown"] = [first["id"], last["id"]]
    cited = desk.public()
    assert first["first_after"] == "13:30" and last["last_of_day"]
    desk.view["revision"] += 1
    live = desk.public()["offers"]
    assert [o["id"] for o in live] == shown
    assert "first_after" not in live[0] and "last_of_day" not in live[1]
    assert cited["offers"] == [first, last]
    # A concurrent change between review and sealing invalidates both claims,
    # even though the two exact slots are still available.
    db = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchone=lambda: None))
    store = SimpleNamespace(
        journal=SimpleNamespace(lock=nullcontext()), paused=False, _connect=lambda: nullcontext(db)
    )
    monkeypatch.setattr(agenda52, "_Calendar", lambda *_: desk)
    for key in shown:
        assert not agenda52.carry(
            store, SimpleNamespace(inbound_message_id=1), lambda: True, [key], cited
        )
