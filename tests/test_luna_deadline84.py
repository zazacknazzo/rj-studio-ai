"""Local capture shares a finite deadline across calls. No provider or live channel."""

from contextlib import nullcontext
from datetime import timedelta
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from test_ordered_generation import NOW, FakeClock, _message, _store

from rj_studio_ai.deadline import ExecutionDeadline
from rj_studio_ai.generation import GenerationFailure, GenerationTimeout
from rj_studio_ai.livia_local.pipeline import Pump
from rj_studio_ai.livia_pg import agenda_delivery, dialogue, turn


def local_pump(tmp_path, monkeypatch, mode="contextual", interactive=None, generator=None):
    monkeypatch.setenv("LIVIA_INTERPRETATION", mode)
    store = _store(tmp_path / "capture.db")
    store.batching_provider = "test-provider"
    store.channel = "simulation-test"
    store.interactive = interactive
    store.profile = SimpleNamespace(version=1, snapshot=lambda: dict(id=1, catalog=[]))
    store.journal = SimpleNamespace(lock=RLock())
    store.revision = 2
    store.delivery_enabled = store.available = lambda: True
    return Pump(store, responder_type=turn.simulation_responder(store), generator=generator)


@pytest.mark.parametrize("interactive,late", [(False, False), (True, False), (False, True)])
def test_four_calls_spend_one_deadline_and_reserve_finalization(
    tmp_path, monkeypatch, interactive, late
):
    clock = FakeClock()
    budgets = []

    def infer(*args):
        budgets.append(args[-1])
        clock.advance(11)

    def run_turn(*, call, **kwargs):
        for stage in ("generation", "audit", "correction", "reaudit"):
            call(stage, {})
        if late:
            clock.advance(5)  # Only the finalization margin remains.
        return dict(status="approved", final="OK", stages=[])

    generator = SimpleNamespace(infer_turn=infer, infer=infer)
    access = SimpleNamespace(pending=set()) if interactive else None
    pump = local_pump(tmp_path, monkeypatch, interactive=access, generator=generator)
    store = pump.store
    message = _message("first")
    claim = store.claim_generation(message, now=NOW)
    assert claim.lease_expires_at == NOW + timedelta(seconds=55)
    # Exercise the real call and finalization budgets, isolating private PG queries.
    db = Mock()
    db.execute.return_value.fetchone.return_value = None
    monkeypatch.setattr(store, "_connect", lambda: nullcontext(db))
    monkeypatch.setattr(store, "complete_generation", Mock(return_value=True))
    responder = pump.processing.responder
    monkeypatch.setattr(
        responder, "_build_context", lambda *a: SimpleNamespace(knowledge_version=1)
    )
    monkeypatch.setattr(turn, "inputs", lambda *a, **kw: {})
    monkeypatch.setattr(turn, "owned", lambda *a: True)
    monkeypatch.setattr(turn, "run_turn", run_turn)
    reply = responder.process_persisted(message, monotonic_clock=clock, preclaimed=claim)
    assert budgets == [49, 38, 27, 16]
    if late:
        assert reply is None
        store.complete_generation.assert_not_called()
    else:
        assert reply.body == "OK"
        assert store.complete_generation.call_args.kwargs["lock_timeout"] == 6


def test_late_agenda_still_requires_ownership_and_eight_seconds(tmp_path, monkeypatch):
    pump = local_pump(tmp_path, monkeypatch)
    store = pump.store
    message = _message("first")
    claim = store.claim_generation(message, now=NOW)
    clock = FakeClock()

    def now(zone=None):
        return NOW + timedelta(seconds=clock())

    monkeypatch.setattr(turn, "datetime", SimpleNamespace(now=now))
    execute = Mock()
    monkeypatch.setattr(dialogue.agenda52, "execute", execute)

    def probe(message, claim, deadline, **kwargs):
        def current():
            return turn.owned(store, claim, 1, 2)

        calendar = dialogue.Calendar(store, claim, message, current, deadline, [])
        clock.advance(41)
        assert deadline.work_budget() == 8
        calendar.execute(None, True)
        store.admit_generation(_message("new"), now=now())
        with pytest.raises(GenerationFailure, match="superseded"):
            calendar.execute(None, True)
        clock.advance(1)
        with pytest.raises(GenerationTimeout, match="deadline_before_call"):
            calendar.execute(None, True)
        execute.assert_called_once()

    responder = pump.processing.responder
    monkeypatch.setattr(responder, "_generate_and_complete", probe)
    responder.process_persisted(message, monotonic_clock=clock, preclaimed=claim)


def test_crash_recovery_replaces_the_owner_only_after_expiry(tmp_path, monkeypatch):
    store = local_pump(tmp_path, monkeypatch).store
    message = _message("first")
    first = store.claim_generation(message, now=NOW)
    assert not store.claim_generation(message, now=NOW + timedelta(seconds=54)).acquired
    expiry = NOW + timedelta(seconds=55)
    recovered = store.claim_generation(message, now=expiry)
    assert recovered.acquired and recovered.owner_token != first.owner_token
    assert not store.complete_generation(
        inbound_message_id=first.inbound_message_id,
        owner_token=first.owner_token,
        reply_body="stale",
        now=expiry,
    )


@pytest.mark.parametrize("status", ["timeout", "superseded", "budget"])
def test_final_agenda_refusal_discards_preview_without_stopping_pump(monkeypatch, status):
    clock = FakeClock()
    deadline = ExecutionDeadline.start(clock=clock, total_seconds=50)
    if status == "timeout":
        clock.advance(48.5)
        assert 0 < deadline.work_budget() < 1
    execute = Mock(side_effect=GenerationFailure("budget"))
    monkeypatch.setattr(dialogue.agenda52, "execute", execute)
    store = SimpleNamespace(journal=SimpleNamespace(lock=RLock()))
    claim = SimpleNamespace(inbound_message_id=1)
    calendar = dialogue.Calendar(store, claim, None, lambda: status != "superseded", deadline, [])
    preview = dict(kind="receipt", completed="book", saved=dict(id="preview"))
    calendar.pending = agenda_delivery.PreparedVisit(None, preview)
    row = dict(status="approved", final="OK", evidence={}, receipt_reported="book")
    db = SimpleNamespace(_db=SimpleNamespace(transaction=nullcontext))
    apply = Mock()
    agenda_delivery.reconcile(calendar, db, row, apply)
    assert row["status"] == status and row["final"] is None
    assert row["effects_denied"] and "receipt_reported" not in row
    assert row["evidence"]["agenda_proof"] == dict(kind="not_committed")
    assert calendar.pending is None and execute.call_count == int(status == "budget")
    apply.assert_called_once_with(store, db, 1, row)


@pytest.mark.parametrize("mode", ["off", "observe", "apply"])
@pytest.mark.parametrize("interactive,seconds", [(None, 10), (True, 25)])
def test_other_modes_keep_original_limits(tmp_path, monkeypatch, mode, interactive, seconds):
    pump = local_pump(tmp_path, monkeypatch, mode, interactive)
    claim = pump.store.claim_generation(_message("first"), now=NOW)
    assert claim.lease_expires_at == NOW + timedelta(seconds=30)
    assert pump.processing.responder._processing_total_seconds == seconds
