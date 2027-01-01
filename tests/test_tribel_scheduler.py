"""One slow model must not monopolize the other business, even with shared source IDs."""

import json
import os
import threading

import httpx
import pytest

pytest.importorskip("psycopg")
from tribel_lab import (
    Model,
    check_business,
    flush,
    isolated,
    line_fixture,  # noqa: F401
    operating,
    permit,
    profile,
    staff,
    subscribe,
    switch,
)

from rj_studio_ai.tribel import dispatch, observe, scheduler

pytestmark = [isolated, pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")]


def test_parallel_and_fair_under_held_inference(line):
    with operating(line) as (one, owner, admin, lab, run):
        two, other = line.setup(idx=2)
        subscribe(line.web, admin, two)
        profile(line.web, other, name="Mia")
        staff(line.web, other)
        check_business(line.web, other)
        switch(line, other)
        permit(line, two, lab)
        first, second = Model(), Model()
        started, release = threading.Event(), threading.Event()

        def stalled(phase):
            if phase == "plan7":
                started.set()
                assert release.wait(10)

        first.callback = stalled
        first.say("Resposta 1")
        second.say("Resposta 2")
        second.say("Outra resposta 2")

        def router(request):
            frame = json.loads(json.loads(request.content)["input"])
            label = frame.get("context", frame)["company"]
            return {"Loja 1": first, "Loja 2": second}[label].http(request)

        engine = dispatch.Dispatcher(run, fixture=httpx.MockTransport(router))
        with scheduler.Scheduler(engine, 2) as clock:
            clock.step()
            assert clock.pending[two].result(10) == "activated"
            for key, msg in [(one, "Pergunta 1"), (two, "Pergunta 2")]:
                line.emit(key, msg, wamid="same", identity="same", event="same")
            line.emit(two, "Outro pedido 2", peer="+15550003002")
            flush(line, one)
            flush(line, two)
            try:
                clock.step()
                assert started.wait(8)
                assert clock.pending[two].result(10) == "accepted"
                assert not clock.pending[one].done()
                assert engine.process(one) == "busy"
                clock.pulse = 0
                assert clock.step() == {two: "accepted"}
                assert clock.pending[two].result(10) == "accepted"
                assert not clock.pending[one].done()
                with line.store.control() as db:
                    check = next(t for t in observe.snapshot(db) if t["component"] == "worker")
                    assert check["metrics"]["busy"] == 1
            finally:
                release.set()
            assert clock.pending[one].result(10) == "accepted"
            assert clock.step() == {one: "accepted", two: "accepted"}
            assert not clock.pending
        assert "Pergunta 1" not in str(second.seen) and "Pergunta 2" not in str(first.seen)
        assert [item["from"] for item in line.sent] == [
            line.keys[k]["number"] for k in (two, two, one)
        ]
        assert len(line.web.request("inbox", owner)) == 1
        assert len(line.web.request("inbox", other)) == 2
        assert all(not lab.runtime.command(k, "status")["pending"] for k in [one, two])


def test_lost_wake_recovery_and_remote_pause_without_new_traffic(line):
    with operating(line) as (key, user, admin, lab, run):
        model = Model()
        model.say()
        line.emit(key)
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        with pytest.raises(ValueError):
            scheduler.Scheduler(engine, workers=line.store.slots)
        with scheduler.Scheduler(engine, 1) as clock:
            clock.step()
            assert clock.pending[key].result(10) == "idle"
            with line.store.control() as db:
                assert db.execute("SELECT wake_at FROM channels").fetchone()["wake_at"]
                db.execute("""UPDATE channels SET wake_at=NULL,last_scan=now()-interval '1 min'""")
            flush(line, key)
            clock.step()
            assert clock.pending[key].result(10) == "accepted"
            assert len(line.sent) == 1
            state = lab.runtime.command(key, "status")
            lab.operator.command(key, "pause", epoch=state["epoch"])
            with line.store.control() as db:
                db.execute("""UPDATE channels SET last_scan=now()-interval '1 min',
                  last_verified=now()-interval '5 minutes'""")
            clock.step()
            assert clock.pending[key].result(10) == "paused"
            assert line.web.request("channel", user)["state"] == "paused"
            line.emit(key, "PARE")
            clock.step()
            assert clock.pending[key].result(10) == "held"
            with line.store.company(key) as db:
                assert db.execute("SELECT witnessed FROM whatsapp_stops").fetchone()[0]
            assert len(line.sent) == 1


def test_private_aggregates_separate_receipts_from_acceptance_and_mark_latency(line):
    with operating(line) as (key, user, admin, lab, run):
        model = Model()
        model.say()
        line.emit(key, "Mensagem sigilosa")
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        flush(line, key)
        assert engine.process(key) == "accepted"
        web = line.web.request
        data = web("reports", user)["service"]
        assert data["sample"] == data["incoming"] == data["accepted"] == 1
        assert data["delivered"] == data["read"] == data["failed"] == 0
        assert 0 <= data["median_ms"] == data["p95_ms"]
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        line.emit(key, "Outra mensagem")
        with line.store.company(key, write=True) as db:
            db.execute("""UPDATE whatsapp_entries SET seen_at=now()-interval '2 minutes'
                  WHERE state='queued'""")
        assert observe.scan_business(line.store, key)
        panel = web("tribel", admin)
        observed = panel["statistics"][0]["service"]
        assert observed["delivered"] == observed["read"] == 1
        assert observed["waiting"] == observed["late"] == 1
        assert any(i["code"] == "queue.delayed" for i in panel["incidents"])
        assert "Mensagem sigilosa" not in str(panel)
        assert "+15550003001" not in str(panel)
        switch(line, user, "pause")
        assert observe.scan_business(line.store, key)
        assert not any(
            i["code"] == "queue.delayed" and not i["resolved_at"]
            for i in web("tribel", admin)["incidents"]
        )
