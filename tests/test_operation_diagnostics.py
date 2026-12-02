import sqlite3
from types import SimpleNamespace

import pytest

from rj_studio_ai.console_runtime import ConsoleOperationError, ConsoleRuntime


@pytest.fixture
def diagnostic_runtime(tmp_path, monkeypatch):
    bridge = ConsoleRuntime.__new__(ConsoleRuntime)
    bridge.operation_revision = 0
    bridge.config = {"mode": "supervised", "participant": "fixture-participant"}
    bridge.versions = SimpleNamespace(
        get=lambda: {"id": 4}, setting=lambda name, default=None: default
    )
    monkeypatch.setattr(
        bridge,
        "session",
        lambda: {"status": "WORKING", "identity_verified": True},
    )
    ready = {
        "ingress": True,
        "paused": False,
        "egress": False,
        "calls_reserved": 9,
        "token_reservation": 100_000,
        "cost_reservation_microusd": 508_219,
        "test_expires_at": 1,
        "test_intents": 7,
        "unresolved_model_call": False,
        "openai_configured": True,
    }
    monkeypatch.setattr(bridge, "backend", lambda *args, **kwargs: ready)
    path = tmp_path / "diagnostics.db"
    with sqlite3.connect(path) as c:
        c.executescript(
            "CREATE TABLE messages(id,body,created_at,provider,direction);"
            "CREATE TABLE outbound_deliveries(outbound_message_id,state);"
            "CREATE TABLE generation_metrics(provider,input_tokens,output_tokens);"
            "INSERT INTO generation_metrics VALUES('openai',123,45);"
        )
    monkeypatch.setattr(bridge, "database", lambda: sqlite3.connect(path))

    def no_snapshot(**kwargs):
        raise ConsoleOperationError("source_authority_anchor_mismatch")

    monkeypatch.setattr(bridge, "safety_snapshot", no_snapshot)
    return bridge, ready, path


def test_database_failure_is_unknown_usage_not_zero(diagnostic_runtime):
    bridge, _, path = diagnostic_runtime
    with sqlite3.connect(path) as c:
        c.execute("DROP TABLE generation_metrics")
    result = bridge.summary()
    assert result["usage"]["attempts"] is None
    assert result["usage"]["input_tokens"] is None
    assert result["usage"]["output_tokens"] is None
    assert result["usage"]["unavailable_reason"] == "conversation_metrics_unavailable"
    assert "conversation_metrics_unavailable" in result["errors"]


def test_expired_authorization_reports_actual_remaining_budgets(diagnostic_runtime):
    bridge, _, _ = diagnostic_runtime
    result = bridge.summary()
    assert result["backend_available"] is True
    assert result["backend"] is True and result["active"] is False
    diagnostics = result["operation_diagnostics"]
    assert diagnostics["authorization_expired"] is True
    assert diagnostics["limits"]["calls"] == {"maximum": 20, "used": 9, "remaining": 11}
    assert diagnostics["limits"]["intents"]["remaining"] == 13
    assert diagnostics["limits"]["tokens"]["remaining"] == 400_000
    assert diagnostics["limits"]["reserved_microusd"]["remaining"] == 491_781
    assert "authorization_expired" in {b["code"] for b in diagnostics["blockers"]}
    assert result["usage"]["input_tokens"] == 123


def test_unhealthy_backend_response_is_available_but_not_ready(diagnostic_runtime):
    bridge, ready, _ = diagnostic_runtime
    ready.clear()
    ready.update(egress=False, error="safety_integrity_failed")
    result = bridge.summary()
    assert result["backend_available"] is True and result["backend"] is False
    assert result["calls_reserved"] is None and result["test_intents"] is None
    assert result["operation_diagnostics"]["limits"]["calls"]["remaining"] is None
    assert "local_usage_unverified" in result["errors"]


