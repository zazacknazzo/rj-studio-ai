"""The client's initial request precedes delivery of the actual status option."""

import pytest
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


class Pending:
    current = True

    def __init__(self, action):
        self.action = action
        self.shown = []

    def run(self, fn, *args):
        if fn == dialogue.agenda52.context:
            return dict(
                offers=[],
                last_operation=dict(completed=self.action),
                visits=[dict(id="current", day="2027-01-07")],
            )
        assert fn == dialogue.agenda52.carry
        self.shown.extend(args[1])
        return True

    def execute(self, job, approved):
        assert job.visit == "current" and job.op == "check_" + self.action
        assert not approved
        return dict(
            kind="check",
            requires_acceptance=True,
            options=[
                dict(
                    id="pending",
                    action=self.action,
                    visit="current",
                    day="2027-01-07",
                    finish="11:00",
                    stages=[dict(id="iris", at="10:00")],
                )
            ],
        )


def ask(monkeypatch, action, message, shown, review):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    desk = Pending(action)
    row, calls = run(
        reading(agenda=request("check_" + action, services=[], visit="current")),
        vote("agenda", "customer", "result"),
        message="Preciso cancelar e depois vejo outra data." if action == "cancel" else "Vou sim.",
        history=[],
        timestamps=[],
        tools=desk,
        repair=dict(message=message, shown=shown),
        again=review,
    )
    return row, calls, desk


@pytest.mark.parametrize(
    "action,message",
    [("cancel", "Cancelo o design de quinta às 10h?"), ("confirm", "Confirmo sua presença?")],
)
def test_only_the_current_status_question_reaches_delivery(monkeypatch, action, message):
    row, calls, desk = ask(
        monkeypatch,
        action,
        message,
        ["pending"],
        vote("result", status_question="ask_" + action),
    )
    assert row["final"] == message and desk.shown == ["pending"] and not row.get("receipt_reported")
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    for k in ("audit", "reaudit"):
        schema = calls[k]["text"]["format"]["schema"]
        assert ("status_question" in schema["required"]) == (k == "reaudit")
    schema = calls["correction"]["text"]["format"]["schema"]
    shown = schema["properties"]["shown"]
    assert shown["items"]["enum"] == ["pending"]
    assert shown["minItems"] == shown["maxItems"] == 1
    assert data(calls["reaudit"])["proposal"] == dict(message=message, shown=["pending"])


@pytest.mark.parametrize(
    "message,shown,review",
    [
        ("Cancelei.", [], vote("result", claims=[("fact", "result")])),
        ("Cancelei.", ["pending"], vote("result", status_question="reported")),
        ("Cancelei.", ["pending"], vote("result", claims=[("fact", "result")])),
        ("Confirmo a presença?", ["pending"], vote("result", status_question="ask_confirm")),
        ("Quer cancelar?", [], vote("result", status_question="ask_cancel")),
        ("Quer cancelar?", ["other"], vote("result", status_question="ask_cancel")),
        ("Quer cancelar?", ["pending"], vote("agenda", status_question="ask_cancel")),
        ("Cancelo o das 14h?", ["pending"], vote("result", status_question="ask_cancel")),
        ("Cancelo o dia 8?", ["pending"], vote("result", status_question="ask_cancel")),
        (
            "Já cancelei.",
            ["pending"],
            vote(
                "agenda",
                "result",
                status_question="ask_cancel",
                booking_claim="cancel",
                claims=[("operation", "agenda")],
            ),
        ),
        (
            "Cancelei.",
            ["pending"],
            vote(
                "agenda", "result", status_question="ask_cancel", claims=[("operation", "agenda")]
            ),
        ),
    ],
)
def test_check_does_not_reuse_an_earlier_receipt_or_silent_approval(
    monkeypatch, message, shown, review
):
    row, _, desk = ask(monkeypatch, "cancel", message, shown, review)
    assert row["status"] == "review" and not row["final"] and not desk.shown
    assert not row.get("receipt_reported")


def test_current_status_lookup_supports_the_question_only(monkeypatch):
    row, _, desk = ask(
        monkeypatch,
        "cancel",
        "Você quer cancelar o horário de quinta às 10h?",
        ["pending"],
        vote("result", status_question="ask_cancel", claims=[("visit_status", "result")]),
    )
    assert row["final"] and desk.shown == ["pending"]
    assert not row.get("receipt_reported")
