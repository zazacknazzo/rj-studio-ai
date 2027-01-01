import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event, RLock

import pytest
from fastapi.testclient import TestClient
from test_ycloud_live import CUSTOMER, OPERATOR, composition, event, post, process_ready

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.generation import GeneratedReply, GenerationFailure, GenerationMetric
from rj_studio_ai.knowledge_versions import KnowledgeVersions
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.waha_monthly_budget import MODEL, microbrl, period
from rj_studio_ai.waha_safety import WahaSafetyError, WahaSafetyJournal
from rj_studio_ai.ycloud_console import ProviderConsoleRuntime
from rj_studio_ai.ycloud_live import create_ycloud_app
from rj_studio_ai.ycloud_policy import logical_identity, propose_policy, validate_policy

AUTH = {"Authorization": "Bearer " + OPERATOR}


@pytest.mark.parametrize("reader", ["budget", "policy"])
def test_readers_never_observe_inherited_budget_before_prior_provider_carry(
    continuous, reader, monkeypatch
):
    _, app, _, _, _, _ = continuous
    prior = {"calls": 32, "tokens": 671402, "microusd": 1924274, "source_sha256": "d" * 64}
    assert configure(app, prior_reservations=prior).status_code == 200
    journal = app.state.journal
    expected = microbrl(prior["microusd"])
    entered = Event()

    def read():
        entered.set()
        return journal.monthly_budget_status() if reader == "budget" else journal.policy_current()

    with ThreadPoolExecutor(max_workers=1) as pool:
        with journal.lock:
            # Stop a real replay at its inherited intermediate state. It has
            # not yet restored the YCloud policy or added previous-provider use.
            # Hold replay before the provider hook restores policy/carry.
            with monkeypatch.context() as replay:
                replay.setattr(journal, "_after_entry", lambda entry: None)
                WahaSafetyJournal._state(journal)
            assert journal.persistent_policy is None
            future = pool.submit(read)
            assert entered.wait(2)
            try:
                with pytest.raises(TimeoutError):
                    future.result(timeout=0.05)
            finally:
                journal._state()
        observed = future.result(timeout=10)
    if reader == "budget":
        assert observed["reserved_microbrl"] == expected
        assert observed["previous_operations_microbrl"] == expected
        assert observed["lifetime_caps_still_apply"] is False
    else:
        assert observed is True
    ready = TestClient(app).get("/ready", headers=AUTH).json()
    assert ready["continuous_policy_ready"]
    assert ready["persistent_policy"]["prior_reservations"] == prior
    assert ready["monthly_ai_budget"]["reserved_microbrl"] == expected


class Witness:
    """Only protocol observations here; real durable enforcement is tested in workerd."""

    def __init__(self):
        self.policy_id = self.policy = None
        self.active, self.revision = False, 0
        self.commands, self.models, self.consumed = [], set(), set()
        self.carry = None
        self.deny_model = False

    def command(self, action, **kwargs):
        self.commands.append((action, copy.deepcopy(kwargs)))
        if action in {"pause", "emergency"}:
            self.active = False
            self.revision += 1
        elif action == "configure":
            assert not self.active and kwargs["expected_revision"] == self.revision
            self.policy = copy.deepcopy(kwargs["policy"])
            self.carry = kwargs["carry"]
            self.retired = kwargs["retired"]
            self.revision += 1
        elif action == "activate":
            assert not self.policy or kwargs["policy_id"] == self.policy["id"]
            self.active = True
        elif action == "model":
            if self.deny_model or kwargs["identity"] in self.models:
                raise OutboundOutcomeUnknown("synthetic_denial")
            self.models.add(kwargs["identity"])
        return {
            "active": self.active,
            "revision": self.revision,
            "policy": copy.deepcopy(self.policy),
        }

    def consume(self, identity, digest):
        assert self.active and identity not in self.consumed
        if self.policy:
            assert identity in self.models
        self.consumed.add(identity)


