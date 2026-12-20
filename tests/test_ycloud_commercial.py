import copy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_ycloud_continuous import AUTH, configure
from test_ycloud_continuous import continuous as continuous
from test_ycloud_live import CUSTOMER, event, post, process_ready

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.ycloud_live import create_ycloud_app

NEW_CUSTOMER = "+15550003333"


@pytest.fixture
def commercial(continuous):
    settings, app, api, model, witness, clock = continuous
    witness.audience_authorization = None
    witness.lose_response = False
    original = witness.command

    def command(action, **kwargs):
        if action == "authorize_audience":
            assert kwargs["operator"] and not witness.active
            assert kwargs["expected_revision"] == witness.revision
            witness.audience_authorization = copy.deepcopy(kwargs["authorization"])
            witness.revision += 1
            witness.commands.append((action, kwargs))
            if witness.lose_response:
                witness.lose_response = False
                raise OutboundOutcomeUnknown("synthetic_response_loss")
        result = original("status" if action == "authorize_audience" else action, **kwargs)
        result["audience_authorization"] = copy.deepcopy(witness.audience_authorization)
        return result

    witness.command = command
    assert (
        configure(
            app,
            prior_reservations={
                "calls": 2,
                "tokens": 20,
                "microusd": 100,
                "source_sha256": "d" * 64,
            },
        ).status_code
        == 200
    )
    return continuous


def proposal(app, clock):
    ready = TestClient(app).get("/ready", headers=AUTH).json()
    return {
        "confirmed_scope": ready["scope"],
        "control_revision": ready["control_revision"],
        "customer_initiated_commercial_authorized": True,
        "authorization": {
            "version": 1,
            "id": uuid4().hex,
            "policy_id": ready["persistent_policy"]["id"],
            "scope": ready["scope"],
            "audience": "customer_initiated",
            "approved_at": clock["at"],
            "approval_sha256": "c" * 64,
        },
    }


def authorize(app, data):
    return TestClient(app).post("/ops/commercial-audience", headers=AUTH, json=data)


def test_commercial_new_customer_requires_grant_and_preserves_financial_policy(commercial):
    settings, app, api, _, witness, clock = commercial
    client = TestClient(app)
    post(client, event(identity="before-approval", **{"from": NEW_CUSTOMER}))
    with app.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone()[0] == 0
    before = client.get("/ready", headers=AUTH).json()
    app.state.journal.change("revoke", participant=CUSTOMER)
    payload = proposal(app, clock)
    granted = authorize(app, payload)
    assert granted.status_code == 200, granted.text
    after = granted.json()
    assert after["commercial_ready"] and after["paused"] and not after["egress"]
    assert after["audience"] == "customer_initiated"
    assert after["persistent_policy"] == before["persistent_policy"]
    assert after["monthly_ai_budget"] == before["monthly_ai_budget"]
    assert after["calls_reserved"] == before["calls_reserved"]
    assert witness.audience_authorization_id == payload["authorization"]["id"]
    client.post("/ops/activate", headers=AUTH).raise_for_status()
    assert not app.state.store.eligible(
        OutboundMessage(settings.ycloud_phone, NEW_CUSTOMER, "synthetic")
    )
    assert not app.state.journal.permits_generation(CUSTOMER)
    post(client, event(identity="new-client", **{"from": NEW_CUSTOMER}))
    assert process_ready(app) is not None
    assert (
        OutboundDeliveryRunner(app.state.store, app.state.sender, 1, provider="ycloud")
        .run_once()
        .state.value
        == "accepted"
    )
    assert len(api.sent) == 1 and api.sent[0]["to"] == NEW_CUSTOMER
    post(
        client,
        event(identity="new-client-opt-out", **{"from": NEW_CUSTOMER}, text={"body": "parar"}),
    )
    assert not app.state.journal.permits_generation(NEW_CUSTOMER)
    assert process_ready(app) is None


@pytest.mark.parametrize("change", ["revision", "approval", "policy", "scope", "extra", "active"])
def test_audience_rejects_stale_unapproved_or_unbound_change(commercial, change):
    _, app, _, _, witness, clock = commercial
    data = proposal(app, clock)
    if change == "revision":
        data["control_revision"] -= 1
    elif change == "approval":
        data["customer_initiated_commercial_authorized"] = False
    elif change in {"scope", "policy"}:
        data["authorization"]["scope" if change == "scope" else "policy_id"] = "b" * 64
    elif change == "extra":
        data["authorization"]["reset_usage"] = True
    else:
        TestClient(app).post("/ops/activate", headers=AUTH).raise_for_status()
    assert authorize(app, data).status_code == 409
    assert witness.audience_authorization is None
    assert app.state.journal.audience_authorization is None


def test_remote_response_loss_adopts_same_grant_without_second_mutation(commercial):
    _, app, _, _, witness, clock = commercial
    data = proposal(app, clock)
    witness.lose_response = True
    assert authorize(app, data).status_code == 503
    assert app.state.journal.audience_authorization is None
    assert witness.audience_authorization == data["authorization"]
    assert authorize(app, data).status_code == 200
    assert sum(a == "authorize_audience" for a, _ in witness.commands) == 1
    assert authorize(app, data).status_code == 200
    other = proposal(app, clock)
    assert authorize(app, other).status_code == 409


def test_restart_retains_audience_opt_out_and_human_pause_without_backlog(commercial):
    settings, app, api, _, witness, clock = commercial
    data = proposal(app, clock)
    assert authorize(app, data).status_code == 200
    client = TestClient(app)
    # Broad ingress during a pause is context only, not a future generation.
    post(client, event(identity="paused-new-customer", **{"from": NEW_CUSTOMER}))
    with app.state.store._connect() as db:
        inbound = db.execute("SELECT id FROM messages WHERE direction='inbound'").fetchone()[0]
    opaque = app.state.store.automation_identifier(inbound)
    state = app.state.store.get_automation_state(opaque)
    app.state.store.change_automation(
        opaque, "pause", uuid4().hex, state["revision"], "synthetic-human"
    )
    app.state.journal.change("revoke", participant=CUSTOMER)
    app.state.journal.close()
    app.state.lease.close()
    reopened = create_ycloud_app(
        settings,
        witness=witness,
        generator=app.state.processing.runner.responder._generator,
        api=api,
        budget_clock=lambda: clock["at"],
    )
    try:
        assert reopened.state.journal.audience_authorization == data["authorization"]
        assert reopened.state.store.get_automation_state(opaque)["paused"]
        assert TestClient(reopened).post("/ops/activate", headers=AUTH).status_code == 200
        assert not reopened.state.journal.permits_generation(CUSTOMER)
        assert process_ready(reopened) is None
        assert not api.sent
    finally:
        reopened.state.journal.close()
        reopened.state.lease.close()
