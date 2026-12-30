"""A separately cited service never replaces a missing or ambiguous target."""

import pytest
from test_luna_cancel59 import Calendar
from test_luna_cancel_stage61 import StageCalendar
from test_luna_status76 import protocol as free_protocol
from test_luna_status76 import turn

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")


def single(monkeypatch, service, day):
    desk = Calendar(monkeypatch)
    desk.visit["items"] = desk.visit["items"][:1]
    desk.context["visits"] = desk.cal.visits()
    desk.scope.update(
        order="customer", locator=[day], start="13:00", services=["f-23"], service_quotes=[service]
    )
    return desk


@pytest.mark.parametrize(
    "service,day,swap",
    [("corte", "06/04", False), ("pedicure", "06/04", False), ("escova", "dia 6", True)],
)
def test_independent_service_and_date_locators(monkeypatch, service, day, swap):
    desk = single(monkeypatch, service, day)
    other = dict(desk.scope, locator=[day, service])
    if swap:
        desk.scope["locator"] = [service, day]
        desk.scope, other = other, desk.scope
    row, _ = turn(desk, f"Desmarca {service} de {day} às 13h.", other=other)
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")], row
    assert row["receipt_reported"]


def test_stage_stays_a_stage_even_when_one_day_is_omitted(monkeypatch):
    desk = StageCalendar(monkeypatch)
    desk.scope.update(order="customer", locator=["dia 6", "pé"])
    other = dict(desk.scope, locator=["dia 6"], day=None)
    row, _ = turn(desk, "Cancele só o pé do dia 6, por favor.", other=other)
    assert desk.writes == [dict(op="cancel_stage", id="visit", version=3, service="f-23")], row


@pytest.mark.parametrize(
    "change",
    [
        "typo",
        "missing",
        "other",
        "repeat",
        "overlap",
        "same",
        "ambiguous",
        "late",
        "version",
        "scope",
        "no_order",
        "only",
        "legacy",
    ],
)
def test_evidence_and_lock_still_required(monkeypatch, change):
    desk = single(monkeypatch, "pedicure", "06/04")
    body = "Desmarca pedicure de 06/04 às 13h."
    other = dict(desk.scope, locator=["06/04", "pedicure"])
    if change == "typo":
        other["locator"][1] = "Pedicure"
    if change == "missing":
        other["service_quotes"] = []
    if change == "other":
        other["visit"] = "another"
    if change == "repeat":
        body += " Outra pedicure."
    if change == "overlap":
        other["locator"] = ["pedicure de 06/04", "pedicure"]
        desk.scope["locator"] = ["pedicure de 06/04"]
    if change == "same":
        other["locator"].append("pedicure")
    if change in ("ambiguous", "late"):
        desk.cal.future.append(dict(desk.visit, id="other"))
        if change == "ambiguous":
            desk.context["visits"] = desk.cal.visits()
    if change == "version":
        desk.visit["version"] += 1
    if change == "scope":
        other["decision"] = "cancel_my_stage_now"
    if change == "no_order":
        other = dict(no_order="unclear")
    if change == "only":
        body = "pedicure 06/04"
    if change == "legacy":
        other["locator"] = "06/04;pedicure"
    turn(desk, body, other=other, reported=None)
    assert not desk.writes


@pytest.mark.parametrize("extra", [["06/04", "13h"], ["corte", "de 06/04", "13h"]])
def test_coordinates_with_redundant_service(monkeypatch, extra):
    desk = single(monkeypatch, "corte", "06/04")
    desk.scope["locator"] = ["06/04", "corte"]
    other = dict(desk.scope, locator=extra)
    row, _ = turn(desk, "Desmarca corte de 06/04 às 13h.", other=other)
    assert desk.writes and row["receipt_reported"]


def test_disjoint_coordinates_do_not_repair_an_invalid_locator(monkeypatch):
    desk = single(monkeypatch, "corte", "06/04")
    desk.scope["locator"] = ["06/04", "corte"]
    other = dict(desk.scope, locator=["13h"])
    turn(desk, "Desmarca corte de 06/04 às 13h.", other=other, reported=None)
    assert not desk.writes


@pytest.mark.parametrize("op", ["cancel", "confirm"])
def test_abstention_wins_over_contradictory_shortcut(monkeypatch, op):
    desk = single(monkeypatch, "corte", "06/04")
    desk.scope = {"no_order": "information"}
    row, _ = turn(
        desk, "Se eu precisar cancelar, como faço? Ainda não cancele.", op=op, reported=None
    )
    assert not desk.writes and row["status_order_declined"]
    assert row["final"] == "Texto do modelo"
