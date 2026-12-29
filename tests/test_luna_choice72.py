"""A cited choice needs exact evidence, without requiring a particular container."""

import pytest

from rj_studio_ai.livia_pg import dialogue


def test_an_agenda_claim_is_limited_to_the_sole_approved_delivery(monkeypatch):
    from test_luna_review52 import data, vote
    from test_luna_two_visits67 import NEW, attempt

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    audit = vote("customer", "agenda", booking_claim="book", clock_roles=["arrival"])
    audit["claims"] = [dict(category="operation", references=["customer", "agenda"])]
    desk, row, calls = attempt(NEW, review=audit)
    assert desk.calls == [("book", True)]
    assert row["receipt_reported"] and row["final"] == NEW
    ctx = data(calls["audit"])
    assert not dialogue.operational_error(audit, ctx)
    agenda = ctx["agenda"]
    item = ctx["conditional"]
    for invalid in [
        dict(agenda, offers=[dict(item, day="2031-03-20")]),
        dict(agenda, offers=[item, dict(item, id="other")]),
        dict(agenda, last_shown=[]),
        dict(agenda, last_shown=["other"]),
    ]:
        assert dialogue.operational_error(audit, dict(ctx, agenda=invalid))
    assert dialogue.operational_error(audit, dict(ctx, customer="Só queria saber."))
    assert dialogue.operational_error(
        dict(audit, claims=[dict(category="operation", references=["agenda"])]), ctx
    )
    assert dialogue.operational_error(audit, dict(ctx, effects_denied=True))


@pytest.mark.parametrize("reword", [True, False])
def test_rewrite_rechecks_consent_and_same_choice_only(monkeypatch, reword):
    from test_luna_identity54 import action
    from test_luna_review52 import answer, data, reading, run, vote
    from test_luna_two_visits67 import ACCEPT, NEW, Desk

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    desk = Desk()
    initial = vote(
        "customer" if reword else "conditional",
        claims=[("operation", "conditional"), ("search_result", "conditional")],
        booking_claim="book",
        clock_roles=["arrival", "limit"],
        reword_only=reword,
        issue="Texto inadequado." if reword else None,
    )
    final = vote(
        "customer",
        "conditional",
        claims=[("operation", "conditional")],
        booking_claim="book",
        clock_roles=["arrival"],
    )
    row, calls = run(
        reading(NEW + " Você sai às 16h, no limite.", agenda=action()),
        initial,
        tools=desk,
        message=ACCEPT,
        repair=answer(NEW),
        again=final,
    )
    assert desk.calls == [("book", True)] and row["final"] == NEW and row["receipt_reported"]
    assert data(calls["reaudit"])["conditional"] == desk.offer
    ctx = data(calls["audit"])
    agenda = ctx["agenda"]
    agenda.update(pending_name=desk.offer["id"], last_shown=[])
    assert dialogue._rewrite_booking(ctx, initial)
    agenda["pending_name"] = "other"
    assert not dialogue._rewrite_booking(ctx, initial)
    agenda["pending_name"] = desk.offer["id"]
    assert not dialogue._rewrite_booking(ctx, dict(initial, authorized=False))
    assert not dialogue._rewrite_booking(ctx, dict(initial, claims=[]))
    for kind in ("operation", "no_booking", "no_effect"):
        claims = [*initial["claims"], dict(category=kind, references=["agenda"])]
        assert not dialogue._rewrite_booking(ctx, dict(initial, claims=claims))
    assert not dialogue._rewrite_booking(ctx, dict(initial, booking_claim="cancel"))
    assert not dialogue._rewrite_booking(dict(ctx, effects_denied=True), initial)


def test_search_claim_without_a_query_cannot_survive_the_second_audit(monkeypatch):
    from test_luna_identity54 import action
    from test_luna_review52 import answer, reading, run, vote
    from test_luna_two_visits67 import ACCEPT, NEW, Desk

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    desk = Desk()
    ballot = vote(
        "conditional",
        "customer",
        claims=[("operation", "conditional"), ("search_result", "conditional")],
        booking_claim="book",
        clock_roles=["arrival"],
    )
    row, calls = run(
        reading(NEW.replace("15h", "15h45"), agenda=action()),
        ballot,
        tools=desk,
        message=ACCEPT,
        repair=answer(NEW),
        again=ballot,
    )
    assert len(calls) == 4
    assert not desk.calls and not row["final"] and row["effects_denied"]
