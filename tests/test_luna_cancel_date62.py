"""The shared calendar literal, not copied stage labels, identifies a visit."""

import pytest
from test_luna_cancel59 import RECEIPT, Calendar
from test_luna_review52 import answer, vote

from rj_studio_ai.livia_pg import cancel_visit


def instructions(desk, when):
    order = f"Retire a visita completa de {when} da minha agenda."
    copied = dict(
        desk.scope,
        day=None,
        order=order,
        locator=f"visita completa de {when}",
        services=["f-23", "f-82"],
        service_quotes=["pedicure", "manicure"],
    )
    dated = dict(desk.scope, order=order, locator=f"de {when}", service_quotes=[])
    return order, copied, dated


@pytest.mark.parametrize("when", ["6 de abril", "06 de ABRIL", "06/04"])
@pytest.mark.parametrize("swap", [False, True])
def test_both_locators_supply_the_same_literal_date(monkeypatch, when, swap):
    desk = Calendar(monkeypatch)
    desk.cal.future.append(dict(desk.visit, id="other", day="2032-04-07"))
    desk.context["visits"] = desk.cal.visits()
    body, copied, dated = instructions(desk, when)
    author, auditor = (dated, copied) if swap else (copied, dated)
    row, _ = desk.turn(
        message=body,
        author=author,
        review=vote("customer", "agenda", cancel_scope=auditor),
        request_changes=dict(services=copied["services"]),
        repair=answer("Retirei a visita completa da sua agenda."),
        again=RECEIPT,
    )
    assert desk.checked == [("cancel", True)] and row["receipt_reported"]
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")]


def test_two_real_service_citations_still_identify_a_visit_independently(monkeypatch):
    desk = Calendar(monkeypatch)
    desk.cal.future.append(dict(desk.visit, id="other", items=desk.visit["items"][:1]))
    desk.context["visits"] = desk.cal.visits()
    body, first, second = instructions(desk, "6 de abril")
    body += " É a de pé e mão."
    for item in (first, second):
        item.update(services=["f-23", "f-82"], service_quotes=["pé", "mão"])
    row, _ = desk.turn(
        message=body,
        author=first,
        review=vote("customer", "agenda", cancel_scope=second),
        repair=answer("Cancelei a visita."),
        again=RECEIPT,
    )
    assert row["receipt_reported"] and len(desk.writes) == 1


@pytest.mark.parametrize(
    "change",
    [
        "no_date",
        "other_year",
        "bad_date",
        "disagree",
        "no_locator_date",
        "missing_order",
        "wrong_locator",
        "wrong_service",
        "wrong_ids",
        "subset",
        "reverse",
        "different_visit",
        "partial",
        "check_cancel",
        "other_date",
        "another_number",
        "wrong_request",
        "wrong_start",
        "no_authority",
        "third_party",
    ],
)
def test_no_one_sided_or_conflicting_grounding(monkeypatch, change):
    desk = Calendar(monkeypatch)
    body, first, second = instructions(desk, "6 de abril")
    job = {}
    if change == "no_date":
        second["day"] = None
    elif change == "other_year":
        second["day"] = "2033-04-06"
    elif change == "bad_date":
        second["day"] = "2032-04-31"
    elif change == "disagree":
        first["day"] = "2032-04-07"
    elif change == "no_locator_date":
        first["locator"] = "visita completa"
    elif change == "missing_order":
        first["order"] = "Desmarque"
    elif change == "wrong_locator":
        second["locator"] = "reunião de 6 de abril"
    elif change == "wrong_service":
        first["service_quotes"][1] = "Design"
    elif change == "wrong_ids":
        first["services"][1] = "other"
    elif change == "subset":
        first.update(services=["f-23"], service_quotes=["pedicure"])
    elif change == "reverse":
        first["services"].reverse()
    elif change == "different_visit":
        second["visit"] = "other"
    elif change == "partial":
        second["decision"] = "cancel_my_stage_now"
    elif change == "check_cancel":
        job["op"] = "check_cancel"
    elif change == "other_date":
        body += " Ou a de 7 de abril."
    elif change == "another_number":
        body += " Dia 17 também serve."
    elif change == "wrong_request":
        job["services"] = ["f-82"]
    elif change == "wrong_start":
        first["start"] = "18:00"
    elif change == "no_authority":
        job["consent"] = None
    elif change == "third_party":
        job["subject"] = "other"
    row, _ = desk.turn(
        message=body,
        author=first,
        request_changes=job,
        review=vote("customer", "agenda", cancel_scope=second),
        repair=answer("Pode esclarecer o pedido?"),
        again=vote("customer"),
    )
    assert not desk.writes and not row.get("receipt_reported")


@pytest.mark.parametrize("late", [True, False])
@pytest.mark.parametrize("day", ["2032-04-06", "2033-04-06"])
def test_another_visit_with_the_same_day_and_month_is_ambiguous(monkeypatch, late, day):
    desk = Calendar(monkeypatch)
    desk.cal.future.append(dict(desk.visit, id="other", day=day, items=desk.visit["items"][:1]))
    if not late:
        desk.context["visits"] = desk.cal.visits()
    body, first, second = instructions(desk, "06/04")
    row, _ = desk.turn(
        message=body,
        author=first,
        review=vote("customer", "agenda", cancel_scope=second),
        repair=answer("Pode esclarecer a visita?"),
        again=vote("customer"),
    )
    assert not desk.writes and not row.get("receipt_reported")
    assert desk.checked == ([("cancel", True)] if late else [("check_cancel", False)])
    if late:
        assert row["evidence"]["agenda_proof"]["kind"] == "expired"


@pytest.mark.parametrize(
    "when",
    [
        "06/04/2033",
        "06/04/32",
        "16 de abril",
        "6 de abril de 2033",
        "6 de abrilzinho",
        "6 de maio",
        "106/04",
        "06/041",
        "amanhã",
    ],
)
def test_only_the_complete_literal_may_support_an_omitted_date(monkeypatch, when):
    desk = Calendar(monkeypatch)
    body, first, second = instructions(desk, when)
    a, b = (cancel_visit.Scope.model_validate(value) for value in (first, second))
    assert not cancel_visit._cited_date(a, b, body)
