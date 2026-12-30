"""The same search interval may be expressed relative to the first service."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from test_agenda52 import request
from test_luna_new_time67 import Saturday

from rj_studio_ai.livia_pg import agenda52
from rj_studio_ai.livia_pg.agenda import Book


class Pair(Saturday):
    def __init__(self):
        super().__init__()
        self.worker["skills"][0]["minutes"] = 35
        self.worker["skills"].append(dict(service="extra", minutes=20, waitStart=0, waitEnd=0))
        self.view["services"].append(dict(self.service, id="extra", name="Acabamento"))

    def slots(self, command):
        # Run the same compatibility checks as the booking page.
        book = SimpleNamespace(
            previous=lambda _: None,
            profile=self.store.profile,
            ai=True,
            can=lambda *_: True,
            linked=lambda *_: True,
            now=datetime.fromisoformat(self.today),
            services={s["id"]: s for s in self.view["services"]},
            state=dict(staff={"w": self.worker}, visits={}, blocks={}, pairs=set()),
        )
        items = [SimpleNamespace(**item, staffVersion=None) for item in command["items"]]
        plan = SimpleNamespace(
            **dict(
                command, items=items, op="slots", fit=False, id=None, sender=None, conversation="c"
            )
        )
        return Book.visit(book, plan)["alternatives"]


def plan(offsets):
    return agenda52.Request(
        **request(
            "slots", day="2032-04-10", start="10:00", services=["verb", "extra"], offsets=offsets
        )
    )


@pytest.mark.parametrize(
    "offsets,second,finish",
    [
        ([], "10:35", "10:55"),
        ([35], "10:35", "10:55"),
        ([0, 35], "10:35", "10:55"),
        ([55], "10:55", "11:15"),
        ([0, 55], "10:55", "11:15"),
    ],
)
def test_the_actual_interval_is_preserved(offsets, second, finish):
    job = plan(offsets)
    result = Pair().read(job)
    assert result["exact"]
    option = result["options"][0]
    assert [(s["id"], s["at"]) for s in option["stages"]] == [("verb", "10:00"), ("extra", second)]
    assert option["finish"] == finish
    assert job.offsets == offsets


@pytest.mark.parametrize("offsets", [[0], [-1], [15, 20], [0, 20, 50]])
def test_ambiguous_compositions_are_not_repaired(offsets):
    assert Pair().read(plan(offsets))["kind"] == "invalid_composition"


def test_one_interval_cannot_override_a_stored_visit_or_a_collision():
    desk = Pair()
    target = dict(
        start=540,
        items=[
            dict(service="verb", staff="w", start=540),
            dict(service="extra", staff="w", start=575),
        ],
    )
    assert desk.search(plan([35]), target)["kind"] == "invalid_composition"
    assert desk.read(plan([15]))["options"] == []


def test_after_a_break_the_first_slot_need_not_be_the_start_of_the_afternoon():
    desk = Pair()
    desk.worker["breaks"] = [dict(start=775, end=855)]
    job = plan([]).model_copy(update=dict(start=None, earliest="14:15"))
    result = desk.read(job)
    first = result["options"][0]
    assert result["search_limits"] == {"earliest": "14:15"}
    assert [s["at"] for s in first["stages"]] == ["14:15", "14:50"]
