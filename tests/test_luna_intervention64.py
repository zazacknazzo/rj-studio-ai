"""Scripted interventions must stop the conversation and flag the reception queue."""

from datetime import UTC, datetime

import pytest
from test_luna_review52 import answer, reading, run, vote

from rj_studio_ai.handoff import HandoffReason
from rj_studio_ai.livia_local.state import REASONS
from rj_studio_ai.livia_pg import turn


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def test_explicit_takeover_without_risk_is_silent_and_visible_to_reception():
    message = "Quero falar com uma pessoa da equipe, por favor."
    event = dict(
        kind="handoff",
        subject="self",
        quote=message,
        service=None,
        field=None,
        value=None,
        when=None,
        condition=None,
    )
    row, calls = run(
        reading("Já chamei alguém.", events=[event]),
        None,
        message=message,
        history=[],
        timestamps=[],
    )
    assert list(calls) == ["generation"]
    assert row["status"] == "review" and row["final"] is None
    reason = turn.review_reason(row)
    assert reason == HandoffReason.IMMEDIATE_INTERVENTION
    assert REASONS[reason] == "Atendimento humano prioritário"


def test_queue_prioritizes_the_intervention_without_overriding_contact_policy():
    pytest.importorskip("psycopg")
    from rj_studio_ai.livia_pg import tasks

    reason = HandoffReason.IMMEDIATE_INTERVENTION
    message = "Quero falar com uma pessoa da equipe, por favor."
    now = datetime.now(UTC)
    person = dict(id="customer", leads=[])
    chat = dict(
        id="chat",
        pending=True,
        issue=dict(reason=REASONS[reason]),
        messages=[dict(author="Cliente", at=int(now.timestamp() * 1000), text=message)],
    )
    (item,) = tasks._signals(person, chat, now)
    assert item["urgent"] and item["reason"] == REASONS[reason]
    assert item["action"] == "Conferir conversa agora"
    (restricted,) = tasks._signals(person, chat, now, dict(pending=True))
    assert restricted["action"] == "Conferir se cabe resposta"
    chat["messages"].append(dict(author="Cliente", at=chat["messages"][0]["at"] + 1, text="PARE"))
    assert not list(tasks._signals(person, chat, now))


@pytest.mark.parametrize("second_check", [False, True])
def test_auditor_suspension_keeps_the_reason_private(second_check):
    stop = vote("customer", suspend=True, issue="Detalhe reservado à auditoria.")
    row, _ = run(
        reading("Vou conferir."),
        vote("customer", issue="Refaça a resposta.") if second_check else stop,
        repair=answer("Entendi.") if second_check else None,
        again=stop if second_check else None,
    )
    assert row["final"] is None and row["status"] == "review"
    assert turn.review_reason(row) == HandoffReason.IMMEDIATE_INTERVENTION


@pytest.mark.parametrize(
    "details",
    [
        dict(handoff=True, validation="identity_review", events=[]),
        dict(audit=dict(contact=False, suspend=False)),
        dict(events=[dict(kind="handoff")]),
        dict(status="timeout", audit=dict(suspend=True)),
    ],
)
def test_other_reviews_are_not_intervention_alerts(details):
    assert turn.review_reason({"status": "review"} | details) == HandoffReason.HUMAN_REVIEW_REQUIRED
