"""A permissive reviewer must still supply matching proof of the claimed change."""

import pytest
from test_luna_review52 import CalendarSpy, answer, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


WRITES = sorted(dialogue.agenda52.WRITES)


@pytest.mark.parametrize("claimed", WRITES)
@pytest.mark.parametrize("done", WRITES)
def test_a_different_operation_is_not_proof(claimed, done):
    check = vote("result", claims=[("operation", "result")], booking_claim=claimed)
    data = dict(proposal=answer(""), result=dict(kind="receipt", completed=done))
    assert bool(dialogue.operational_error(check, data)) is (done != claimed)


@pytest.mark.parametrize("source", ["consultation", "callback", "field_updates", "intake"])
def test_an_internal_request_is_not_a_booking(source):
    data = {"proposal": answer(""), source: {"registered": True}}
    check = vote(source, claims=[("operation", source)])
    assert dialogue.operational_error(check, data) is None
    assert dialogue.operational_error(check | {"booking_claim": "book"}, data)


@pytest.mark.parametrize("current", [None, "reschedule", "book", "cancel", "confirm"])
def test_a_prior_receipt_cannot_cover_a_failed_action(current):
    data = dict(
        proposal=answer(""),
        agenda=dict(last_operation=dict(completed="cancel")),
        reading=dict(agenda=dict(op=current)),
    )
    check = vote("agenda", claims=[("operation", "agenda")], booking_claim="cancel")
    assert bool(dialogue.operational_error(check, data)) is bool(current)
    assert dialogue.operational_error(check | {"booking_claim": "book"}, data)


@pytest.mark.parametrize("claim", ["book", "confirm", "reschedule", "cancel"])
def test_one_book_action_and_a_disagreeing_reply(claim):
    board = CalendarSpy()
    consent = "Sim, reserve a primeira opção para mim."
    action = dict(
        op="book",
        subject="self",
        services=["iris"],
        offer="xy1",
        consent=consent,
        day=None,
        weekday=None,
        condition=None,
        name=None,
        start=None,
        earliest=None,
        latest=None,
        departure=None,
        staff=[],
        offsets=[],
        visit=None,
    )
    said = {
        "book": "Reservei.",
        "confirm": "Confirmei a presença.",
        "reschedule": "Remarquei.",
        "cancel": "Cancelei.",
    }[claim]
    row, calls = run(
        reading(agenda=action),
        vote("agenda", "customer"),
        tools=board,
        message=consent,
        repair={"message": said},
        again=vote("result", claims=[("operation", "result")], booking_claim=claim),
    )
    assert board.calls == [("book", True)]
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert bool(row["final"]) is (claim == "book")
    assert bool(row.get("receipt_reported")) is (claim == "book")
    assert "booking_claim" in calls["reaudit"]["text"]["format"]["schema"]["required"]
    assert "booking_claim" not in calls["audit"]["text"]["format"]["schema"]["properties"]
