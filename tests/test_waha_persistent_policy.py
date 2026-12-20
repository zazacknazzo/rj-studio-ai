import hashlib
import json
from time import time
from uuid import uuid4

import pytest
import test_console_runtime as runtime_fixtures
import test_waha_console as console_fixtures
import test_waha_private_test as private_fixtures
import test_waha_supervised as supervised_fixtures
from fastapi.testclient import TestClient
from test_waha_console import sign_in

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.waha_authority import AuthorityClosed
from rj_studio_ai.waha_private_test import create_waha_private_test_app
from rj_studio_ai.waha_safety import WahaSafetyJournal

console = console_fixtures.console
live = private_fixtures.live
supervised = supervised_fixtures.supervised
runtime = runtime_fixtures.runtime

CAPS = {"calls": 100, "tokens": 1_000_000, "microusd": 5_000_000, "intents": 100}


def request_policy(client, cfg, path, **overrides):
    headers = {"Authorization": "Bearer " + cfg.waha_operator_token}
    ready = client.get("/ready", headers=headers).json()
    return headers, {
        "caps": CAPS,
        "confirmed_scope": json.loads(path.read_text())["scope"],
        "control_revision": ready["control_revision"],
        "authority_revision": ready["authority_revision"],
        "acknowledge_joint_rollback": True,
        "persistent_operation_authorized": True,
        **overrides,
    }


def authorize_fixture_policy(safety, authority, caps=None):
    safety.change("pause")
    authority._change(
        lambda s: s.update(
            operation_mode="supervised",
            audience="all_direct",
            risk_authorization={
                "commercial_supervised_authorized": True,
                "joint_rollback_accepted": True,
            },
        )
    )
    state = authority.current()
    policy = {
        "version": 1,
        "id": uuid4().hex,
        "scope": safety.scope,
        "account_hash": hashlib.sha256(b"synthetic-account").hexdigest(),
        "operation_mode": "supervised",
        "audience": "all_direct",
        "joint_rollback_accepted": True,
        "persistent_operation_authorized": True,
        "approved_at": int(time() * 1000),
        "caps": caps or CAPS,
    }
    safety.append(
        {
            "kind": "persistent_policy",
            "policy": policy,
            "usage": {
                "calls": safety.calls,
                "tokens": safety.reserved_tokens,
                "microusd": safety.reserved_microusd,
            },
            "control_revision": safety.control_revision,
            "authority_revision": state["revision"],
        }
    )
    safety._state()
    return policy


def test_policy_route_requires_auth_explicit_scope_and_leaves_paused(supervised):
    cfg, path, _ = supervised
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        headers, payload = request_policy(client, cfg, path)
        route = "/ops/waha/persistent-policy"
        assert client.post(route, json=payload).status_code == 403
        for key, value in (
            ("confirmed_scope", "wrong"),
            ("acknowledge_joint_rollback", False),
            ("persistent_operation_authorized", False),
            ("control_revision", True),
            ("authority_revision", -1),
        ):
            assert (
                client.post(route, json={**payload, key: value}, headers=headers).status_code == 409
            )
        result = client.post(route, json=payload, headers=headers)
        assert result.status_code == 200 and result.json()["active"] is False
        ready = client.get("/ready", headers=headers).json()
        assert ready["paused"] and not ready["egress"]
        assert ready["test_expires_at"] is None
        assert ready["operation_limits"] == CAPS
        assert ready["persistent_policy"]["revoked"] is False
        assert ready["joint_rollback_protected"] is False
        assert ready["saas_egress_blockers"] == ["AUD-01", "AR-02"]


