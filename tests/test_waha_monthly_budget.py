from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pytest
import test_waha_private_test as private_fixtures
import test_waha_supervised as supervised_fixtures
from fastapi.testclient import TestClient
from test_waha_persistent_policy import authorize_fixture_policy, request_policy

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.waha_monthly_budget import (
    MODEL,
    MonthlyBudgetError,
    VerifiedBudgetClock,
    microbrl,
    period,
)

live = private_fixtures.live
supervised = supervised_fixtures.supervised


def ms(text):
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp() * 1000)


def configure(safety, authority, at="2026-12-02T12:00:00"):
    authorize_fixture_policy(safety, authority)
    clock = {"at": ms(at)}
    safety.budget_clock = lambda: clock["at"]
    state = authority.current()
    result = safety.configure_monthly_budget(
        control_revision=safety.control_revision, authority_revision=state["revision"]
    )
    safety.change("resume")
    authority.activate()
    return clock, result


def test_carry_preserves_prior_usage_and_every_root(live):
    _, safety, _, authority, *_ = live
    safety.reserve(input_tokens=10, output_tokens=10)
    safety.settle(known=True)
    before = safety.calls, safety.reserved_tokens, safety.reserved_microusd
    _, result = configure(safety, authority)
    assert (safety.calls, safety.reserved_tokens, safety.reserved_microusd) == before
    assert result["reserved_microbrl"] == microbrl(before[2])
    assert result["limit_microbrl"] == 50_000_000
    assert result["billing_actual_microbrl"] is None
    assert authority.current()["budget_months"] == safety.budget_months
    assert safety.persistent_policy["caps"]["calls"] == 100


def test_preflight_reservation_prevents_crossing_company_cap(live):
    _, safety, _, authority, *_ = live
    configure(safety, authority)
    safety.company_limit = 5_000_004
    safety.reserve(input_tokens=0, output_tokens=833_333, model=MODEL)
    safety.settle(known=True)
    before = safety.path.read_bytes(), authority.path.read_bytes()
    with pytest.raises(GenerationFailure, match="monthly_budget_exhausted"):
        safety.reserve(input_tokens=0, output_tokens=1, model=MODEL)
    assert (safety.path.read_bytes(), authority.path.read_bytes()) == before
    assert safety.monthly_budget_status()["reserved_microbrl"] == 5_000_004


def test_month_boundary_uses_sao_paulo_and_keeps_lifetime_usage(live):
    _, safety, _, authority, *_ = live
    clock, _ = configure(safety, authority)
    clock["at"] = ms("2027-01-01T02:59:59")
    safety.reserve(input_tokens=10, output_tokens=10, model=MODEL)
    safety.settle(known=True)
    clock["at"] = ms("2027-01-01T03:00:00")
    assert period(clock["at"] - 1) == "2026-12"
    assert safety.monthly_budget_status()["reserved_microbrl"] == 0
    safety.reserve(input_tokens=10, output_tokens=10, model=MODEL)
    safety.settle(known=True)
    assert set(safety.budget_months) == {"2026-12", "2027-01"}
    assert safety.calls == 2 and safety.reserved_tokens == 40
    assert authority.current()["budget_months"] == safety.budget_months


@pytest.mark.parametrize("failure", ["rollback", "expired", "model", "unknown", "pause"])
def test_no_clock_model_or_month_rollover_bypasses_fences(live, failure):
    _, safety, _, authority, *_ = live
    clock, _ = configure(safety, authority)
    kwargs = {"input_tokens": 10, "output_tokens": 10, "model": MODEL}
    if failure == "rollback":
        clock["at"] -= 1
    elif failure == "expired":
        clock["at"] = safety.monthly_budget["valid_until"]
    elif failure == "model":
        kwargs["model"] = "unpriced-model"
    elif failure == "pause":
        safety.change("pause")
    else:
        safety.reserve(**kwargs)
        safety.settle(known=False)
        clock["at"] = ms("2027-01-01T03:00:00")
    before = safety.path.read_bytes(), authority.path.read_bytes()
    with pytest.raises(GenerationFailure):
        safety.reserve(**kwargs)
    assert (safety.path.read_bytes(), authority.path.read_bytes()) == before


