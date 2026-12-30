"""Contradictions at the boundary between a reviewed plan and its actual outcome."""

import pytest
from test_luna_identity54 import Capture, action
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


class Pending(Capture):
    def run(self, method, *args):
        before = super().run(method, *args)
        if method == dialogue.agenda52.context:
            before["offers"][0]["stages"][0]["at"] = "14:00"
            before.update(
                prior_display=["xy1"],
                pending_name="xy1",
                identity=dict(name_required=True),
                identified=False,
                visits=[],
            )
        return before

    def execute(self, job, approved):
        return dict(super().execute(job, approved), visit="Design às 14h com Rosa")


def test_reply_and_audit_do_not_confuse_the_old_snapshot_with_the_receipt():
    board = Pending()
    draft = reading(agenda=action(), introduction=dict(value="Taís Lima", value_source="customer"))
    reply = "Reservei seu design com a Rosa. Ficou pras 14h!"
    row, calls = run(
        draft,
        vote("agenda", "customer", "h0"),
        history=[
            dict(role="user", content="Reserva o das 14h pra mim"),
            dict(role="assistant", content="Qual seu nome completo?"),
        ],
        message="taís lima",
        tools=board,
        repair=answer(reply),
        again=vote(
            "result",
            claims=[("operation", "result"), ("visit_status", "result")],
            booking_claim="book",
        ),
    )
    assert board.calls == [("book", True)]
    for stage in ("generation", "audit"):
        snapshot = data(calls[stage])["agenda"]
        assert snapshot["pending_name"] == "xy1" and snapshot["identity"]["name_required"]
    for stage in ("correction", "reaudit"):
        context = data(calls[stage])
        assert context["result"]["visit"] == "Design às 14h com Rosa"
        assert "saved" not in context["result"]
        after = context.get("agenda", {})
        assert not after.get("offers") and not after.get("pending_name")
        assert not after.get("prior_display") and "visits" not in after
        assert "identity" not in after and "identified" not in after
    assert row["final"] == reply and row["receipt_reported"]


@pytest.mark.parametrize("operation", sorted(dialogue.agenda52.WRITES))
def test_only_a_receipt_with_a_bound_visit_supports_its_new_state(operation):
    check = vote("result", claims=[("visit_status", "result")])
    data = dict(proposal=answer(""), result=dict(kind="receipt", completed=operation))
    assert dialogue.operational_error(check, data)
    data["result"]["visit"] = "Design às 14h"
    assert not dialogue.operational_error(check, data)
    data["result"]["kind"] = "conflict"
    assert dialogue.operational_error(check, data)


def test_waiting_for_identity_can_restate_the_verified_option_without_claiming_a_booking():
    slot = dict(id="a", action="book")
    candidate = dict(
        agenda=dict(offers=[slot]),
        result=dict(kind="need_name", options=[slot]),
        proposal=dict(shown=["a"], message="Tenho as 14h. Me passa seu nome completo?"),
    )
    availability = vote("result", claims=[("availability", "result")])
    assert not dialogue.operational_error(availability, candidate)
    claim = vote("result", claims=[("operation", "result")], booking_claim="book")
    assert dialogue.operational_error(claim, candidate)
    candidate["proposal"]["shown"] = ["b"]
    assert dialogue.operational_error(availability, candidate)


@pytest.mark.parametrize("action", ["confirm", "cancel"])
def test_status_option_is_never_proof_of_a_free_slot(action):
    option = dict(id="abc", action=action, visit="prior")
    state = dict(agenda=dict(offers=[option]), proposal=dict(shown=["abc"]))
    check = vote("agenda", claims=[("availability", "agenda")])
    assert dialogue.operational_error(check, state)


def test_old_offer_cannot_prove_an_unrelated_option():
    state = dict(agenda=dict(offers=[dict(id="a", action="book")]), proposal=dict(shown=["b"]))
    check = vote("agenda", claims=[("availability", "agenda")])
    assert dialogue.operational_error(check, state)


@pytest.mark.parametrize("overflow", [False, True])
def test_interrupted_choice_kept_to_the_wire_limit_or_diagnosed_before_any_call(overflow):
    import json
    from datetime import UTC, datetime

    from rj_studio_ai.livia_pg import crm52

    stamp = datetime.now(UTC)

    class Interrupted(Capture):
        def run(self, method, *args):
            before = super().run(method, *args)
            if method == dialogue.agenda52.context:
                before["_unanswered"] = [stamp]
            return before

    def exchange(padding):
        board = Interrupted()
        row, calls = run(
            reading(agenda=action(), introduction=dict(value="Ana Dias", value_source="customer")),
            vote(
                "h0",
                "customer",
                "agenda",
                sequence_review=dict(h0="consistent", customer="consistent"),
            ),
            message="ana dias",
            history=[dict(role="user", content="Pode marcar o primeiro.")],
            timestamps=[stamp.strftime(crm52._STAMP)],
            zone="UTC",
            facts=dict(service_guidance="x" * padding),
            tools=board,
            repair=answer("Marquei o primeiro."),
            again=vote("result", claims=[("operation", "result")], booking_claim="book"),
        )
        return board, row, calls

    def size(request):
        return len(json.dumps(request, ensure_ascii=False).encode())

    # Fit between the history target and the actual request bound, then exceed it.
    _, _, reference = exchange(0)
    padding = (32000 if overflow else 27400) - size(reference["generation"])
    board, row, calls = exchange(padding)
    if overflow:
        assert not board.calls and not calls and not row["final"]
        assert row.get("failure") in {"interrupted_history", "context_limit"}
        return
    assert board.calls == [("book", True)] and row["receipt_reported"]
    assert all(size(w) + 1024 <= 32768 for w in calls.values())
    for wire in calls.values():
        assert data(wire)["agenda"]["unanswered"] == ["h0"]
