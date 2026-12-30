"""Paired whole-visit evidence never extends to a partial or disputed order."""

import pytest
from test_luna85_locator import single
from test_luna_cancel_stage61 import StageCalendar
from test_luna_status76 import protocol as free_protocol
from test_luna_status76 import turn

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")
BODY = "Desmarca só a escova das 13h do dia 6. À tarde vou sim."


def pair(monkeypatch):
    desk = single(monkeypatch, "escova", "dia 6")
    desk.scope["locator"] = ["6", "13h"]
    return desk, dict(desk.scope, locator=["escova", "13h", "dia 6"])


@pytest.mark.parametrize("swap", [False, True])
def test_matching_service_date_and_clock_have_an_intact_order(monkeypatch, swap):
    desk, other = pair(monkeypatch)
    if swap:
        other, desk.scope = desk.scope, other
    row, _ = turn(desk, BODY, other=other)
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")], row
    assert row["receipt_reported"] and row["final"] == "Texto do modelo"


@pytest.mark.parametrize(
    "issue",
    [
        "different",
        "ambiguous",
        "race",
        "overlap",
        "incomplete",
        "uncited",
        "typo",
        "twice",
        "late",
        "stage",
        "both_reversed",
        "extra",
        "order",
        "wrong_date",
    ],
)
def test_no_new_authority_from_a_bad_coordinate(monkeypatch, issue):
    desk, other = pair(monkeypatch)
    body = BODY
    if issue == "different":
        other["visit"] = "second"
    if issue in {"ambiguous", "late"}:
        desk.cal.future.append(dict(desk.visit, id="second"))
        if issue == "ambiguous":
            desk.context["visits"] = desk.cal.visits()
    if issue == "race":
        desk.visit["version"] += 1
    if issue == "overlap":
        desk.scope["locator"] = ["dia 6", "6"]
    if issue == "incomplete":
        desk.scope["locator"] = ["6", "15h"]
    if issue == "uncited":
        other["service_quotes"] = []
    if issue == "typo":
        desk.scope["service_quotes"] = ["Escova"]
    if issue == "twice":
        body += " Dia 6 mesmo."
    if issue == "stage":
        other["decision"] = "cancel_my_stage_now"
    if issue == "both_reversed":
        other["locator"] = ["dia 6", "13h"]
    if issue == "extra":
        desk.scope["locator"].append("6")
    if issue == "order":
        body = "escova 13h dia 6"
    if issue == "wrong_date":
        other["day"] = "2032-04-07"
    turn(desk, body, other=other, reported=None)
    assert not desk.writes


@pytest.mark.parametrize(
    "mode", ["valid", "swap", "wrong", "conflict", "late", "typo", "scope", "numeric"]
)
def test_stage_requires_an_unambiguous_independent_service_anchor(monkeypatch, mode):
    desk = StageCalendar(monkeypatch)
    desk.scope.update(order="customer", locator=["06/04", "pé"])
    other = dict(desk.scope, day=None, locator=["primeira etapa"])
    body = "Vou fazer o pé em casa. Cancela só a primeira etapa, sem adiantar a próxima."
    if mode == "swap":
        desk.scope, other = other, desk.scope
    if mode == "wrong":
        desk.scope["locator"][0] = "07/04"
    if mode == "conflict":
        other["service_quotes"] = ["próxima"]
    if mode == "late":
        desk.cal.future.append(dict(desk.visit, id="another", day="2032-04-08"))
    if mode == "typo":
        other["locator"] = ["segunda etapa"]
    if mode == "scope":
        other["decision"] = "cancel_my_whole_visit_now"
    if mode == "numeric":
        body += " Dia 7."
    ok = mode in ("valid", "swap")
    row, _ = turn(desk, body, other=other, reported="cancel" if ok else None)
    if ok:
        assert desk.writes == [dict(op="cancel_stage", id="visit", version=3, service="f-23")], row
    else:
        assert not desk.writes


@pytest.mark.parametrize(
    "mode",
    [
        "valid",
        "swap",
        "overlap",
        "other_day",
        "wrong_date",
        "other_service",
        "no_consent",
        "extra_number",
        "duplicates",
        "absent_day",
        "changed",
        "late",
        "extra",
    ],
)
def test_stage_and_date_are_independent_only_with_exact_shared_evidence(monkeypatch, mode):
    desk = StageCalendar(monkeypatch)
    desk.scope.update(order="customer", locator=["pé"])
    other = dict(desk.scope, locator=["06/04", "pé"])
    body = "Tira só o pé de 06/04 e mantém a mão."
    if mode == "swap":
        desk.scope, other = other, desk.scope
    if mode == "overlap":
        other["locator"] = ["pé de 06/04", "pé"]
    if mode == "other_day":
        other["day"] = "2032-04-07"
    if mode == "wrong_date":
        body = body.replace("06/04", "07/04")
    if mode == "other_service":
        other["service_quotes"] = ["mão"]
    if mode == "no_consent":
        body = "pé 06/04"
    if mode == "extra_number":
        body += " Às 13h."
    if mode == "duplicates":
        body += " No dia 06/04."
    if mode == "absent_day":
        body = "Tira só o pé."
    if mode == "changed":
        desk.visit["version"] += 1
    if mode == "late":
        desk.cal.future.append(dict(desk.visit, id="other", day="2033-04-06"))
    if mode == "extra":
        other["locator"].append("mão")
    ok = mode in {"valid", "swap"}
    row, _ = turn(desk, body, other=other, reported="cancel" if ok else None)
    if ok:
        assert desk.writes == [dict(op="cancel_stage", id="visit", version=3, service="f-23")], row
        assert row["receipt_reported"]
    else:
        assert not desk.writes
