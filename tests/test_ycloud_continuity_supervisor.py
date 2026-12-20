"""Opt-in boot recovery and operator priority, without threads or network."""

from threading import RLock
from types import SimpleNamespace

import pytest

from rj_studio_ai.ycloud_continuity import YCloudContinuity


def supervisor(**changes):
    journal = SimpleNamespace(
        lock=RLock(),
        refresh=lambda: None,
        continuity_enabled=True,
        continuity_desired=True,
        control_revision=7,
        policy_revoked=False,
        unresolved=False,
        paused=True,
    )
    observed = {
        "continuous_policy_ready": True,
        "runtime_ready": True,
        "uncertain_deliveries": 0,
        "executor_failure": False,
        "monthly_ai_budget": {"available": True},
        "external_authorization_current": True,
        **changes,
    }
    effects = []

    def change(action):
        journal.paused = action == "pause"
        journal.control_revision += 1

    journal.change = change

    def resume():
        journal.change("resume")
        effects.append("resume")

    control = YCloudContinuity(
        journal,
        observe=lambda: observed,
        probe_account=lambda: effects.append("account"),
        resume_local=resume,
        terminate=lambda: effects.append("restart"),
    )
    return control, journal, effects


def test_boot_recovery_uses_existing_authority_and_checks_account_once():
    control, journal, effects = supervisor()
    control.tick()
    control.tick()
    assert effects == ["account", "resume"] and not journal.paused


@pytest.mark.parametrize("field", ["continuity_enabled", "continuity_desired"])
def test_operator_disabled_recovery_is_never_resumed(field):
    control, journal, effects = supervisor()
    setattr(journal, field, False)
    control.tick()
    assert not effects and journal.paused


@pytest.mark.parametrize(
    "change",
    [
        {"continuous_policy_ready": False},
        {"runtime_ready": False},
        {"uncertain_deliveries": 1},
        {"monthly_ai_budget": {"available": False}},
        {"external_authorization_current": False},
    ],
)
def test_blocked_or_externally_paused_authority_is_not_activated(change):
    control, journal, effects = supervisor(**change)
    control.tick()
    assert not effects and journal.paused


@pytest.mark.parametrize("field", ["unresolved", "policy_revoked"])
def test_uncertainty_or_emergency_prevents_resume(field):
    control, journal, effects = supervisor()
    setattr(journal, field, True)
    control.tick()
    assert not effects and journal.paused


def test_network_failure_recovers_on_later_check_without_manual_intervention():
    control, journal, effects = supervisor()
    probe = control.probe_account

    def fail():
        raise TimeoutError("synthetic")

    control.probe_account = fail
    control.tick()
    assert journal.paused and not effects
    control.probe_account = probe
    control.tick()
    assert not journal.paused and effects == ["account", "resume"]


def test_operator_pause_during_probe_wins_over_obsolete_recovery():
    control, journal, effects = supervisor()

    def pause():
        journal.continuity_desired = False
        journal.control_revision += 1

    control.probe_account = pause
    control.tick()
    assert journal.paused and not effects


def test_only_failed_executors_request_process_restart():
    control, journal, effects = supervisor(executor_failure=True)
    control.tick()
    assert journal.paused and effects == ["restart"]
    assert journal.continuity_desired


def test_normal_in_flight_model_is_not_reported_as_operational_failure():
    control, journal, effects = supervisor(generation_in_progress=True)
    journal.unresolved = True
    control.tick()
    assert not effects and control.last_error is None


def test_known_usage_is_reconciled_even_when_automatic_resume_is_disabled():
    control, journal, effects = supervisor()
    journal.continuity_enabled = False
    control.maintenance = lambda: effects.append("reconcile-known-usage")
    control.tick()
    assert effects == ["reconcile-known-usage"] and journal.paused