class Model:
    def __init__(self):
        self.calls = []

    def is_configured(self):
        return True

    def generate(self, message, **kwargs):
        self.calls.append(message.provider_message_id)
        return GeneratedReply.from_reply_text(
            "Resposta sintética.",
            metric=GenerationMetric(
                "openai",
                MODEL,
                "synthetic",
                1,
                10,
                10,
                20,
                None,
                "success",
                None,
            ),
        )


@pytest.fixture
def continuous(tmp_path, monkeypatch, request):
    model, witness = Model(), Witness()
    monkeypatch.setattr("rj_studio_ai.waha_live.generator_from_settings", lambda _: model)
    now = datetime.now(UTC)
    # Only the explicit year-boundary scenarios use a historical budget clock.
    budget_start = getattr(request, "param", now)
    clock = {"at": int(budget_start.timestamp() * 1000)}
    settings, app, _, api = composition(
        tmp_path,
        production_generator=True,
        witness=witness,
        budget_clock=lambda: clock["at"],
        settings_changes={
            "ycloud_operation_mode": "continuous",
            "ycloud_authorized_at": now - timedelta(hours=2),
            "ycloud_authorized_until": now - timedelta(hours=1),
        },
    )
    yield settings, app, api, model, witness, clock
    app.state.journal.close()
    app.state.lease.close()


def configure(app, *, prior_reservations=None, client=None):
    client = client or TestClient(app)
    ready = client.get("/ready", headers=AUTH).json()
    return client.post(
        "/ops/continuous-policy",
        headers=AUTH,
        json={
            "confirmed_scope": ready["scope"],
            "control_revision": ready["control_revision"],
            "monthly_limit_brl": 50,
            "persistent_operation_authorized": True,
            "acknowledge_joint_rollback": True,
            "prior_reservations": prior_reservations,
        },
    )


def test_continuous_upgrade_after_expired_test_is_paused_and_budgeted(continuous):
    _, app, api, model, witness, _ = continuous
    client = TestClient(app)
    assert not app.state.store.active()
    assert client.post("/ops/activate", headers=AUTH).status_code == 409
    response = configure(app)
    assert response.status_code == 200
    ready = response.json()
    assert ready["paused"] and not ready["egress"]
    assert ready["test_expires_at"] is None and ready["continuous_policy_ready"]
    assert ready["monthly_ai_budget"]["limit_microbrl"] == 50_000_000
    assert client.post("/ops/activate", headers=AUTH).status_code == 200
    assert post(client, event()).status_code == 204
    process_ready(app)
    assert model.calls == ["wamid.one"]
    assert app.state.journal.calls == 1 and not app.state.journal.unresolved
    reservation = next(data for action, data in witness.commands if action == "model")
    assert (
        reservation["amount_microbrl"]
        == app.state.journal.monthly_budget_status()["reserved_microbrl"]
    )
    assert reservation["policy_id"] == ready["persistent_policy"]["id"]
    delivery = OutboundDeliveryRunner(app.state.store, app.state.sender, 1).run_once()
    assert delivery.state.value == "accepted" and len(api.sent) == 1
    assert witness.consumed == {logical_identity("wamid.one")}
    assert not post(client, event(identity="outside", **{"from": "+15550009999"})).is_error
    process_ready(app)
    assert len(model.calls) == 1


def test_configuration_auth_scope_and_revision_cannot_be_bypassed(continuous):
    _, app, _, model, witness, _ = continuous
    client = TestClient(app)
    assert client.post("/ops/continuous-policy", json={}).status_code == 401
    assert client.post("/ops/continuous-policy", headers=AUTH, json={}).status_code == 409
    assert not witness.policy and not model.calls
    app.state.journal.change("resume")
    with pytest.raises(GenerationFailure):
        app.state.journal.reserve(input_tokens=1, output_tokens=1, model=MODEL)
    assert not app.state.store.active()
    assert configure(app).status_code == 409


