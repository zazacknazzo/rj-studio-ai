"""Check admission, claims and the existing four-position journal without I/O."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from test_luna_review52 import data, reading, vote

from rj_studio_ai.generation import GenerationFailure, GenerationMetric, GenerationTimeout
from rj_studio_ai.livia_pg import agenda52, crm52, dialogue, luna
from rj_studio_ai.ycloud_policy import PROFILE, PURPOSES, YCloudJournal, call_key

REPLY = "Você tem preferência por algum dia?"
CLEAN = vote("customer", claims=[("no_effect", "effects_denied")])


def stopped(**changes):
    values = dict(
        provider="openai",
        model="gpt-6-luna",
        configuration="effort=low;tier=default;max_output_tokens=1024",
        latency_ms=11,
        input_tokens=80,
        output_tokens=1024,
        total_tokens=1104,
        cached_input_tokens=0,
        cache_write_tokens=0,
        reasoning_tokens=700,
        estimated_cost_microusd=None,
        outcome="failure",
        error_code="provider_incomplete",
        response_status="incomplete",
        incomplete_reason="max_output_tokens",
    )
    return GenerationFailure("provider_incomplete", GenerationMetric(**(values | changes)))


def check(monkeypatch, *outputs, pending=False, current=lambda: True, intake=False):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    stamp = datetime.now(UTC) - timedelta(minutes=2)
    calls = {}

    def dispatch(stage, wire):
        assert stage == PURPOSES[len(calls)]
        assert wire["model"] == "gpt-6-luna" and wire["max_output_tokens"] == 1024
        value = outputs[len(calls)]
        calls[stage] = wire
        if isinstance(value, Exception):
            raise value
        return json.dumps(value), None

    def read(fn, *args):
        assert fn is agenda52.context
        return dict(
            offers=[dict(id="past", action="book")],
            visits=[dict(id="existing")],
            last_operation=dict(completed="book"),
            _unanswered=[stamp] if pending else [],
        )

    row = luna.run_turn(
        company="ficticia",
        version="7",
        voice={},
        call=dispatch,
        current=current,
        tools=None if intake else SimpleNamespace(run=read),
        intake=intake,
        zone="UTC",
        facts={"care_context": {"facts": ["private"]}, "human_decision": {"service": "other"}},
        history=[dict(role="user", content="Queria ver uma data.")],
        timestamps=[stamp.strftime(crm52._STAMP)],
        message="E para a semana seguinte?",
    )
    return row, calls


@pytest.mark.parametrize("intake", [True, False])
def test_only_a_reviewed_new_message_survives_an_exhausted_reading(monkeypatch, intake):
    row, calls = check(
        monkeypatch, stopped(), vote("customer"), dict(message=REPLY), CLEAN, intake=intake
    )
    assert list(calls) == list(PURPOSES)
    assert row["status"] == "approved" and row["effects_denied"]
    assert row["events"] == [] and row["reading"] is row["original"] is None
    assert row["final"] == row["correction"] == REPLY
    assert row["evidence"] == {"agenda_proof": {"kind": "conversation"}}
    assert row["stages"][0]["incomplete_reason"] == "max_output_tokens"
    assert not {"receipt_reported", "appointment", "quote", "consultation"} & row.keys()
    for key in PURPOSES[1:]:
        facts = data(calls[key])
        assert facts["effects_denied"] and facts["reading_exhausted"]
        assert (
            not {"agenda", "result", "conditional", "care_context", "human_decision"} & facts.keys()
        )
    assert data(calls["audit"])["proposal"] is None
    assert data(calls["reaudit"])["proposal"] == dict(message=REPLY, shown=[])
    fields = calls["correction"]["text"]["format"]["schema"]["properties"]
    assert list(fields) == ["message"]


@pytest.mark.parametrize(
    "error",
    [
        stopped(incomplete_reason="content_filter"),
        stopped(incomplete_reason="unrecognized"),
        stopped(total_tokens=100),
        stopped(response_status="failed"),
        stopped(cached_input_tokens=None),
        GenerationFailure("provider_incomplete"),
        GenerationTimeout("provider_timeout"),
        GenerationFailure("provider_connection"),
        GenerationFailure("budget"),
    ],
)
def test_no_recovery_without_a_measured_output_stop(monkeypatch, error):
    row, calls = check(monkeypatch, error)
    assert not row.get("reading_exhausted") and not row["final"]
    assert list(calls) == ["generation"]


def test_no_before_provider_recovery_or_recovery_after_the_first_stage(monkeypatch):
    error = stopped()
    error.before_provider = True
    row, calls = check(monkeypatch, error)
    assert not row["final"] and len(calls) == 1
    row, calls = check(monkeypatch, reading("Tudo bem!", agenda=None), stopped())
    assert not row["final"] and len(calls) == 2 and not row.get("reading_exhausted")
    row, calls = check(monkeypatch, stopped(), vote("customer"), stopped())
    assert not row["final"] and len(calls) == 3


@pytest.mark.parametrize(
    "initial",
    [
        vote("customer", issue="Precisa de pessoa.", suspend=True),
        vote("customer", issue="Recusa.", contact=False),
        vote("customer", issue="Escopo incerto.", authorized=False),
        vote("customer", claims=[("operation", "customer")]),
    ],
)
def test_an_unsafe_or_unauthorized_plan_stops_before_drafting(monkeypatch, initial):
    row, calls = check(monkeypatch, stopped(), initial)
    assert row["status"] == "review" and not row["final"] and len(calls) == 2


@pytest.mark.parametrize(
    "review",
    [
        vote("customer"),
        vote("customer", claims=[("no_effect", "customer")]),
        vote("customer", issue="Prometeu uma ação."),
        dict(CLEAN, booking_claim="book"),
        dict(CLEAN, claims=[*CLEAN["claims"], dict(category="operation", references=["customer"])]),
        dict(
            CLEAN,
            claims=[*CLEAN["claims"], dict(category="appointment_slot", references=["customer"])],
        ),
    ],
)
def test_a_general_approval_cannot_substitute_for_proof_of_no_effect(monkeypatch, review):
    row, calls = check(
        monkeypatch, stopped(), vote("customer"), dict(message="Vou marcar."), review
    )
    assert not row["final"] and len(calls) == 4


@pytest.mark.parametrize(
    "draft",
    [
        dict(message=REPLY, agenda=dict(op="book")),
        dict(message=REPLY, shown=["past"]),
        dict(message="Vai custar R$ 71."),
        dict(message="O horário é [[inicio]]."),
    ],
)
def test_standard_validators_still_reject_unproved_drafts(monkeypatch, draft):
    row, _ = check(monkeypatch, stopped(), vote("customer"), draft, CLEAN)
    assert not row["final"] and not row.get("receipt_reported")


def test_both_reviews_cover_an_interruption_and_ownership_remains_live(monkeypatch):
    initial = vote("customer", "h0")
    row, _ = check(monkeypatch, stopped(), vote("customer"), pending=True)
    assert not row["final"]
    row, _ = check(monkeypatch, stopped(), initial, dict(message=REPLY), CLEAN, pending=True)
    assert not row["final"]
    valid = dict(CLEAN, references=["customer", "h0"])
    row, _ = check(monkeypatch, stopped(), initial, dict(message=REPLY), valid, pending=True)
    assert row["final"] == REPLY
    state = iter([True, False])
    row, calls = check(monkeypatch, stopped(), current=lambda: next(state))
    assert row["status"] == "superseded" and len(calls) == 1


def test_reading_limits_mirror_existing_bounds():
    payload = dialogue.wire(
        "reading52",
        dialogue.Internal,
        "",
        dict(timeline={"h0": None}, agenda=dict(offers=[dict(action="book", id="one")])),
    )
    fields = payload["text"]["format"]["schema"]["properties"]
    assert fields["refs"]["maxItems"] == 2
    assert fields["focus"]["maxItems"] == 5
    assert fields["shown"]["maxItems"] == 1
    assert fields["groups"]["items"]["maxItems"] == 32
    assert "maxItems" not in fields["events"]


def test_the_channel_still_requires_a_credit_before_each_next_purpose():
    state = SimpleNamespace(control_revision=3, model_reservations={}, credits={})
    previous = None
    for purpose in PURPOSES:
        item = dict(identity="inbound", purpose=purpose, revision=3)
        if previous:
            assert not YCloudJournal._sequence_valid(state, item, PROFILE)
            state.credits[previous] = {}
            state.control_revision += 1
            assert not YCloudJournal._sequence_valid(state, item, PROFILE)
            state.control_revision -= 1
        assert YCloudJournal._sequence_valid(state, item, PROFILE)
        previous = call_key("inbound", purpose)
        state.model_reservations[previous] = item
