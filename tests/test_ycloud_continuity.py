"""Timeout isolation and conservative accounting with synthetic providers only."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from test_ycloud_continuous import AUTH, configure
from test_ycloud_continuous import continuous as continuous_fixture
from test_ycloud_live import CUSTOMER, event, post, process_ready
from test_ycloud_usage import metric

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.generation import GenerationTimeout
from rj_studio_ai.persistence import DeliveryState
from rj_studio_ai.waha_monthly_budget import MODEL
from rj_studio_ai.waha_safety import WahaSafetyError
from rj_studio_ai.ycloud_live import create_ycloud_app
from rj_studio_ai.ycloud_policy import logical_identity, reservation_details
from rj_studio_ai.ycloud_usage import confirmed_usage

continuous = continuous_fixture


def timeout_metric():
    return metric(
        outcome="failure",
        error_code="provider_timeout",
        response_status=None,
        input_tokens=None,
        output_tokens=None,
        total_tokens=None,
        cached_input_tokens=None,
        cache_write_tokens=None,
        reasoning_tokens=None,
    )


def test_timeout_retains_full_reserve_but_next_message_can_receive_reply(continuous):
    _, app, api, model, witness, _ = continuous
    client = TestClient(app)
    assert configure(app).status_code == 200
    assert client.post("/ops/activate", headers=AUTH).status_code == 200
    generate = model.generate
    calls = []

    def first_timeout(message, **kwargs):
        calls.append(message.provider_message_id)
        if len(calls) == 1:
            raise GenerationTimeout("provider_timeout", timeout_metric())
        return generate(message, **kwargs)

    model.generate = first_timeout
    first = event(identity="timeout")
    assert post(client, first).status_code == 204
    result = process_ready(app)
    assert result.state.value == "completed"
    first_id = logical_identity("wamid.timeout")
    journal = app.state.journal
    budget = journal.monthly_budget_status()
    reserved = budget["reserved_microbrl"]
    assert reserved > 0 and budget["released_microbrl"] == 0
    assert first_id in journal.retired_unknown_models
    assert first_id not in journal.known_models | journal.confirmations.keys()
    assert not journal.unresolved and app.state.store.active()
    assert not app.state.store.list_active_handoffs()
    sender = OutboundDeliveryRunner(app.state.store, app.state.sender, 1, provider="ycloud")
    assert sender.run_once().state is DeliveryState.ACCEPTED
    assert len(api.sent) == 1
    assert post(client, first).status_code == 204
    assert process_ready(app) is None
    assert post(client, event(identity="next")).status_code == 204
    assert process_ready(app).state.value == "completed"
    assert sender.run_once().state is DeliveryState.ACCEPTED
    assert calls == ["wamid.timeout", "wamid.next"] and len(api.sent) == 2
    assert first_id in witness.models and len(witness.models) == 2
    assert journal.calls == 2
    assert journal.monthly_budget_status()["reserved_microbrl"] > reserved
    journal.refresh()
    assert not journal.unresolved and first_id in journal.retired_unknown_models
    with pytest.raises(WahaSafetyError, match="usage_unresolved"):
        journal.confirm_usage(first_id, confirmed_usage(metric()))
    ready = client.get("/ready", headers=AUTH).json()
    assert ready["unconfirmed_model_usage"] == 1 and ready["runtime_ready"]


def test_reservation_without_finished_settlement_cannot_be_retired(continuous):
    _, app, _, _, _, _ = continuous
    assert configure(app).status_code == 200
    journal = app.state.journal
    journal.change("resume")
    item = reservation_details(
        logical_identity("unfinished"), journal.persistent_policy["id"], 50, 20
    )
    journal.reserve(model=MODEL, input_tokens=50, output_tokens=20, model_reservation=item)
    before = journal.path.read_bytes()
    with pytest.raises(WahaSafetyError, match="not_finished"):
        journal.retire_finished_unknown_model(item["identity"])
    assert journal.path.read_bytes() == before and journal.unresolved
    assert not journal.permits_generation(CUSTOMER)


def test_retired_unknown_usage_survives_restart_without_auto_resume_or_refund(continuous):
    settings, app, api, _, witness, clock = continuous
    assert configure(app).status_code == 200
    journal = app.state.journal
    journal.change("resume")
    item = reservation_details(logical_identity("ended"), journal.persistent_policy["id"], 50, 20)
    journal.reserve(model=MODEL, input_tokens=50, output_tokens=20, model_reservation=item)
    journal.settle(known=False)
    journal.retire_finished_unknown_model(item["identity"])
    journal.retire_finished_unknown_model(item["identity"])
    before = journal.monthly_budget_status()["reserved_microbrl"]
    journal.close()
    app.state.lease.close()
    restarted = create_ycloud_app(
        settings, witness=witness, api=api, budget_clock=lambda: clock["at"]
    )
    try:
        recovered = restarted.state.journal
        assert recovered.paused and not recovered.unresolved
        assert recovered.calls == 1 and item["identity"] in recovered.retired_unknown_models
        assert recovered.monthly_budget_status()["reserved_microbrl"] == before
        assert not restarted.state.store.active()
    finally:
        restarted.state.journal.close()
        restarted.state.lease.close()


def test_usage_credit_occurs_only_after_durable_reply(continuous):
    _, app, _, model, witness, _ = continuous
    assert configure(app).status_code == 200
    generate = model.generate
    model.generate = lambda *args, **kwargs: replace(generate(*args, **kwargs), metric=metric())
    original = witness.command
    observed = []

    def command(action, **kwargs):
        if action == "settle_model":
            state = app.state.store.get_generation(
                provider="ycloud", provider_message_id="wamid.one"
            )
            assert state.state.value == "completed"
            observed.append(action)
            raise TimeoutError("synthetic lost financial receipt")
        return original(action, **kwargs)

    witness.command = command
    client = TestClient(app)
    client.post("/ops/activate", headers=AUTH)
    post(client, event())
    assert process_ready(app).state.value == "completed"
    assert observed == ["settle_model"]
    assert app.state.journal.monthly_budget_status()["pending_usage_settlements"] == 1
    assert app.state.store.active() and not app.state.journal.unresolved


def test_timeout_does_not_override_explicit_human_request(continuous):
    _, app, _, model, _, _ = continuous
    assert configure(app).status_code == 200
    client = TestClient(app)
    client.post("/ops/activate", headers=AUTH)

    def timeout(*args, **kwargs):
        raise GenerationTimeout("provider_timeout", timeout_metric())

    model.generate = timeout
    post(client, event(identity="human", text={"body": "Quero falar com uma pessoa da equipe"}))
    process_ready(app)
    handoffs = app.state.store.list_active_handoffs()
    assert len(handoffs) == 1 and handoffs[0].reason_code == "explicit_human_request"
    assert app.state.store.active() and not app.state.journal.unresolved


def test_new_processing_budget_is_below_lease_and_preserves_default(continuous):
    from rj_studio_ai.application import MessageResponder
    from rj_studio_ai.deadline import ExecutionDeadline

    _, app, _, _, _, _ = continuous
    responder = app.state.processing.runner.responder
    assert responder._processing_total_seconds == 25
    assert ExecutionDeadline.DEFAULT_TOTAL_SECONDS == 10
    with pytest.raises(ValueError):
        MessageResponder(
            store=app.state.store,
            generator=None,
            safe_failure_reply="Falha",
            processing_total_seconds=0,
        )


def test_pause_and_budget_gates_remain_after_retiring_uncertain_attempt(continuous):
    _, app, _, model, _, clock = continuous
    configure(app)
    journal = app.state.journal
    journal.change("resume")
    item = reservation_details(
        logical_identity("ended-pause"), journal.persistent_policy["id"], 50, 20
    )
    journal.reserve(model=MODEL, input_tokens=50, output_tokens=20, model_reservation=item)
    journal.settle(known=False)
    journal.change("pause")
    journal.retire_finished_unknown_model(item["identity"])
    assert journal.paused and not journal.permits_generation(CUSTOMER)
    journal.change("resume")
    clock["at"] = journal.monthly_budget["valid_until"]
    assert not journal.permits_generation(CUSTOMER) and not model.calls


def test_automatic_recovery_requires_explicit_opt_in_and_manual_pause_wins(continuous):
    _, app, _, _, _, _ = continuous
    client = TestClient(app)
    assert configure(app).status_code == 200
    ready = client.get("/ready", headers=AUTH).json()
    payload = {
        "confirmed_scope": ready["scope"],
        "control_revision": ready["control_revision"],
        "enabled": True,
        "automatic_recovery_authorized": True,
    }
    assert client.post("/ops/continuity", json=payload).status_code == 401
    assert client.post("/ops/continuity", headers=AUTH, json=payload).status_code == 409
    ready = client.post("/ops/activate", headers=AUTH).json()
    payload["control_revision"] = ready["control_revision"]
    enabled = client.post("/ops/continuity", headers=AUTH, json=payload)
    assert enabled.status_code == 200
    assert enabled.json()["continuity"]["attendance_requested"]
    assert client.post("/ops/continuity", headers=AUTH, json=payload).status_code == 409
    journal = app.state.journal
    journal.change("boot")
    app.state.continuity.tick()
    assert not journal.paused  # Same external authority, no new external activation.
    paused = client.post("/ops/pause", headers=AUTH)
    assert not paused.json()["continuity"]["attendance_requested"]
    journal.change("boot")
    app.state.continuity.tick()
    assert journal.paused
    client.post("/ops/resume", headers=AUTH)
    assert journal.continuity_desired


def test_old_terminal_timeout_is_recovered_on_boot_without_budget_credit(continuous, monkeypatch):
    settings, app, api, model, witness, clock = continuous
    client = TestClient(app)
    configure(app)
    client.post("/ops/activate", headers=AUTH)
    accounting = app.state.processing.runner.responder._generator.generator.reserve_external
    monkeypatch.setattr(accounting, "finish_unknown", lambda *args: None)

    def timeout(*args, **kwargs):
        raise GenerationTimeout("provider_timeout", timeout_metric())

    model.generate = timeout
    post(client, event(identity="legacy-timeout"))
    process_ready(app)
    journal = app.state.journal
    assert journal.unresolved
    # Preserve the terminal processing state, as in the real legacy runtime.
    lifecycle = app.state.store.get_generation(
        provider="ycloud", provider_message_id="wamid.legacy-timeout"
    )
    assert lifecycle.state.value in {"completed", "suppressed"}
    reserved = journal.monthly_budget_status()["reserved_microbrl"]
    journal.close()
    app.state.lease.close()
    restarted = create_ycloud_app(
        settings, witness=witness, api=api, budget_clock=lambda: clock["at"]
    )
    try:
        recovered = restarted.state.journal
        assert recovered.paused and not recovered.unresolved
        assert recovered.monthly_budget_status()["reserved_microbrl"] == reserved
        assert logical_identity("wamid.legacy-timeout") in recovered.retired_unknown_models
        assert not restarted.state.store.active()
    finally:
        restarted.state.journal.close()
        restarted.state.lease.close()


def test_external_reservation_time_is_deducted_before_paid_model(continuous, monkeypatch):
    _, app, _, model, witness, _ = continuous
    configure(app)
    client = TestClient(app)
    client.post("/ops/activate", headers=AUTH)
    clock = {"now": 0.0}
    monkeypatch.setattr("rj_studio_ai.waha_live.monotonic", lambda: clock["now"])
    original_command = witness.command

    def command(action, **kwargs):
        if action == "model":
            clock["now"] += 2
        return original_command(action, **kwargs)

    witness.command = command
    generate = model.generate
    budgets = []

    def measured(*args, **kwargs):
        budgets.append(kwargs["remaining_budget"])
        return generate(*args, **kwargs)

    model.generate = measured
    post(client, event())
    process_ready(app)
    assert len(budgets) == 1 and 0 < budgets[0] < 22.1
