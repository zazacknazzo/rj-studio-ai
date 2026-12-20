"""Offline integration of the Acer commercial controls and confirmed accounting."""

from fastapi.testclient import TestClient
from test_ycloud_commercial import authorize, proposal
from test_ycloud_commercial import commercial as commercial_fixture
from test_ycloud_continuous import AUTH
from test_ycloud_continuous import continuous as continuous_fixture
from test_ycloud_live import CUSTOMER
from test_ycloud_usage import metric

from rj_studio_ai.waha_monthly_budget import MODEL, microbrl
from rj_studio_ai.ycloud_live import create_ycloud_app
from rj_studio_ai.ycloud_policy import logical_identity, reservation_details, settlement_receipt
from rj_studio_ai.ycloud_usage import confirmed_usage, usage_cost

continuous = continuous_fixture
commercial = commercial_fixture


def test_boot_settles_only_finances_preserving_audience_cutoff_opt_out_and_prior_carry(commercial):
    settings, app, api, model, witness, clock = commercial
    grant = proposal(app, clock)
    assert authorize(app, grant).status_code == 200
    journal = app.state.journal
    journal.change("revoke", participant=CUSTOMER)
    journal.change("resume")
    cutoff = journal.admission_after
    item = reservation_details(
        logical_identity("synthetic-confirmed"), journal.persistent_policy["id"], 1000, 1024
    )
    journal.reserve(model=MODEL, input_tokens=1000, output_tokens=1024, model_reservation=item)
    journal.settle(known=True)
    journal.confirm_usage(item["identity"], confirmed_usage(metric()))
    journal.change("pause")
    policy = journal.persistent_policy.copy()
    commands = []
    expected_receipt = settlement_receipt(
        item["identity"],
        journal.model_reservations[item["identity"]],
        usage_cost(confirmed_usage(metric())),
    )

    def command(action, **kwargs):
        commands.append(action)
        assert action == "settle_model"
        assert witness.audience_authorization_id == grant["authorization"]["id"]
        assert kwargs["identity"] == item["identity"]
        return {"usage_settlement": expected_receipt}

    witness.command = command
    journal.close()
    app.state.lease.close()
    reopened = create_ycloud_app(
        settings, witness=witness, generator=model, api=api, budget_clock=lambda: clock["at"]
    )
    try:
        ready = TestClient(reopened).get("/ready", headers=AUTH).json()
        restored = reopened.state.journal
        assert ready["manual_paused"] and not ready["egress"]
        assert restored.persistent_policy == policy
        assert restored.audience_authorization == grant["authorization"]
        assert restored.admission_after == cutoff
        assert not restored.permits_generation(CUSTOMER)
        status = ready["monthly_ai_budget"]
        prior = microbrl(policy["prior_reservations"]["microusd"])
        assert status["reserved_microbrl"] == prior + expected_receipt["actual_microbrl"]
        assert status["gross_reserved_microbrl"] == prior + item["amount_microbrl"]
        assert status["released_microbrl"] == expected_receipt["released_microbrl"]
        assert status["previous_operations_microbrl"] == prior
        assert status["pending_usage_settlements"] == 0
        assert commands == ["settle_model"]
        assert restored.calls == 1 and not model.calls and not api.sent
    finally:
        reopened.state.journal.close()
        reopened.state.lease.close()