def test_monthly_reservation_denies_before_paid_model_http(continuous):
    _, app, _, model, _, _ = continuous
    assert configure(app).status_code == 200
    journal = app.state.journal
    journal.change("resume")
    journal.company_limit = 2_500_008
    for _ in range(5):
        journal.reserve(input_tokens=128000, output_tokens=8192, model=MODEL)
        journal.settle(known=True)
    journal.reserve(input_tokens=111411, output_tokens=1, model=MODEL)
    journal.settle(known=True)
    before = journal.path.read_bytes()
    assert journal.monthly_budget_status()["reserved_microbrl"] == 2_500_008
    with pytest.raises(GenerationFailure, match="monthly_budget_exhausted"):
        journal.reserve(input_tokens=0, output_tokens=1, model=MODEL)
    assert journal.path.read_bytes() == before and not model.calls
    assert post(TestClient(app), event()).status_code == 204
    process_ready(app)
    assert not model.calls


def test_witness_denial_keeps_local_reservation_without_paid_request(continuous):
    _, app, _, model, witness, _ = continuous
    assert configure(app).status_code == 200
    client = TestClient(app)
    client.post("/ops/activate", headers=AUTH)
    witness.deny_model = True
    post(client, event())
    process_ready(app)
    assert not model.calls
    assert app.state.journal.calls == 1 and not app.state.journal.unresolved
    assert app.state.journal.monthly_budget_status()["reserved_microbrl"] > 0


december = pytest.mark.parametrize(
    "continuous", [datetime(2026, 12, 30, 15, tzinfo=UTC)], indirect=True, ids=["December"]
)


@december
def test_month_boundary_clock_rollback_expiry_and_emergency(continuous):
    _, app, _, _, _, clock = continuous
    assert configure(app).status_code == 200
    journal = app.state.journal
    journal.change("resume")
    clock["at"] = int(datetime(2027, 1, 1, 2, 59, 59, tzinfo=UTC).timestamp() * 1000)
    journal.reserve(input_tokens=10, output_tokens=10, model=MODEL)
    journal.settle(known=True)
    previous = dict(journal.budget_months)
    clock["at"] += 1000
    assert period(clock["at"]) == "2027-01"
    assert journal.monthly_budget_status()["reserved_microbrl"] == 0
    journal.reserve(input_tokens=10, output_tokens=10, model=MODEL)
    journal.settle(known=True)
    assert (
        len(journal.budget_months) == 2 and journal.budget_months["2026-12"] == previous["2026-12"]
    )
    clock["at"] -= 1000
    with pytest.raises(GenerationFailure):
        journal.reserve(input_tokens=10, output_tokens=10, model=MODEL)
    clock["at"] = journal.monthly_budget["valid_until"]
    assert not journal.policy_current()
    journal.change("emergency")
    journal.change("resume")
    assert journal.policy_revoked and not journal.permits_generation(CUSTOMER)


def test_concurrent_reservations_remain_serialized(continuous):
    _, app, _, _, _, _ = continuous
    configure(app)
    journal = app.state.journal
    journal.change("resume")

    journal.company_limit = 2_500_008

    def attempt(_):
        try:
            with journal.lock:
                journal.reserve(input_tokens=128000, output_tokens=8192, model=MODEL)
                journal.settle(known=True)
            return True
        except GenerationFailure:
            return False

    with ThreadPoolExecutor(max_workers=4) as threads:
        assert sum(threads.map(attempt, range(8))) == 5
    assert journal.calls == 5


