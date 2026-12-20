import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_waha_b1 import CHAT, settings

from rj_studio_ai.console_runtime import ConsoleOperationError, ConsoleRuntime, private_write
from rj_studio_ai.waha_live import build_waha_pipeline
from rj_studio_ai.waha_private_test import LocalTestAuthority


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    repo = Path(__file__).parents[1]
    source = tmp_path / "source"
    cfg = settings(tmp_path).model_copy(
        update={
            "waha_state_path": source / ".local/b1/backend/conversations.db",
            "waha_control_path": source / ".local/b1/control",
            "waha_witness_path": source / ".local/b1/witness/head.json",
        }
    )
    _, journal, _, _, _, _, _ = build_waha_pipeline(cfg)
    journal.append({"kind": "reserve", "tokens": 6000, "microusd": 30000})
    journal.append({"kind": "settle", "known": True})
    journal._state()
    authority = LocalTestAuthority.prepare(
        source / ".local/livia-test/ledger.jsonl",
        key=cfg.waha_journal_key,
        scope=journal.scope,
        head=journal.head,
        sequence=len(journal.entries),
        participant=hashlib.sha256(CHAT.encode()).hexdigest(),
        deadline=0,
    )
    private_write(source / ".local/livia-test/runtime.json", json.dumps({"scope": journal.scope}))
    values = {
        "WAHA_OPERATOR_TOKEN": cfg.waha_operator_token,
        "WAHA_API_KEY": cfg.waha_api_key,
        "WAHA_WEBHOOK_SECRET": cfg.waha_webhook_secret,
        "WAHA_JOURNAL_KEY": cfg.waha_journal_key,
        "WAHA_SECONDARY_PHONE": cfg.waha_secondary_phone,
        "WAHA_AUTHORIZED_PHONES": json.dumps(list(cfg.waha_authorized_phones)),
        "WAHA_AUDIENCE": "allowlist",
        "OPENAI_API_KEY": "fixture-only",
        "COMPOSE_PROJECT_NAME": "synthetic-console",
    }
    private_write(source / ".env.b1", "\n".join(k + "=" + json.dumps(v) for k, v in values.items()))
    journal.close()
    bridge = ConsoleRuntime(repo, source, tmp_path / "console")
    monkeypatch.setattr(bridge, "compose", lambda *args: None)
    monkeypatch.setattr(bridge, "backend", lambda *args, **kwargs: {"paused": True})
    try:
        yield bridge, cfg, authority
    finally:
        bridge.close()


def test_new_account_keeps_previous_records_usage_and_expired_authority(runtime):
    bridge, cfg, _ = runtime
    original = {
        p: p.read_bytes()
        for p in (bridge.source / ".local").rglob("*")
        if p.is_file() and p.name != "provider-operation.lock"
    }
    bridge.configure("+5511800000000", "+5511800000001", "private")
    entries, authority = bridge.safety_snapshot(check_database=True)
    assert [e for e in entries if e["kind"] == "reserve"] == [
        {"kind": "reserve", "tokens": 6000, "microusd": 30000}
    ]
    assert authority["deadline"] == 0 and authority["paused"] and authority["killed"]
    assert all(p.read_bytes() == data for p, data in original.items())
    from rj_studio_ai.waha_live import WahaSettings

    parsed = WahaSettings(_env_file=bridge.root / ".env.b1")
    assert parsed.waha_secondary_phone == "+5511800000000"
    assert parsed.waha_authorized_phones == ("+5511800000001",)


def test_commercial_scope_cannot_be_activated_with_local_authority(runtime):
    bridge, _, _ = runtime
    root = bridge.root
    with pytest.raises(ConsoleOperationError, match="independent_witness"):
        bridge.configure("+5511800000000", "+5511800000001", "supervised")
    assert bridge.root == root