@pytest.mark.parametrize(
    "name,value",
    [
        ("calls", True),
        ("calls", "100"),
        ("calls", 201),
        ("tokens", 5_000_001),
        ("tokens", 1.2),
        ("microusd", 20_000_001),
        ("microusd", 0),
        ("intents", 201),
        ("intents", -1),
    ],
)
def test_invalid_caps_do_not_mutate_roots(supervised, name, value):
    cfg, path, _ = supervised
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        headers, payload = request_policy(client, cfg, path, caps={**CAPS, name: value})
        ledger = path.parent / "ledger.jsonl"
        before = ledger.read_bytes()
        result = client.post("/ops/waha/persistent-policy", json=payload, headers=headers)
        assert result.status_code == 409
        assert result.json()["detail"] == "invalid_persistent_policy_caps"
        assert ledger.read_bytes() == before


def test_restart_preserves_policy_and_usage_but_pauses_and_kill_revokes(supervised):
    cfg, path, _ = supervised
    headers = {"Authorization": "Bearer " + cfg.waha_operator_token}
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        _, payload = request_policy(client, cfg, path)
        policy = client.post("/ops/waha/persistent-policy", json=payload, headers=headers).json()
        assert client.post("/ops/resume", headers=headers).status_code == 200
        assert (
            client.post("/ops/waha/activate", headers=headers).json()["scope"]
            == "local_persistent_supervised_waha"
        )
        ready = client.get("/ready", headers=headers).json()
        assert ready["egress"] and ready["mode"] == "local_persistent_supervised_waha"
        client.app.state.journal.reserve(input_tokens=10, output_tokens=10)
        client.app.state.journal.settle(known=True)
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        ready = client.get("/ready", headers=headers).json()
        assert ready["paused"] and not ready["egress"]
        assert ready["persistent_policy"]["id"] == policy["policy_id"]
        assert ready["test_expires_at"] is None
        assert ready["calls_reserved"] == 1 and ready["token_reservation"] == 20
        assert client.post("/ops/resume", headers=headers).status_code == 200
        assert client.post("/ops/waha/activate", headers=headers).status_code == 200
        _, stale = request_policy(client, cfg, path)
        assert client.post("/ops/waha/emergency", headers=headers).status_code == 200
        assert (
            client.post("/ops/waha/persistent-policy", json=stale, headers=headers).status_code
            == 409
        )
        ready = client.get("/ready", headers=headers).json()
        assert ready["persistent_policy"]["revoked"]
        assert client.post("/ops/resume", headers=headers).status_code == 200
        assert client.post("/ops/waha/activate", headers=headers).status_code == 409
        assert client.post("/ops/pause", headers=headers).status_code == 200
        _, fresh = request_policy(client, cfg, path)
        result = client.post("/ops/waha/persistent-policy", json=fresh, headers=headers)
        assert result.status_code == 200 and result.json()["policy_id"] != policy["policy_id"]
        assert result.json()["active"] is False


def test_persistent_scope_refuses_implicit_window_replacement(supervised):
    cfg, path, _ = supervised
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        headers, payload = request_policy(client, cfg, path)
        assert (
            client.post("/ops/waha/persistent-policy", json=payload, headers=headers).status_code
            == 200
        )
        result = client.post(
            "/ops/waha/private-test/window",
            headers=headers,
            json={
                "minutes": 60,
                "acknowledge_joint_rollback": True,
                "commercial_supervised_authorized": True,
            },
        )
        assert result.status_code == 409
        assert client.get("/ready", headers=headers).json()["test_expires_at"] is None


def test_policy_keeps_prior_usage_and_applies_absolute_caps(live):
    _, safety, _, authority, *_ = live
    safety.reserve(input_tokens=10, output_tokens=10)
    safety.settle(known=True)
    before = (safety.scope, safety.calls, safety.reserved_tokens, safety.reserved_microusd)
    caps = {"calls": 2, "tokens": 40, "microusd": 250, "intents": 100}
    authorize_fixture_policy(safety, authority, caps)
    assert (safety.scope, safety.calls, safety.reserved_tokens, safety.reserved_microusd) == before
    safety.change("resume")
    authority.activate()
    safety.reserve(input_tokens=10, output_tokens=10)
    safety.settle(known=True)
    assert safety.calls == 2 and safety.reserved_tokens == 40
    assert authority.current()["usage"] == {"calls": 2, "tokens": 40, "microusd": 250}
    with pytest.raises(GenerationFailure, match="budget_or_pause"):
        safety.reserve(input_tokens=1, output_tokens=1)
    assert safety.calls == 2


