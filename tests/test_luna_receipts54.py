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


def test_private_owner_keeps_both_decisions_without_plaintext(monkeypatch):
    import json
    from base64 import b64decode
    from types import SimpleNamespace

    from rj_studio_ai.livia_pg import live_diagnosis, owner_session

    monkeypatch.setattr(owner_session, "configured", lambda s: True)
    store = SimpleNamespace(
        settings=SimpleNamespace(installation_id="private", waha_journal_key="synthetic")
    )
    issue = "A pessoa mudou de ideia."
    result = dict(
        reading=dict(agenda=dict(op="book", consent="private message", name="Test Person")),
        identity_source="current",
        identity_on_file=False,
        audit=vote("customer", issue=issue, authorized=False),
        reaudit=vote("customer"),
        effects_denied=True,
        evidence=dict(agenda_proof=dict(kind="conversation")),
    )
    sealed = live_diagnosis.protect(store, 9, result)
    raw = live_diagnosis.box(store, 9).decrypt(b64decode(sealed))
    assert b"private message" not in raw and b"Test Person" not in raw
    decision = json.loads(raw)
    assert decision["identity"] == dict(
        source="current", on_file=False, bound_to_action=True, reconciled=None, refused=False
    )
    assert decision["op"] == "book" and decision["effects_denied"]
    assert decision["audit"]["issue"] == issue
    assert not decision["audit"]["authorized"] and decision["reaudit"]["approved"]
    assert decision["proof"] == "conversation" and decision["completed"] is None
