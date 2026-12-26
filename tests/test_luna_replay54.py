"""A journal refresh between turns cannot invalidate a valid personal window."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

pytest.importorskip("psycopg")
from test_luna_channel52 import ask
from test_luna_owner54 import setup
from test_pg_pilot import salon as disposable

salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


def test_refresh_does_not_revoke_window(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch)
    store = lab.state.store
    journal = store.journal
    window = store.owner_window
    ask(lab, "Queria saber de manicure.", "Que dia seria bom?")
    assert store.active() and len(lab.sent) == 1
    entered, reading, resume = Event(), Event(), Event()
    original = journal._after_entry

    def suspend(entry):
        if not entered.is_set():
            # Pause the real replay under its own lock before owner_transfer.
            assert journal.owner_persona is None
            entered.set()
            assert resume.wait(10)
        return original(entry)

    def check():
        reading.set()
        return store.active()

    with monkeypatch.context() as patch, ThreadPoolExecutor(2) as pool:
        patch.setattr(journal, "_after_entry", suspend)
        replay = pool.submit(journal.refresh)
        try:
            assert entered.wait(5)
            active = pool.submit(check)
            assert reading.wait(5)
            # The old check terminates immediately on the temporary paused state.
            # A correct check blocks until the replay releases its lock.
            with pytest.raises(TimeoutError):
                active.result(0.3)
        finally:
            resume.set()
        replay.result(5)
        valid = active.result(5)
    assert journal.owner_persona == store.settings.owner_persona
    assert not journal.paused
    lab.state.continuity.tick()
    remote = store.witness.command("status")
    assert (valid, store.owner_window is window, journal.paused, remote["active"]) == (
        True,
        True,
        False,
        True,
    )
    ask(lab, "Prefiro sábado.", "De manhã ou de tarde?")
    assert len(lab.calls) == 4 and len(lab.sent) == 2
    lab.confirmation.unlink()
    lab.state.continuity.tick()
    assert journal.paused and not store.witness.command("status")["active"]
