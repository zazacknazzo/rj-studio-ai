"""Independent scope and locked-visit checks with invented services and utterances."""

import pytest
from test_agenda52 import request
from test_luna_cancel_stage61 import NOTICE, StageCalendar
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, cancel_visit

ORDER = "Por gentileza, você retira o banho de argila da minha reserva?"
REPLY = "Retirei o banho de argila. A massagem facial continua às 13h45."


def treatment(monkeypatch):
    desk = StageCalendar(monkeypatch)
    products = [("clay", "Banho de argila"), ("massage", "Massagem facial")]
    for item, (code, name) in zip(desk.visit["items"], products, strict=True):
        item.update(service=code, name=name)
    desk.cal.view["services"] = [dict(id=k, name=n) for k, n in products]
    desk.context["visits"] = desk.cal.visits()
    desk.scope = dict(
        decision="cancel_my_stage_now",
        order=ORDER,
        locator="o banho de argila",
        visit=desk.scope["visit"],
        day=None,
        start=None,
        services=["clay"],
        service_quotes=["banho de argila"],
    )
    return desk


def exchange(desk, first, second, *, message=ORDER, reply=REPLY, check=NOTICE, **changes):
    desk.message = message
    proposal = (
        request("cancel", services=["clay"], visit=desk.scope["visit"], consent="customer")
        | changes
    )
    return run(
        reading(agenda=proposal, cancel_scope=first),
        vote("customer", "agenda", cancel_scope=second),
        message=message,
        tools=desk,
        history=[],
        timestamps=[],
        repair=answer(reply),
        again=check,
    )


def test_author_and_blind_reviewer_must_distinguish_information_from_execution(monkeypatch):
    desk = treatment(monkeypatch)
    review = dict(desk.scope, order="você retira o banho de argila", locator="banho de argila")
    row, calls = exchange(desk, desk.scope, review)
    for stage in ("generation", "audit"):
        schema = calls[stage]["text"]["format"]["schema"]
        assert "cancel_scope" in schema["required"]
        order, abstain = schema["properties"]["cancel_scope"]["anyOf"]
        assert set(order["properties"]["decision"]["enum"]) == {
            "cancel_my_stage_now",
            "cancel_my_whole_visit_now",
        }
        assert {"order", "locator", "services", "service_quotes"} <= set(order["required"])
        assert abstain["required"] == ["no_order"] and not abstain["additionalProperties"]
        assert {"information", "unclear", "other"} <= set(abstain["properties"]["no_order"]["enum"])
    assert data(calls["audit"])["reading"]["agenda"] == {"op": "cancel"}
    assert "cancel_scope" not in data(calls["audit"])["reading"]
    assert row["receipt_reported"] and row["final"] == REPLY
    assert desk.writes == [dict(op="cancel_stage", service="clay", id="visit", version=3)]
    before = desk.context["visits"][0]["stages"]
    proof = row["evidence"]["agenda_proof"]
    assert proof["removed_stage"] == before[0] and proof["remaining_stages"] == before[1:]


@pytest.mark.parametrize("side", ["author", "reviewer", "both"])
@pytest.mark.parametrize("decision", ["information", "unclear", "other"])
def test_no_order_cannot_become_a_whole_visit_proposal_or_a_write(monkeypatch, side, decision):
    desk = treatment(monkeypatch)
    abstain = dict(no_order=decision)
    row, _ = exchange(
        desk,
        desk.scope if side == "reviewer" else abstain,
        desk.scope if side == "author" else abstain,
        services=[],
        reply="Qual alteração você quer fazer?",
        check=vote("customer"),
    )
    assert desk.checked == [("check_cancel", False)]
    assert not desk.writes and not desk.shown
    assert row["evidence"]["agenda_proof"]["kind"] == "missing_visit"
    assert not row.get("receipt_reported")


def test_an_information_request_does_not_need_an_agenda_operation(monkeypatch):
    desk = treatment(monkeypatch)
    question = "Existe uma taxa se eu retirar o banho de argila?"
    response = "Não tenho a regra sobre essa taxa."
    row, _ = run(
        reading(response, agenda=None, cancel_scope=dict(no_order="information")),
        vote("customer"),
        message=question,
        tools=desk,
        history=[],
        timestamps=[],
    )
    assert row["final"] == response and not desk.checked and not desk.writes


