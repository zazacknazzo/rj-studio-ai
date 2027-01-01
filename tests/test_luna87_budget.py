"""A reviewed booking can use the last allowed model call, never a stale grant."""

from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda_pg import get
from test_luna87_channel import book, internal_channel
from test_luna87_channel import offer as offered
from test_luna87_channel import salon as isolated
from test_luna87_channel import sessions as team_sessions

from rj_studio_ai.livia_pg import linked_online
from rj_studio_ai.livia_pg.desk import ChannelDesk
from rj_studio_ai.ycloud_policy import call_key, logical_identity

offer = offered
salon = isolated
sessions = team_sessions


class TestFinalGrant:
    pytestmark = internal_channel

    def test_last_paid_review_finishes_the_booking(self, salon, sessions, offer, monkeypatch):
        journal = salon.state.journal
        status = journal.monthly_budget_status
        cap = status()["models_reserved"] + 4

        def four_left():
            budget = status()
            budget["monthly_model_cap"] = cap
            if budget["models_reserved"] >= cap:
                budget.update(available=False, block_reason="monthly_model_cap_reached")
            return budget

        monkeypatch.setattr(journal, "monthly_budget_status", four_left)
        assert book(salon, offer)["completed"] == "book"
        assert not four_left()["available"]
        assert len(salon.calls) == 8 and len(salon.sent) == 2
        live = salon.ops.get("/ready").json()
        assert "ai_budget_unavailable" in live["commercial_blockers"]
        monkeypatch.setattr(linked_online, "_probe", lambda _: live)
        assert not linked_online._dispatchable(salon.state.store.settings)
        (visit,) = get(sessions[1])["visits"]
        assert visit["status"] == "confirmed"

    def test_readiness_respects_unresolved_manual_receipt(self, salon, monkeypatch):
        from rj_studio_ai.livia_pg import recovery

        original = recovery.manual_blocked

        def missing(db, journal):
            return original(
                db, SimpleNamespace(manual_attempts={"unconfirmed": {}}, manual_accepted={})
            )

        monkeypatch.setattr(recovery, "manual_blocked", missing)
        live = salon.ops.get("/ready").json()
        assert live["generation_queue_blocked"] and not live["commercial_ready"]
        assert "delivery_review" in live["commercial_blockers"]
        monkeypatch.setattr(linked_online, "_probe", lambda _: live)
        assert not linked_online._dispatchable(salon.state.store.settings)
        assert not salon.sent


def test_observer_waits_for_inflight_without_assuming_permission(monkeypatch):
    config = SimpleNamespace(general_inbound=True)
    ready = dict(
        egress=True,
        audience="customer_initiated",
        paused=False,
        openai_configured=True,
        continuous_policy_ready=True,
        operational_failure=False,
        uncertain_deliveries=0,
        generation_queue_blocked=False,
        monthly_ai_budget={"available": True},
    )
    busy = dict(ready, egress=False, generation_in_progress=True, unresolved_model_call=True)
    replies = iter(
        [
            busy,
            ready,
            busy,
            dict(busy, generation_in_progress=False),
            dict(busy, paused=True),
            dict(ready, monthly_ai_budget=None),
        ]
    )
    monkeypatch.setattr(linked_online, "_probe", lambda _: next(replies))
    monkeypatch.setattr("time.sleep", lambda _: None)
    assert linked_online._dispatchable(config)
    for _ in range(4):
        assert not linked_online._dispatchable(config, remaining=0)


def test_preview_needs_two_calls_and_only_current_paid_review_can_finish():
    budget = dict(available=True, monthly_model_cap=10, models_reserved=8)
    key = call_key(logical_identity("book"), "reaudit")
    journal = SimpleNamespace(
        monthly_budget_status=lambda: budget,
        paused=False,
        manual_only=False,
        credits={key: {}},
        control_revision=7,
        model_reservations={key: dict(revision=7)},
    )
    settings = SimpleNamespace(
        ycloud_phone="channel",
        v2_schedule="internal",
        v2_reply="free",
        supervised_pilot=True,
        llm_input_token_budget=32768,
        openai_max_output_tokens=1024,
    )
    desk = ChannelDesk(
        SimpleNamespace(
            journal=journal,
            active=lambda: True,
            settings=settings,
            pg=SimpleNamespace(profile=None, gate=SimpleNamespace(store=None, binding=["test"])),
        )
    )
    message = SimpleNamespace(provider_message_id="book")
    assert desk.can_schedule()
    budget["models_reserved"] += 1
    assert not desk.can_schedule()
    assert desk.can_schedule(reviewed_message=message)
    budget.update(available=False, block_reason="monthly_budget_exhausted")
    assert not desk.can_schedule()
    assert desk.can_schedule(reviewed_message=message)
    assert not desk.can_schedule(reviewed_message=SimpleNamespace(provider_message_id="other"))
    budget["block_reason"] = "monthly_budget_prices_require_review"
    assert not desk.can_schedule(reviewed_message=message)
    budget["block_reason"] = "monthly_model_cap_reached"
    journal.paused = True
    assert not desk.can_schedule(reviewed_message=message)
    journal.paused = False
    journal.control_revision += 1
    assert not desk.can_schedule(reviewed_message=message)
    journal.control_revision -= 1
    journal.credits.clear()
    assert not desk.can_schedule(reviewed_message=message)
