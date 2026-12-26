"""A journal refresh between turns cannot invalidate a valid personal window."""

import os
from concurrent.futures import ThreadPoolExecutor, wait
from threading import Event

import pytest

pytest.importorskip("psycopg")
from test_luna_channel52 import ask, vote
from test_luna_owner54 import setup
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as disposable

salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


@pytest.mark.parametrize("when", ["before_window", "before_installation"])
def test_refresh_does_not_revoke_window(salon, tmp_path, monkeypatch, when):
    from rj_studio_ai.livia_pg import recovery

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

    original_check = recovery.installation_matches

    def check_installation(channel):
        # A single critical section can finish before replay starts.
        reading.set()
        entered.wait(0.5)
        return original_check(channel)

    def check():
        reading.set()
        return store.active()

    with monkeypatch.context() as patch, ThreadPoolExecutor(2) as pool:
        patch.setattr(journal, "_after_entry", suspend)
        try:
            if when == "before_window":
                replay = pool.submit(journal.refresh)
                assert entered.wait(5)
                active = pool.submit(check)
                assert reading.wait(5)
            else:
                patch.setattr(recovery, "installation_matches", check_installation)
                active = pool.submit(store.active)
                assert reading.wait(5)
                replay = pool.submit(journal.refresh)
                assert entered.wait(5)
            # A protected reader can wait for replay instead of making a decision.
            wait([active], timeout=0.3)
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


def reading(reply):
    return "reading52", dict(
        refs=["customer"], events=[], message=reply, shown=[], groups=[], agenda=None
    )


@pytest.mark.parametrize("step", [1, 2])
def test_correction_in_flight(salon, tmp_path, monkeypatch, step):
    lab = setup(salon, tmp_path, monkeypatch)
    started, release_io = Event(), Event()
    infer = lab.model.infer

    def blocked(*args, **kwargs):
        if len(lab.calls) == step - 1:
            started.set()
            assert release_io.wait(10)
        return infer(*args, **kwargs)

    inquiry = "Quero saber de manicure"
    correction = "Perdão, pedicure"
    reply = "Quer fazer os pés para algum dia específico?"
    lab.answers = [reading("Quer fazer as mãos?"), vote()][:step]
    monkeypatch.setattr(lab.model, "infer", blocked)
    assert post(lab, A, "one", inquiry) == 204
    with ThreadPoolExecutor(2) as workers:
        work = workers.submit(drain, lab, 1)
        try:
            assert started.wait(10)
            assert workers.submit(post, lab, A, "interrupt", correction).result(5) == 204
        finally:
            release_io.set()
        work.result(15)
    assert len(lab.calls) == step and not lab.sent
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM crm_turns").fetchone() == (2,)
        assert db.execute(
            "SELECT count(*) FROM conversation_handoffs WHERE active=1"
        ).fetchone() == (0,)
    lab.answers = [reading(reply), vote()]
    drain(lab, 1)
    assert len(lab.calls) == step + 2
    assert lab.calls[step]["input"][1:] == [
        dict(role="user", content=text) for text in (inquiry, correction)
    ]
    assert [m["text"]["body"] for m in lab.sent] == [reply]