def test_reconfigure_and_replay_do_not_reset_month_or_lifetime(live):
    _, safety, _, authority, *_ = live
    configure(safety, authority)
    safety.reserve(input_tokens=100, output_tokens=10, model=MODEL)
    safety.settle(known=True)
    safety.change("pause")
    months = dict(safety.budget_months)
    safety.configure_monthly_budget(
        control_revision=safety.control_revision,
        authority_revision=authority.current()["revision"],
    )
    safety.refresh()
    assert safety.calls == 1 and safety.budget_months == months
    assert authority.current()["budget_months"] == months
    assert safety.paused and not authority.current()["enabled"]


def test_concurrent_calls_cannot_spend_one_reservation_twice(live):
    _, safety, _, authority, *_ = live
    configure(safety, authority)

    safety.company_limit = 5_000_004

    def attempt(_):
        try:
            safety.reserve(input_tokens=0, output_tokens=833_333, model=MODEL)
            safety.settle(known=True)
            return True
        except GenerationFailure:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(attempt, range(8))) == 1
    assert safety.calls == 1
    assert authority.current()["usage"]["calls"] == 1


def test_missing_authenticated_time_is_a_denial(monkeypatch):
    import httpx

    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("synthetic outage")

    monkeypatch.setattr(httpx.Client, "head", unavailable)
    with pytest.raises(MonthlyBudgetError, match="clock_unverified"):
        VerifiedBudgetClock()()


def test_monthly_route_auth_scope_cas_and_restart_preservation(supervised):
    from rj_studio_ai.waha_private_test import create_waha_private_test_app

    cfg, path, _ = supervised
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        headers, policy = request_policy(client, cfg, path)
        assert (
            client.post("/ops/waha/persistent-policy", json=policy, headers=headers).status_code
            == 200
        )
        journal = client.app.state.journal
        journal.budget_clock = lambda: ms("2026-12-05T12:00:00")
        ready = client.get("/ready", headers=headers).json()
        data = {
            "confirmed_scope": journal.scope,
            "monthly_limit_brl": 50,
            "control_revision": ready["control_revision"],
            "authority_revision": ready["authority_revision"],
        }
        route = "/ops/waha/monthly-budget"
        assert client.post(route, json=data).status_code == 403
        for key, bad in (
            ("confirmed_scope", "wrong"),
            ("monthly_limit_brl", 51),
            ("monthly_limit_brl", True),
            ("control_revision", True),
            ("authority_revision", -1),
        ):
            before = journal.path.read_bytes(), (path.parent / "ledger.jsonl").read_bytes()
            assert client.post(route, json={**data, key: bad}, headers=headers).status_code == 409
            assert (
                journal.path.read_bytes(),
                (path.parent / "ledger.jsonl").read_bytes(),
            ) == before
        response = client.post(route, json=data, headers=headers)
        assert response.status_code == 200 and response.json()["active"] is False
        expiry = response.json()["monthly_ai_budget"]["valid_until"]
        assert journal.paused
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        client.app.state.journal.budget_clock = lambda: ms("2026-12-05T12:01:00")
        ready = client.get("/ready", headers=headers).json()
        assert ready["paused"] and not ready["egress"]
        assert ready["monthly_ai_budget"]["valid_until"] == expiry
        assert ready["monthly_ai_budget"]["reserved_microbrl"] == 0


def test_old_price_profile_cannot_be_renewed_indefinitely(live):
    _, safety, _, authority, *_ = live
    clock, _ = configure(safety, authority)
    safety.change("pause")
    clock["at"] = ms("2027-02-01T12:00:00")
    before = safety.path.read_bytes(), authority.path.read_bytes()
    with pytest.raises(MonthlyBudgetError, match="prices_require_review"):
        safety.configure_monthly_budget(
            control_revision=safety.control_revision,
            authority_revision=authority.current()["revision"],
        )
    assert (safety.path.read_bytes(), authority.path.read_bytes()) == before