@pytest.mark.parametrize("change", ["null", "quote", "different", "owner", "version", "another"])
def test_a_polite_request_still_needs_two_proofs_and_one_live_target(monkeypatch, change):
    desk = treatment(monkeypatch)
    first, second = desk.scope, desk.scope
    if change == "null":
        first = second = None
    elif change == "quote":
        first = dict(first, service_quotes=["aromaterapia"])
    elif change == "different":
        second = dict(second, services=["massage"])
    elif change == "owner":
        desk.visit["customer"] = "unrelated"
    elif change == "version":
        desk.visit["version"] += 1
    elif change == "another":
        desk.cal.future.append(dict(desk.visit, id="also-matches"))
    row, _ = exchange(desk, first, second, reply="Qual visita?", check=vote("customer"))
    assert not row.get("receipt_reported") and not desk.writes and not desk.shown
    if change in {"owner", "version", "another"}:
        assert row["evidence"]["agenda_proof"] == {"kind": "expired"}
    else:
        assert desk.checked == [("check_cancel", False)]


def test_a_non_executing_whole_visit_check_remains_available():
    job = request("check_cancel", services=[], visit="booking", consent=None)
    check = cancel_visit.lookup(
        agenda52.Request.model_validate(job), dict(no_order="information"), {}
    )
    assert check.op == "check_cancel" and check.visit == "booking" and check.consent is None


@pytest.mark.parametrize("swap", [False, True])
def test_discontinuous_order_is_bound_to_the_unchanged_inbound(monkeypatch, swap):
    desk = treatment(monkeypatch)
    body = "Retire, por gentileza, o banho de argila da reserva."
    whole = dict(desk.scope, order=body)
    split = dict(desk.scope, order="Retire; o banho de argila", locator="banho; argila")
    first, second = (whole, split) if swap else (split, whole)
    row, _ = exchange(desk, first, second, message=body)
    assert row["reading"]["agenda"]["consent"] == body
    assert row["receipt_reported"] and row["final"] == REPLY
    assert desk.writes == [dict(op="cancel_stage", service="clay", id="visit", version=3)]


@pytest.mark.parametrize(
    "order,locator,extra",
    [
        ("Retire; o banho de argila", "o banho de argila", " Retire."),
        ("Retire; da reserva", "o banho de argila", " o banho de argila"),
        ("Retire; o banho de argila", "outra coisa", ""),
        ("Retire; o banho de argila", "argila; banho", ""),
        ("Retire; o banho de argila", "banho; ; argila", ""),
        ("o banho; de argila", "o banho de argila", ""),
        ("o banho; de argila", "o banho; de argila", ""),
        ("Retire; o banho", "Retire, por gentileza, o banho de argila", ""),
        ("Retire; perfume", "o banho de argila", ""),
        ("o banho; Retire", "o banho de argila", ""),
        ("Retire; Retire", "o banho de argila", ""),
        ("Retire, por; por gentileza", "o banho de argila", ""),
        ("Retire;; o banho", "o banho de argila", ""),
        ("Retire; ", "o banho de argila", ""),
        (";Retire", "o banho de argila", ""),
        ("Retire; .", "o banho de argila", ""),
        ("tire; argila", "o banho de argila", ""),
        ("Reti; argila", "o banho de argila", ""),
    ],
)
def test_ambiguous_or_unproved_split_order_cannot_remove_any_stage(
    monkeypatch, order, locator, extra
):
    desk = treatment(monkeypatch)
    body = "Retire, por gentileza, o banho de argila da reserva." + extra
    first = dict(desk.scope, order=body)
    second = dict(desk.scope, order=order, locator=locator)
    row, _ = exchange(
        desk, first, second, message=body, reply="Qual é o ajuste?", check=vote("customer")
    )
    assert not desk.writes and not row.get("receipt_reported") and not desk.shown
    assert desk.checked == [("check_cancel", False)]