def test_backend_outage_uses_authenticated_cumulative_records(diagnostic_runtime, monkeypatch):
    bridge, _, _ = diagnostic_runtime

    def offline(*args, **kwargs):
        raise ConsoleOperationError("backend_unavailable")

    monkeypatch.setattr(bridge, "backend", offline)
    monkeypatch.setattr(
        bridge,
        "safety_snapshot",
        lambda: (
            [
                {"kind": "reserve", "tokens": 100, "microusd": 1000},
                {"kind": "settle", "known": False},
            ],
            {"deadline": 1, "intents": {"fixture": {"outcome": "unknown"}}},
        ),
    )
    result = bridge.summary()
    assert result["backend_available"] is False and result["active"] is False
    assert result["calls_reserved"] == 1
    assert result["operation_diagnostics"]["unresolved_model_call"] is True
    assert result["operation_diagnostics"]["unresolved_submissions"] == 1
    assert result["usage_source"] == "authenticated_local_records_backend_stopped"


def test_blockers_cover_controls_and_limits_without_granting_operation(
    diagnostic_runtime, monkeypatch
):
    bridge, ready, path = diagnostic_runtime
    ready.update(
        paused=True,
        calls_reserved=20,
        token_reservation=500_000,
        cost_reservation_microusd=1_000_000,
        test_intents=20,
        unresolved_model_call=True,
    )
    monkeypatch.setattr(
        bridge, "session", lambda: {"status": "WORKING", "identity_verified": False}
    )
    bridge.versions.setting = lambda name, default=None: name == "emergency_latched"
    with sqlite3.connect(path) as c:
        c.execute("INSERT INTO outbound_deliveries VALUES(1,'unknown')")
    result = bridge.summary()
    codes = {b["code"] for b in result["operation_diagnostics"]["blockers"]}
    assert {
        "emergency_latched",
        "identity_unverified",
        "automation_paused",
        "authorization_expired",
        "unresolved_model_call",
        "unknown_delivery_requires_reconciliation",
        "calls_limit_reached",
        "intents_limit_reached",
        "tokens_limit_reached",
        "cost_limit_reached",
    } <= codes
    continuous = result["continuous_operation"]
    assert continuous["enabled"] is False
    assert {r["code"] for r in continuous["requirements"]} == {
        "AUD-01",
        "AR-02",
        "independent_custody",
        "persistent_authority_policy",
        "scalable_inventory",
    }
    assert all(r["validated"] is False for r in continuous["requirements"])


def test_real_persistent_policy_reports_caps_without_hourly_expiry(diagnostic_runtime):
    bridge, ready, _ = diagnostic_runtime
    ready.update(
        persistent_policy={"id": "synthetic", "caps": {"calls": 100}, "revoked": False},
        operation_limits={"calls": 100, "tokens": 1_000_000, "microusd": 5_000_000, "intents": 100},
        test_expires_at=None,
    )
    result = bridge.summary()
    diagnostics = result["operation_diagnostics"]
    assert diagnostics["authorization_expired"] is False
    assert diagnostics["maximum_window_minutes"] is None
    assert diagnostics["limits"]["calls"]["remaining"] == 91
    assert result["continuous_operation"]["authorized"] is True
    assert result["continuous_operation"]["enabled"] is False
    assert result["continuous_operation"]["independently_witnessed"] is False


def test_authorized_persistent_policy_has_no_false_deadline_block(diagnostic_runtime):
    bridge, ready, _ = diagnostic_runtime
    ready.update(
        paused=False,
        egress=True,
        test_expires_at=None,
        persistent_policy={
            "id": "a" * 32,
            "scope": "fixture",
            "revoked": False,
            "caps": {"calls": 100, "tokens": 1_000_000, "microusd": 5_000_000, "intents": 100},
        },
    )
    result = bridge.summary()
    assert result["continuous_operation"]["enabled"] is True
    assert "authorization_unverified" not in {
        b["code"] for b in result["operation_diagnostics"]["blockers"]
    }
