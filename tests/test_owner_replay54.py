"""The personal approval must see one complete journal revision."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event, RLock
from types import SimpleNamespace

import pytest

from rj_studio_ai.livia_pg import owner_session


@pytest.mark.parametrize("final_pause", [True, False])
def test_read_during_replay(monkeypatch, final_pause):
    started, observed = Event(), Event()
    journal = SimpleNamespace(paused=False, lock=RLock())
    window = object()
    store = SimpleNamespace(
        settings=SimpleNamespace(owner_persona="private"), journal=journal, owner_window=window
    )

    def valid(channel, approval):
        observed.set()
        return approval is window and not channel.journal.paused

    def check():
        started.set()
        return owner_session.current(store)

    monkeypatch.setattr(owner_session, "_active", valid)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with journal.lock:
            journal.paused = True  # temporary base state before replay of signed entries
            result = pool.submit(check)
            assert started.wait(3)
            assert not observed.wait(0.15)
            journal.paused = final_pause
        assert result.result(timeout=3) is not final_pause
    journal.paused = False
    assert owner_session.current(store) is not final_pause
    assert store.owner_window is (None if final_pause else window)