@pytest.mark.parametrize("outcome", ["accepted", "timeout"])
def test_persistent_real_outbox_seam_no_duplicate_or_retry(live, outcome):
    _, safety, store, authority, _, delivery, inbound, posts, outcomes, _ = live
    authorize_fixture_policy(safety, authority)
    safety.change("resume")
    authority.activate()
    outcomes["value"] = outcome
    event = inbound("PERSISTENT", "Olá")
    delivery.run_once()
    assert len(posts) == 1
    assert len(authority.current()["intents"]) == 1
    # Replay the exact original provenance. A reconstructed event with the same
    # identity but a new timestamp is a conflict, not a duplicate receipt.
    store.record_webhook_events((event,), require_message_provenance=True)
    delivery.run_once()
    assert len(posts) == 1
    assert store.get_generation(provider="waha", provider_message_id=event.provider_message_id)


def test_policy_revocation_and_short_grant_survive_no_hourly_deadline(live, monkeypatch):
    _, safety, _, authority, *_ = live
    authorize_fixture_policy(safety, authority)
    safety.change("resume")
    authority.activate()
    participant = authority.current()["participant"]
    authority.permit("a" * 64, participant, safety.head)
    grant = authority.current()["grant"]
    assert 119_000 <= grant["expires_at"] - int(time() * 1000) <= 120_000
    monkeypatch.setattr(
        "rj_studio_ai.waha_private_test.time", lambda: grant["expires_at"] / 1000 + 1
    )
    with pytest.raises(AuthorityClosed, match="permission_expired"):
        authority.runtime_command(
            "register",
            intent="a" * 64,
            participant=participant,
            head=safety.head,
            key="b" * 32,
            digest="c" * 64,
        )
    safety.change("emergency")
    assert safety.policy_revoked and authority.current()["policy_revoked"]
    safety.change("resume")
    with pytest.raises(AuthorityClosed, match="activation_denied"):
        authority.activate()
    with pytest.raises(GenerationFailure, match="budget_or_pause"):
        safety.reserve(input_tokens=1, output_tokens=1)


def test_console_policy_surface_requires_auth_csrf_and_explicit_acceptance(console):
    client, runtime, calls = console
    route = "/admin/persistent-policy"
    assert client.post(route, json={}, headers=console_fixtures.ORIGIN).status_code == 401
    headers, _ = sign_in(client, runtime)
    runtime.authorize_persistent = lambda **kw: calls.append(kw) or {"active": False}
    assert client.post(route, json={}, headers=headers).status_code == 409
    payload = {
        "confirmed": True,
        "acknowledge_joint_rollback": True,
        "persistent_operation_authorized": True,
        "confirmed_scope": "fixture-scope",
        "caps": CAPS,
        "operation_revision": 0,
    }
    assert (
        client.post(
            route, json=payload, headers={k: v for k, v in headers.items() if k != "X-Livia-CSRF"}
        ).status_code
        == 403
    )
    result = client.post(route, json=payload, headers=headers)
    assert result.status_code == 200 and result.json()["active"] is False
    assert calls == [
        {
            "caps": CAPS,
            "confirmed_scope": "fixture-scope",
            "acknowledge_joint_rollback": True,
            "persistent_operation_authorized": True,
            "expected_operation_revision": 0,
        }
    ]


def test_resume_requires_current_operator_revision_and_scope(console):
    client, runtime, calls = console
    headers, _ = sign_in(client, runtime)
    payload = {"operation_revision": 0, "confirmed_scope": "fixture-scope"}
    runtime.operation_revision = 1
    assert client.post("/admin/action/resume", json=payload, headers=headers).status_code == 409
    assert not calls
    payload["operation_revision"] = 1
    assert client.post("/admin/action/resume", json=payload, headers=headers).status_code == 200
    assert calls[0][0] == "activate"


