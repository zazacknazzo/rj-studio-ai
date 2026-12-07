"""Authenticated provider-envelope skew must not discard a fresh customer turn."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_ycloud_live import OPERATOR, adapter, composition, event, process_ready, wire

from rj_studio_ai.delivery import OutboundDeliveryRunner


@pytest.fixture
def resumed(tmp_path, monkeypatch):
    _, app, model, api = composition(tmp_path)
    received = datetime.now(UTC)

    class ResumeTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return received - timedelta(seconds=4)

    with monkeypatch.context() as clock:
        clock.setattr("rj_studio_ai.ycloud_policy.datetime", ResumeTime)
        response = TestClient(app).post(
            "/ops/activate", headers={"Authorization": "Bearer " + OPERATOR}
        )
        assert response.status_code == 200
    yield app, model, api, received
    app.state.journal.close()
    app.state.lease.close()


def incoming(received, *, identity="fresh-skew", envelope_ms=227, source_seconds=-1):
    value = adapter().receive(wire(event(identity=identity))).events[0]
    return replace(
        value,
        metadata=replace(
            value.metadata,
            occurred_at=received + timedelta(milliseconds=envelope_ms),
            message_occurred_at=received + timedelta(seconds=source_seconds),
        ),
    )


def individual_resume(store, received):
    first = incoming(received, identity="establish", envelope_ms=-2000, source_seconds=-3)
    store.record_webhook_events((first,), require_message_provenance=True, now=received)
    lifecycle = store.get_generation(
        provider="ycloud", provider_message_id=first.provider_message_id
    )
    store.suppress_generation(first, now=received)
    opaque = store.automation_identifier(lifecycle.inbound_message_id)
    state = store.get_automation_state(opaque)
    state = store.change_automation(
        opaque,
        "pause",
        uuid4().hex,
        state["revision"],
        "synthetic-test",
        now=received - timedelta(seconds=3),
    )
    store.change_automation(
        opaque,
        "resume",
        uuid4().hex,
        state["revision"],
        "synthetic-test",
        now=received - timedelta(seconds=2),
    )


@pytest.mark.parametrize("individual", [False, True])
@pytest.mark.parametrize("envelope_ms", [227, 1000])
def test_fresh_source_survives_bounded_envelope_skew_and_mock_delivery(
    resumed, individual, envelope_ms
):
    app, model, api, received = resumed
    store = app.state.store
    if individual:
        individual_resume(store, received)
    message = incoming(received, envelope_ms=envelope_ms)
    store.record_webhook_events((message,), require_message_provenance=True, now=received)
    lifecycle = store.get_generation(
        provider="ycloud", provider_message_id=message.provider_message_id
    )
    assert lifecycle.state.value == "retryable"
    with store._connect() as db:
        row = db.execute(
            "SELECT occurred_at,message_occurred_at FROM inbound_event_receipts "
            "WHERE provider='ycloud' AND provider_message_id=?",
            (message.provider_message_id,),
        ).fetchone()
    assert tuple(datetime.fromisoformat(value) for value in row) == (
        message.metadata.occurred_at,
        message.metadata.message_occurred_at,
    )
    # Duplicated provider receipts never create another generation.
    store.record_webhook_events((message,), require_message_provenance=True, now=received)
    assert process_ready(app) is not None
    delivery = OutboundDeliveryRunner(store, app.state.sender, 1, provider="ycloud").run_once()
    assert delivery.state.value == "accepted"
    assert len(api.sent) == 1
    assert len(model.contexts) == 1
    assert process_ready(app) is None


@pytest.mark.parametrize("individual", [False, True])
@pytest.mark.parametrize(
    "case", ["envelope_too_far", "future_source", "before_cutoff", "no_source"]
)
def test_skew_allowance_never_admits_invalid_or_pre_resume_source(resumed, individual, case):
    app, model, api, received = resumed
    store = app.state.store
    if individual:
        individual_resume(store, received)
    message = incoming(
        received,
        envelope_ms=1001 if case == "envelope_too_far" else 227,
        source_seconds=0.001 if case == "future_source" else -5 if case == "before_cutoff" else -1,
    )
    if case == "no_source":
        message = replace(message, metadata=replace(message.metadata, message_occurred_at=None))
    store.record_webhook_events((message,), require_message_provenance=True, now=received)
    lifecycle = store.get_generation(
        provider="ycloud", provider_message_id=message.provider_message_id
    )
    assert lifecycle.state.value == "suppressed"
    assert process_ready(app) is None
    assert not model.contexts and not api.sent


@pytest.mark.parametrize("provider", ["meta", "twilio"])
def test_other_provider_ingress_keeps_strict_envelope_time(tmp_path, provider):
    from rj_studio_ai.persistence import SqliteConversationStore

    received = datetime.now(UTC)
    store = SqliteConversationStore(tmp_path / (provider + ".db"))
    store.initialize()
    message = replace(incoming(received), provider=provider)
    store.record_webhook_events(
        (message,),
        require_message_provenance=True,
        generation_admission_after=received - timedelta(seconds=4),
        now=received,
    )
    lifecycle = store.get_generation(
        provider=provider, provider_message_id=message.provider_message_id
    )
    assert lifecycle.state.value == "suppressed"


def test_envelope_skew_does_not_extend_original_customer_window(resumed):
    from test_ycloud_live import CUSTOMER, SENDER

    from rj_studio_ai.domain import OutboundMessage

    app, model, api, received = resumed
    message = incoming(received, source_seconds=-86401)
    app.state.store.record_webhook_events((message,), require_message_provenance=True, now=received)
    assert not app.state.store.eligible(
        OutboundMessage(SENDER, CUSTOMER, "Synthetic expired window")
    )
    assert not model.contexts and not api.sent
