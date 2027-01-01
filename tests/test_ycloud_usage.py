"""Synthetic accounting regressions; no provider requests or customer data."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from test_ycloud_continuous import AUTH, configure, december
from test_ycloud_continuous import continuous as continuous_fixture
from test_ycloud_live import event, post, process_ready

from rj_studio_ai.generation import GenerationMetric
from rj_studio_ai.waha_monthly_budget import MODEL
from rj_studio_ai.waha_safety import WahaSafetyError
from rj_studio_ai.ycloud_policy import (
    YCloudModelReservation,
    logical_identity,
    reservation_details,
    settlement_receipt,
)
from rj_studio_ai.ycloud_usage import confirmed_usage, usage_cost

continuous = continuous_fixture


def metric(**changes):
    return replace(
        GenerationMetric(
            "openai",
            MODEL,
            "effort=low;tier=default;max_output_tokens=1024",
            1,
            100,
            20,
            120,
            None,
            "success",
            None,
            30,
            10,
            5,
            "completed",
            None,
        ),
        **changes,
    )


def test_confirmed_cost_includes_cache_and_rounds_up():
    assert usage_cost(confirmed_usage(metric())) == 216
    assert (
        usage_cost(
            confirmed_usage(
                metric(
                    input_tokens=1,
                    output_tokens=0,
                    total_tokens=1,
                    cached_input_tokens=1,
                    cache_write_tokens=0,
                    reasoning_tokens=0,
                )
            )
        )
        == 12
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"input_tokens": True},
        {"output_tokens": -1},
        {"total_tokens": 119},
        {"cached_input_tokens": 101},
        {"cache_write_tokens": None},
        {"reasoning_tokens": 21},
        {"model": "other"},
        {"configuration": "unknown"},
        {"response_status": "failed"},
        {"error_code": "invalid_provider_response"},
        {"error_code": "provider_timeout"},
    ],
)
def test_uncertain_usage_cannot_release_money(changes):
    with pytest.raises(ValueError):
        confirmed_usage(metric(**changes))


def prepared(continuous):
    _, app, _, _, witness, clock = continuous
    assert configure(app).status_code == 200
    journal = app.state.journal
    journal.change("resume")
    item = reservation_details(
        logical_identity("synthetic"), journal.persistent_policy["id"], 1000, 1024
    )
    journal.reserve(model=MODEL, input_tokens=1000, output_tokens=1024, model_reservation=item)
    journal.settle(known=True)
    return app, journal, witness, clock, item


def test_journal_credit_survives_refresh_preserves_gross_and_rejects_conflicts(continuous):
    _, journal, _, _, item = prepared(continuous)
    identity = item["identity"]
    gross = journal.monthly_budget_status()["reserved_microbrl"]
    usage = confirmed_usage(metric())
    journal.confirm_usage(identity, usage)
    assert journal.monthly_budget_status()["reserved_microbrl"] == gross
    receipt = settlement_receipt(identity, journal.model_reservations[identity], usage_cost(usage))
    journal.change("emergency")
    journal.credit_usage(identity, receipt)
    journal.credit_usage(identity, receipt)
    journal.refresh()
    status = journal.monthly_budget_status()
    assert status["reserved_microbrl"] == 216
    assert status["gross_reserved_microbrl"] == gross
    assert journal.calls == 1 and journal.policy_revoked and journal.paused
    with pytest.raises(WahaSafetyError):
        journal.confirm_usage(identity, {**usage, "cached_input_tokens": 20})
    with pytest.raises(WahaSafetyError):
        journal.credit_usage(identity, {**receipt, "released_microbrl": gross})


@december
def test_lost_remote_reply_stays_reserved_then_retry_only_settles_original_month(continuous):
    _, journal, witness, clock, item = prepared(continuous)
    identity = item["identity"]
    usage = confirmed_usage(metric())
    journal.confirm_usage(identity, usage)
    gross = journal.monthly_budget_status()["reserved_microbrl"]
    original = journal.model_reservations[identity]["period"]
    calls = []

    def command(action, **kwargs):
        calls.append(action)
        if len(calls) == 1:
            raise TimeoutError()
        return {
            "usage_settlement": settlement_receipt(
                identity, journal.model_reservations[identity], usage_cost(usage)
            )
        }

    witness.command = command
    accounting = YCloudModelReservation(witness)
    accounting.reconcile(journal)
    assert journal.monthly_budget_status()["reserved_microbrl"] == gross
    clock["at"] = 1798794000000  # January 1, São Paulo; original month is December.
    accounting.reconcile(journal)
    accounting.reconcile(journal)
    assert calls == ["settle_model", "settle_model"] and journal.calls == 1
    assert journal.budget_months[original] == 216
    assert journal.monthly_budget_status()["reserved_microbrl"] == 0


def test_replay_checks_net_budget_in_order_not_lifetime_gross(continuous):
    _, journal, _, _, item = prepared(continuous)
    usage = confirmed_usage(metric())
    journal.confirm_usage(item["identity"], usage)
    journal.credit_usage(
        item["identity"],
        settlement_receipt(
            item["identity"], journal.model_reservations[item["identity"]], usage_cost(usage)
        ),
    )
    journal.company_limit = 1_000_000
    for number in range(10):
        entry = reservation_details(
            logical_identity(str(number)), journal.persistent_policy["id"], 128000, 8192
        )
        journal.reserve(
            model=MODEL, input_tokens=128000, output_tokens=8192, model_reservation=entry
        )
        journal.settle(known=True)
        journal.confirm_usage(entry["identity"], usage)
        journal.credit_usage(
            entry["identity"],
            settlement_receipt(
                entry["identity"], journal.model_reservations[entry["identity"]], usage_cost(usage)
            ),
        )
    journal.refresh()
    assert journal.monthly_budget_status()["gross_reserved_microbrl"] > journal.company_limit
    assert journal.monthly_budget_status()["reserved_microbrl"] == 11 * 216
    assert journal.calls == 11


def test_unresolved_call_cannot_credit_and_invalid_receipt_retains_full_reserve(continuous):
    _, journal, witness, _, item = prepared(continuous)
    journal.confirm_usage(item["identity"], confirmed_usage(metric()))
    before = journal.monthly_budget_status()["reserved_microbrl"]
    witness.command = lambda *args, **kwargs: {"usage_settlement": {"released_microbrl": before}}
    YCloudModelReservation(witness).reconcile(journal)
    assert journal.monthly_budget_status()["reserved_microbrl"] == before
    unresolved = reservation_details(
        logical_identity("uncertain"), journal.persistent_policy["id"], 1000, 1024
    )
    journal.reserve(
        model=MODEL, input_tokens=1000, output_tokens=1024, model_reservation=unresolved
    )
    journal.settle(known=False)
    with pytest.raises(WahaSafetyError, match="usage_unresolved"):
        journal.confirm_usage(unresolved["identity"], confirmed_usage(metric()))
    assert journal.unresolved


def test_real_pipeline_confirms_before_remote_credit_without_second_generation(continuous):
    _, app, _, model, witness, _ = continuous
    original_generate = model.generate
    model.generate = lambda *args, **kwargs: replace(
        original_generate(*args, **kwargs), metric=metric()
    )
    original_command = witness.command

    def command(action, **kwargs):
        if action != "settle_model":
            return original_command(action, **kwargs)
        identity = kwargs["identity"]
        assert identity in app.state.journal.confirmations
        return {
            "usage_settlement": settlement_receipt(
                identity,
                app.state.journal.model_reservations[identity],
                usage_cost(kwargs["usage"]),
            )
        }

    witness.command = command
    assert configure(app).status_code == 200
    client = TestClient(app)
    assert client.post("/ops/activate", headers=AUTH).status_code == 200
    post(client, event())
    process_ready(app)
    process_ready(app)
    assert model.calls == ["wamid.one"]
    assert app.state.journal.monthly_budget_status()["reserved_microbrl"] == 216


def test_luna_does_not_reprice_or_consume_legacy_grants(continuous):
    from rj_studio_ai.generation import GenerationFailure
    from rj_studio_ai.waha_monthly_budget import LEGACY_PROFILE, reservation_cost
    from rj_studio_ai.ycloud_policy import propose_policy, validate_policy
    from rj_studio_ai.ycloud_usage import LEGACY_USAGE

    assert usage_cost(confirmed_usage(metric()), profile=LEGACY_USAGE) == 4476
    assert reservation_cost(100, 20, profile=LEGACY_PROFILE) == 700
    assert reservation_cost(100, 20) == 35
    _, app, *_ = continuous
    journal = app.state.journal
    legacy = propose_policy(journal.scope, journal.budget_clock())
    legacy["monthly_budget"]["profile"] = LEGACY_PROFILE
    assert validate_policy(legacy, journal.scope) == legacy
    journal.refresh = lambda: None
    journal.persistent_policy = legacy
    journal.monthly_budget = legacy["monthly_budget"]
    with pytest.raises(GenerationFailure, match="migration_required"):
        journal.reserve(input_tokens=100, output_tokens=20, model=MODEL)
    assert journal.calls == 0