def test_authorization_half_commit_remains_closed(live, monkeypatch):
    _, safety, _, authority, *_ = live
    original = WahaSafetyJournal.append

    def disk_failure(self, entry):
        if entry["kind"] == "persistent_policy":
            raise OSError("synthetic disk failure")
        return original(self, entry)

    monkeypatch.setattr(WahaSafetyJournal, "append", disk_failure)
    with pytest.raises(OSError, match="synthetic disk"):
        authorize_fixture_policy(safety, authority)
    state = authority.current()
    assert state["persistent_policy"] and state["paused"] and not state["enabled"]
    with pytest.raises(AuthorityClosed, match="anchoring_fault"):
        safety.refresh()


def test_policy_identity_and_cumulative_usage_validation_before_mutation(supervised, monkeypatch):
    cfg, path, _ = supervised
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        headers, payload = request_policy(client, cfg, path)
        api = client.app.state.api
        original = api.session_info
        monkeypatch.setattr(
            api, "session_info", lambda: {"status": "WORKING", "me": {"id": "wrong@c.us"}}
        )
        assert (
            client.post("/ops/waha/persistent-policy", json=payload, headers=headers).status_code
            == 409
        )
        monkeypatch.setattr(api, "session_info", original)
        assert (
            client.post("/ops/waha/persistent-policy", json=payload, headers=headers).status_code
            == 200
        )
        client.post("/ops/resume", headers=headers)
        client.post("/ops/waha/activate", headers=headers)
        journal = client.app.state.journal
        journal.reserve(input_tokens=10, output_tokens=10)
        journal.settle(known=True)
        client.post("/ops/pause", headers=headers)
        _, payload = request_policy(client, cfg, path, caps={**CAPS, "tokens": 19})
        before = journal.path.read_bytes()
        assert (
            client.post("/ops/waha/persistent-policy", json=payload, headers=headers).status_code
            == 409
        )
        assert journal.path.read_bytes() == before and journal.calls == 1


def test_console_emergency_during_authorization_does_not_clear_latch(runtime, monkeypatch):
    bridge, cfg, _ = runtime
    bridge.configure(
        cfg.waha_secondary_phone,
        cfg.waha_authorized_phones[0],
        "supervised",
        acknowledge_joint_rollback=True,
    )
    monkeypatch.setattr(bridge, "verify", lambda: None)
    before = bridge.operation_revision

    def backend(path, **kwargs):
        if path == "ops/waha/persistent-policy":
            with bridge.control_lock:
                bridge.operation_revision += 1
                bridge.versions.set_setting("emergency_latched", True)
            return {"authorized": True, "active": False}
        return {"paused": True, "control_revision": 1, "authority_revision": 1}

    monkeypatch.setattr(bridge, "backend", backend)
    from rj_studio_ai.console_runtime import ConsoleOperationError

    with pytest.raises(ConsoleOperationError, match="cancelled_by_operator"):
        bridge.authorize_persistent(
            caps=CAPS,
            confirmed_scope=bridge.scope,
            acknowledge_joint_rollback=True,
            persistent_operation_authorized=True,
            expected_operation_revision=before,
        )
    assert bridge.versions.setting("emergency_latched") is True


def test_account_or_mode_switch_never_inherits_policy(runtime):
    bridge, cfg, authority = runtime
    authority._change(
        lambda s: s.update(persistent_policy={"id": "synthetic"}, policy_revoked=False)
    )
    bridge.configure(
        cfg.waha_secondary_phone,
        cfg.waha_authorized_phones[0],
        "supervised",
        acknowledge_joint_rollback=True,
    )
    entries, state = bridge.safety_snapshot(check_database=True)
    assert state.get("persistent_policy") is None and state["deadline"] == 0
    assert sum(e["kind"] == "reserve" for e in entries) == 1