def test_emergency_latch_requires_new_explicit_authorization(runtime, monkeypatch):
    bridge, _, _ = runtime
    bridge.pause(emergency=True)
    assert bridge.versions.setting("emergency_latched") is True
    with pytest.raises(ConsoleOperationError, match="emergency_requires"):
        bridge.activate()


def test_tampered_source_does_not_provision_new_scope(runtime):
    bridge, _, _ = runtime
    p = bridge.root / ".local/b1/witness/head.json"
    p.write_text('{"head":"changed","sequence":1}')
    with pytest.raises(ConsoleOperationError, match="anchor_mismatch"):
        bridge.configure("+5511800000000", "+5511800000001", "private")
    assert not (bridge.directory / "scopes").exists()


def test_reconciliation_without_causal_receipt_never_contacts_provider(runtime, monkeypatch):
    bridge, _, _ = runtime
    monkeypatch.setattr(bridge, "_reconciliation_rows", lambda: [{"id": 1, "intent": "a"}])
    monkeypatch.setattr(
        bridge, "safety_snapshot", lambda: ([], {"intents": {"a": {"outcome": "unknown"}}})
    )

    def forbidden(*args, **kwargs):
        pytest.fail("unwitnessed reconciliation must never contact provider/backend")

    monkeypatch.setattr(bridge, "verify", forbidden)
    monkeypatch.setattr(bridge, "backend", forbidden)
    with pytest.raises(ConsoleOperationError, match="causal_acceptance_receipt_required"):
        bridge.reconcile(1)


def test_reconciliation_selects_only_the_original_witnessed_provider_id(runtime, monkeypatch):
    bridge, _, _ = runtime
    original = "true_5511800000001@c.us_WITNESSED"
    row = {"id": 1, "intent": "a", "recipient_address": "5511800000001@c.us"}
    monkeypatch.setattr(bridge, "_reconciliation_rows", lambda: [row])
    monkeypatch.setattr(
        bridge,
        "safety_snapshot",
        lambda: (
            [],
            {
                "intents": {
                    "a": {
                        "outcome": "accepted",
                        "acceptance": hashlib.sha256(original.encode()).hexdigest(),
                    }
                }
            },
        ),
    )
    monkeypatch.setattr(bridge, "verify", lambda: {"identity_verified": True})
    messages = [
        {"id": "true_5511800000001@c.us_UNRELATED", "fromMe": True},
        {"id": original, "fromMe": True},
    ]
    observed = []

    def request(method, path):
        assert method == "GET" and "downloadMedia=false" in path
        return SimpleNamespace(status_code=200, json=lambda: messages)

    monkeypatch.setattr(bridge.api, "request", request)
    monkeypatch.setattr(
        bridge,
        "backend",
        lambda path, **kwargs: observed.append((path, kwargs)) or {"reconciled": True},
    )
    assert bridge.reconcile(1) == {"reconciled": True}
    assert observed[0][0] == "ops/waha/reconcile"
    assert observed[0][1]["payload"] == {"intent": "a", "provider_message_id": original}
    messages.pop()
    with pytest.raises(ConsoleOperationError, match="message_not_found"):
        bridge.reconcile(1)
    assert len(observed) == 1


def test_explicit_supervised_exception_is_scoped_and_modes_preserve_usage_and_profile(runtime):
    bridge, cfg, _ = runtime
    profile = bridge.source / ".local/business-profile"
    profile.mkdir()
    bridge.config["sessions"] = str(profile)
    original = bridge.root
    bridge.configure(
        cfg.waha_secondary_phone,
        cfg.waha_authorized_phones[0],
        "supervised",
        acknowledge_joint_rollback=True,
    )
    entries, state = bridge.safety_snapshot(check_database=True)
    assert state["audience"] == "all_direct" and state["operation_mode"] == "supervised"
    assert state["risk_authorization"]["commercial_supervised_authorized"] is True
    assert state["deadline"] == 0 and state["enabled"] is False
    assert bridge.config["sessions"] == str(profile)
    assert sum(e["kind"] == "reserve" for e in entries) == 1
    commercial = bridge.root
    bridge.configure(cfg.waha_secondary_phone, cfg.waha_authorized_phones[0], "private")
    entries, state = bridge.safety_snapshot(check_database=True)
    assert state["audience"] == "allowlist" and state["operation_mode"] == "private"
    assert bridge.root not in {original, commercial}
    assert bridge.config["sessions"] == str(profile)
    assert sum(e["kind"] == "reserve" for e in entries) == 1
    assert original.exists() and commercial.exists()


