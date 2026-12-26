"""Single-source authority, explicit sequence coverage and moved prices."""

from datetime import UTC, datetime, timedelta

import pytest
from test_luna_identity54 import Capture, action
from test_luna_review52 import FACTS, answer, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize("decision", ["consistent", "conflict", "unclear", None])
def test_final_entry_in_interruption_needs_its_own_review(decision):
    stamp = datetime.now(UTC) - timedelta(seconds=20)

    class Interrupted(Capture):
        def run(self, fn, *args):
            state = super().run(fn, *args)
            if fn == dialogue.agenda52.context:
                state["_unanswered"] = [stamp]
            return state

    board = Interrupted()
    check = {"h0": "consistent"}
    if decision:
        check["customer"] = decision
    row, calls = run(
        reading(agenda=action(), introduction=dict(value="ana ramos", value_source="customer")),
        vote("agenda", "h0", sequence_review=check),
        message="ana ramos",
        tools=board,
        zone="UTC",
        history=[dict(role="user", content="Sim, pode marcar.")],
        timestamps=[stamp.strftime(crm52._STAMP)],
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    schema = calls["audit"]["text"]["format"]["schema"]
    assert schema["properties"]["sequence_review"]["required"] == ["h0", "customer"]
    assert "sequence_review" not in calls["reaudit"]["text"]["format"]["schema"]["properties"]
    assert bool(board.calls) == (decision == "consistent")
    assert bool(row.get("effects_denied")) == (decision != "consistent")


@pytest.mark.parametrize("changed", [True, False])
def test_only_the_same_linked_name_can_be_discarded_without_refresh(changed):
    class Linked(Capture):
        def run(self, fn, *args):
            if fn == dialogue.agenda52.matches_linked_customer:
                return not changed
            state = super().run(fn, *args)
            if fn == dialogue.agenda52.context:
                state["identity"] = dict(full_name_on_file=True, name_required=False)
            return state

    board = Linked()
    row, calls = run(
        reading(
            "Até mais!", agenda=None, introduction=dict(value="Ana Silva", value_source="customer")
        ),
        vote("customer"),
        message="até",
        history=[dict(role="user", content="sou ana silva")],
        tools=board,
        timestamps=["2026-12-25 11:10"],
    )
    if changed:
        assert row["failure"] == "name_origin" and "audit" not in calls
    else:
        assert row["identity_echo_ignored"] and row["final"] and not row["events"]
    assert not board.calls


@pytest.mark.parametrize("value", [None, 13600, 13700])
def test_transfer_needs_matching_per_item_charges(value):
    proof = dict(
        kind="receipt",
        completed="reschedule",
        charges=[dict(service="iris", cents=6300), dict(service="verb", cents=value)],
    )
    result = dialogue.transfer_price(proof, FACTS)
    if value == 13700:
        assert result[0]["total_cents"] == 20000
    else:
        assert not result
    assert not dialogue.transfer_price(dict(proof, kind="expired"), FACTS)


def test_open_question_only_proves_pending_status():
    data = dict(proposal=answer(""), pending_consultation=dict(service="iris", version=1))
    for kind in ["operation", "fact"]:
        check = vote("pending_consultation", claims=[(kind, "pending_consultation")])
        assert bool(dialogue.operational_error(check, data)) == (kind == "operation")
