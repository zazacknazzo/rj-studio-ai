"""Independent CRM decision checks even when the reply itself is approved."""

import pytest
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


def event(kind, service="iris"):
    return dict(
        kind=kind,
        service=service,
        subject="self",
        field=None,
        value=None,
        when=None,
        condition=None,
    )


@pytest.mark.parametrize("kind", ["withdraw", "objection", "refuse"])
@pytest.mark.parametrize(
    "decision",
    ["unsupported", "unclear", None, "customer_decision", "end_interest", "selection_only"],
)
def test_negative_decision_is_independent_of_free_form_approval(monkeypatch, kind, decision):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    events = [event("query", "verb"), event(kind, None if kind == "refuse" else "iris")]
    plan = reading("Entendi.", events=events)
    decisions = {"e1": decision} if decision else None
    row, calls = run(
        plan,
        vote("customer", decisions=decisions),
        repair=answer("Tudo bem."),
        again=vote("customer"),
        message="Minha irmã mesma vai ligar pra vocês.",
    )
    schema = calls["audit"]["text"]["format"]["schema"]
    assert schema["properties"]["decisions"]["required"] == ["e1"]
    assert "decisions" in schema["required"]
    assert row["status"] == "approved"
    assert row["reading"]["events"][1]["kind"] == kind
    choices = schema["properties"]["decisions"]["properties"]["e1"]["enum"]
    if kind == "withdraw":
        assert "selection_only" in choices and "customer_decision" not in choices
    else:
        assert "customer_decision" in choices and "end_interest" not in choices
    if decision == ("end_interest" if kind == "withdraw" else "customer_decision"):
        assert not row.get("effects_denied") and len(calls) == 2
        return
    assert row["effects_denied"] and row["final"] == "Tudo bem."
    assert data(calls["reaudit"])["reading"]["events"] == []
    assert row["events"][1]["kind"] == ("uncertain" if kind == "refuse" else kind)


def test_decision_indices_cannot_move_between_events(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    plan = reading("Certo.", events=[event("withdraw"), event("objection", "verb")])
    row, calls = run(
        plan,
        vote("customer", decisions={"e0": "customer_decision", "e2": "customer_decision"}),
        repair=answer("Certo."),
        again=vote("customer"),
    )
    assert dialogue.decision_scopes(data(calls["audit"])) == {
        "e0": "end_interest",
        "e1": "customer_decision",
    }
    assert row["effects_denied"]