def test_existing_private_usage_and_partial_adoption_are_preserved(tmp_path, monkeypatch):
    model, witness = Model(), Witness()
    monkeypatch.setattr("rj_studio_ai.waha_live.generator_from_settings", lambda _: model)
    clock = {"at": int(datetime.now(UTC).timestamp() * 1000)}
    settings, app, _, api = composition(tmp_path, production_generator=True, witness=witness)
    client = TestClient(app)
    client.post("/ops/activate", headers=AUTH)
    for identity in ["one", "two"]:
        post(client, event(identity=identity))
        process_ready(app)
        OutboundDeliveryRunner(app.state.store, app.state.sender, 1).run_once()
    before = (
        app.state.journal.calls,
        app.state.journal.reserved_tokens,
        app.state.journal.reserved_microusd,
    )
    app.state.journal.close()
    app.state.lease.close()
    settings.ycloud_operation_mode = "continuous"
    upgraded = create_ycloud_app(
        settings, witness=witness, api=api, budget_clock=lambda: clock["at"]
    )
    try:
        assert configure(upgraded).status_code == 200
        journal = upgraded.state.journal
        assert (journal.calls, journal.reserved_tokens, journal.reserved_microusd) == before
        assert witness.carry == {"models": 2, "submissions": 2, "microbrl": microbrl(before[2])}
        assert {r["identity"] for r in witness.retired} == {
            logical_identity("wamid.one"),
            logical_identity("wamid.two"),
        }
        months = dict(journal.budget_months)
        assert configure(upgraded).status_code == 200
        assert journal.budget_months == months and journal.calls == 2
        journal.close()
        upgraded.state.lease.close()
        restarted = create_ycloud_app(
            settings, witness=witness, api=api, budget_clock=lambda: clock["at"]
        )
        try:
            assert restarted.state.journal.paused and not restarted.state.store.active()
            assert (
                restarted.state.journal.calls == 2
                and restarted.state.journal.budget_months == months
            )
        finally:
            restarted.state.journal.close()
            restarted.state.lease.close()
    finally:
        upgraded.state.journal.close()
        upgraded.state.lease.close()


@pytest.mark.parametrize(
    "changes",
    [
        {"audience": "all_direct"},
        {"joint_rollback_accepted": 1},
        {"monthly_model_cap": 1001},
        {"version": True},
    ],
)
def test_policy_cannot_expand_scope_or_change_limits(continuous, changes):
    _, app, _, _, _, clock = continuous
    proposal = propose_policy(app.state.journal.scope, clock["at"])
    proposal.update(changes)
    with pytest.raises(WahaSafetyError):
        validate_policy(proposal, app.state.journal.scope)


def test_verified_previous_provider_carry_is_preserved_on_reconfiguration(continuous):
    _, app, _, _, witness, _ = continuous
    prior = {"calls": 3, "tokens": 1000, "microusd": 10000, "source_sha256": "d" * 64}
    response = configure(app, prior_reservations=prior)
    assert response.status_code == 200
    status = response.json()["monthly_ai_budget"]
    assert status["previous_operations_microbrl"] == status["reserved_microbrl"] == 120000
    assert witness.carry["microbrl"] == 120000
    assert app.state.journal.calls == 0
    assert configure(app).json()["monthly_ai_budget"]["reserved_microbrl"] == 120000
    assert app.state.journal.persistent_policy["prior_reservations"] == prior


@december
def test_remote_approval_survives_partial_local_write_and_calendar_boundary(
    continuous, monkeypatch
):
    _, app, _, model, witness, clock = continuous
    journal = app.state.journal
    append = journal.append

    def fail_monthly(entry):
        if entry["kind"] == "monthly_budget":
            raise OSError("synthetic_interrupted_configuration")
        return append(entry)

    monkeypatch.setattr(journal, "append", fail_monthly)
    client = TestClient(app, raise_server_exceptions=False)
    assert configure(app, client=client).status_code == 500
    assert witness.policy is not None and journal.monthly_budget is None
    assert not journal.policy_current() and not model.calls
    original_policy = copy.deepcopy(witness.policy)
    monkeypatch.setattr(journal, "append", append)
    clock["at"] = int(datetime(2027, 1, 1, 3, tzinfo=UTC).timestamp() * 1000)
    result = configure(app)
    assert result.status_code == 200
    assert journal.persistent_policy == original_policy
    assert journal.monthly_budget["configured_at"] == original_policy["approved_at"]
    assert len([c for c, _ in witness.commands if c == "configure"]) == 1
    assert "2026-12" in journal.budget_months
    assert journal.paused and not model.calls