def test_message_metadata_exposes_observed_usage_and_real_attempts(runtime):
    from test_waha_b1 import envelope
    from test_waha_b1 import request as webhook_request

    from rj_studio_ai.generation import GenerationMetric
    from rj_studio_ai.persistence import DeliveryState

    bridge, cfg, _ = runtime
    adapter, journal, store, *_ = build_waha_pipeline(cfg)
    try:
        journal.change("resume")
        event = adapter.receive(webhook_request(envelope("Oi", "METADATA"))).events[0]
        store.record_webhook_events((event,), require_message_provenance=True)
        claim = store.claim_generation(event)
        metric = GenerationMetric(
            provider="openai",
            model="synthetic-model",
            configuration="effort=low",
            latency_ms=123,
            input_tokens=100,
            output_tokens=20,
            total_tokens=120,
            estimated_cost_microusd=None,
            outcome="success",
            error_code=None,
        )
        store.record_generation_metric(
            inbound_message_id=claim.inbound_message_id,
            attempt_number=1,
            metric=metric,
        )
        assert store.complete_generation(
            inbound_message_id=claim.inbound_message_id,
            owner_token=claim.owner_token,
            reply_body="Olá.",
            delivery_state=DeliveryState.PENDING,
        )
        opaque = store.automation_identifier(claim.inbound_message_id)
        bridge.config["parent_scopes"] = ["old-synthetic-scope"]
        bridge.versions.trace(bridge.scope, claim.inbound_message_id, {"source": "current"})
        # A later write in an ancestor must not replace this account's evidence.
        bridge.versions.trace("old-synthetic-scope", claim.inbound_message_id, {"source": "old"})
        messages = bridge.messages(opaque)
        response = next(m for m in messages if m["direction"] == "outbound")
        assert response["model"] == "synthetic-model" and response["model_provider"] == "openai"
        assert (response["input_tokens"], response["output_tokens"]) == (100, 20)
        assert response["estimated_cost_microusd"] is None
        assert response["delivery_attempts"] == 0 and response["delivery"] == "pending"
        assert response["delivery_block_reason"] is None
        assert response["trace"] == {"source": "current"}

        from rj_studio_ai.ycloud_console import ProviderConsoleRuntime

        class SyntheticYCloudView(ProviderConsoleRuntime):
            def __init__(self):
                self.versions = bridge.versions
                self.config = {"parent_scopes": [bridge.scope, "old-synthetic-scope"]}
                self.ycloud = {}

            @property
            def scope(self):
                return "synthetic-ycloud-scope"

            def database(self):
                return bridge.database()

        bridge.versions.set_setting("selected_provider", "ycloud")
        view = SyntheticYCloudView()
        response_without_trace = next(
            m for m in view.messages(opaque) if m["direction"] == "outbound"
        )
        assert response_without_trace["trace"] is None
        bridge.versions.trace(
            "synthetic-ycloud-scope", claim.inbound_message_id, {"source": "ycloud"}
        )
        response_with_trace = next(m for m in view.messages(opaque) if m["direction"] == "outbound")
        assert response_with_trace["trace"] == {"source": "ycloud"}
        assert not any(
            "key" in key or "token" in key
            for key in response
            if key not in {"input_tokens", "output_tokens"}
        )
    finally:
        journal.close()