@december
def test_unknown_usage_or_unverified_time_cannot_be_cleared_by_new_month(continuous):
    _, app, _, _, _, clock = continuous
    configure(app)
    journal = app.state.journal
    journal.change("resume")
    journal.reserve(input_tokens=100, output_tokens=100, model=MODEL)
    journal.settle(known=False)
    clock["at"] = int(datetime(2027, 1, 1, 3, tzinfo=UTC).timestamp() * 1000)
    assert not journal.permits_generation(CUSTOMER)
    journal.change("pause")
    assert configure(app).status_code == 409
    assert journal.unresolved and journal.calls == 1


def test_console_uses_continuous_monthly_budget_without_legacy_twenty_call_block(continuous):
    settings, app, _, _, _, _ = continuous
    configure(app)
    journal = app.state.journal
    journal.change("resume")
    for _ in range(21):
        journal.reserve(input_tokens=1, output_tokens=1, model=MODEL)
        journal.settle(known=True)
    journal.change("pause")
    bridge = object.__new__(ProviderConsoleRuntime)
    bridge.lock = RLock()
    bridge.operation_revision = 0
    bridge.config = {"root": str(settings.ycloud_provider_root)}
    bridge.versions = KnowledgeVersions(
        settings.salon_knowledge_versions_path, Path("knowledge/rj_studio.yaml").resolve()
    )
    bridge.versions.set_setting("selected_provider", "ycloud")
    bridge.ycloud = {
        "ycloud_state": str(settings.ycloud_state),
        "ycloud_phone": settings.ycloud_phone,
        "ycloud_participants": list(settings.ycloud_participants),
        "ycloud_authorized_at": settings.ycloud_authorized_at.isoformat(),
        "ycloud_authorized_until": settings.ycloud_authorized_until.isoformat(),
    }
    client = TestClient(app)

    def backend(path, *, payload=None, **kwargs):
        response = (
            client.get("/" + path, headers=AUTH)
            if payload is None
            else client.post("/" + path, headers=AUTH, json=payload)
        )
        assert response.status_code == 200
        return response.json()

    bridge.backend = backend
    summary = bridge.summary()
    assert summary["test_expires_at"] is None
    assert summary["persistent_policy"]["audience"] == "allowlist"
    assert summary["monthly_ai_budget"]["models_reserved"] == 21
    assert summary["operation_diagnostics"]["limits"]["calls"]["maximum"] == 1000
    assert "calls_limit_reached" not in {
        b["code"] for b in summary["operation_diagnostics"]["blockers"]
    }
    amount = summary["monthly_ai_budget"]["reserved_microbrl"]
    bridge.configure_monthly_budget(confirmed_scope=bridge.scope, operation_revision=0)
    assert bridge.summary()["monthly_ai_budget"]["reserved_microbrl"] == amount


def test_lower_company_ceiling_blocks_before_reservation(continuous):
    _, app, _, _, _, _ = continuous
    journal = app.state.journal
    journal.company_limit = 1_000_000
    prior = {"calls": 1, "tokens": 10000, "microusd": 70000, "source_sha256": "d" * 64}
    assert configure(app, prior_reservations=prior).status_code == 200
    assert TestClient(app).post("/ops/activate", headers=AUTH).status_code == 200
    status = journal.monthly_budget_status()
    assert status["alert_percent"] == 80
    before = journal.calls
    with pytest.raises(GenerationFailure):
        journal.reserve(input_tokens=60000, output_tokens=100, model=MODEL)
    assert journal.calls == before
    journal.company_limit = status["reserved_microbrl"]
    status = journal.monthly_budget_status()
    assert status["alert_percent"] == 100 and not status["available"]
