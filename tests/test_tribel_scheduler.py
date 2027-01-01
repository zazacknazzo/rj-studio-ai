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
            assert key not in clock.pending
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
            tickets = line.web.request("tribel", admin)["incidents"]
            assert next(i for i in tickets if i["code"] == "channel.policy")["occurrences"] == 1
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


@pytest.mark.parametrize("inspect", [True, False])
def test_stale_lease_does_not_cancel_new_request(line, inspect):
    with operating(line) as (key, user, admin, lab, run):
        line.emit(key)
        flush(line, key)
        row = scheduler.due(run, [], 1)[0]
        switch(line, user, "pause")
        switch(line, user, "request")
        engine = dispatch.Dispatcher(run, fixture=Model().transport)
        assert scheduler.serve(engine, dict(row, inspect=inspect)) == "obsolete"
        assert line.web.request("channel", user)["state"] == "requested"
        tickets = line.web.request("tribel", admin)["incidents"]
        assert not any(i["code"] in {"channel.policy", "channel.closed"} for i in tickets)
        assert not line.sent


def test_remote_retirement_remains_due_until_local_queue_held(line):
    from uuid import uuid4

    with operating(line) as (key, user, admin, lab, run):
        call = line.web.request
        line.emit(key)
        row = call("inbox", user)[0]
        ref = call(
            "inbox/control",
            user,
            dict(operation=uuid4().hex, thread=row["id"], resume=False, revision=row["revision"]),
        )
        call(
            "inbox/reply",
            user,
            dict(
                operation=uuid4().hex, thread=row["id"], body="Rascunho", revision=ref["revision"]
            ),
        )
        folder, _ = line.store.location(key)
        marker = folder / "initialized"
        marker.rename(folder / "offline")
        try:
            switch(line, user, "pause")
            assert run.flush_revocations() == 0
            assert not lab.runtime.command(key, "status")["active"]
        finally:
            (folder / "offline").rename(marker)
        assert run.flush_revocations() == 1
        assert not line.sent
        assert call("inbox/" + row["id"], user)["messages"][-1]["state"] == "held"
        switch(line, user, "request")


def test_heartbeat_and_other_line_during_network_sending(line, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from rj_studio_ai.tribel.delivery import YCloudAPI

    with operating(line) as (one, owner, admin, lab, run):
        two, other = line.setup(idx=2)
        subscribe(line.web, admin, two)
        profile(line.web, other)
        staff(line.web, other)
        check_business(line.web, other)
        switch(line, other)
        permit(line, two, lab)
        assert run.activate(two)
        model = Model()
        model.say()
        model.say()
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        signal, release = threading.Event(), threading.Event()
        original = YCloudAPI._exchange

        def block(api, method, *args, **kwargs):
            if method == "POST" and not signal.is_set():
                signal.set()
                assert release.wait(12)
            return original(api, method, *args, **kwargs)

        monkeypatch.setattr(YCloudAPI, "_exchange", block)
        for key in [one, two]:
            line.emit(key)
            flush(line, key)
        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(engine.process, one)
            try:
                assert signal.wait(8)
                pool.submit(run.beat).result(4)
                assert pool.submit(engine.process, two).result(5) == "accepted"
                assert not first.done()
            finally:
                release.set()
            assert first.result(5) == "accepted"
        assert len(line.sent) == 2


def test_incident_closed_only_after_subsequent_acceptance(line):
    from test_tribel_dispatch import incoming

    with operating(line) as (key, user, admin, lab, run):
        model = Model()
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        model.say()
        line.behavior = "rejected"
        assert incoming(line, key, engine, "Teste") == "paused"

        def ticket():
            return next(
                r
                for r in line.web.request("tribel", admin)["incidents"]
                if r["code"] == "delivery.rejected"
            )

        assert ticket()["occurrences"] == 1
        ref = ticket()["id"]
        run.flush_revocations()
        switch(line, user)
        permit(line, key, lab)
        assert run.activate(key)
        assert not ticket()["resolved_at"]
        line.behavior = "sent"
        model.say()
        line.emit(key, peer="+15550003003")
        flush(line, key)
        assert engine.process(key) == "accepted"
        assert ticket()["resolved_at"] and ticket()["id"] == ref


def test_one_wake_after_burst_stops_still_wake_immediately(line):
    with operating(line) as (key, user, _, _, run):

        def wake():
            with line.store.control() as db:
                return db.execute(
                    """SELECT wake_at,wake_at<=clock_timestamp() AS due
                       FROM channels WHERE tenant=%s""",
                    (key,),
                ).fetchone()

        line.emit(key, text="Uma mensagem")
        initial = wake()
        assert initial["wake_at"] and not initial["due"]
        line.emit(key, text="Outra")
        assert wake()["wake_at"] == initial["wake_at"]
        line.emit(key, text="PARE")
        assert wake()["due"]
        (row,) = scheduler.due(run, [], 1)
        assert row["tenant"] == key
        engine = dispatch.Dispatcher(run, fixture=Model().transport)
        assert scheduler.serve(engine, row) == "idle"
        assert line.web.request("inbox", user)[0]["mode"] == "stopped"
        with line.store.company(key) as db:
            assert db.execute("SELECT witnessed FROM whatsapp_stops").fetchone() == (True,)
        assert not line.sent


def test_supervision_keeps_its_slot_during_revocation(line, monkeypatch):
    with operating(line) as (_, _, _, _, run):
        engine = dispatch.Dispatcher(run, fixture=Model().transport)
        capacity = line.store.slots - 2
        with pytest.raises(ValueError):
            scheduler.Scheduler(engine, capacity + 1)
        ready = threading.Barrier(capacity + 2)
        release = threading.Event()

        def hold():
            with line.store.control():
                ready.wait(timeout=5)
                assert release.wait(5)

        monkeypatch.setattr(run, "flush_revocations", hold)
        with scheduler.Scheduler(engine, capacity) as clock:
            clock.step()
            for i in range(capacity):
                clock.pending[str(i)] = clock.pool.submit(hold)
            try:
                ready.wait(timeout=5)
                assert line.store.active["control"] == line.store.slots - 1
                clock.pulse = 0
                clock.step()
                assert clock.pulse > 0 and line.store.peak["control"] == line.store.slots
            finally:
                release.set()


def test_batch_quiet_time_starts_at_insert_after_waiting_for_the_writer(line):
    import time
    from concurrent.futures import ThreadPoolExecutor

    from rj_studio_ai.livia_pg import cluster

    with operating(line) as (key, user, _, _, run):
        line.emit(key, "Primeira")
        model = Model()
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        with ThreadPoolExecutor(1) as submits:
            with line.store.company(key, write=True) as db, cluster.owner() as owner:
                pid = db.info.backend_pid
                waiting = submits.submit(line.emit, key, "Segunda")
                for _ in range(100):
                    if owner.execute(
                        """SELECT 1 FROM pg_stat_activity
                         WHERE %s=ANY(pg_blocking_pids(pid))""",
                        (pid,),
                    ).fetchone():
                        break
                    time.sleep(0.02)
                else:
                    pytest.fail("Ingress did not reach the company lock")
                time.sleep(2.05)
            waiting.result(5)
        assert engine.process(key) == "idle"
        line.emit(key, "Terceira")
        assert engine.process(key) == "idle"
        model.say("Resposta única")
        flush(line, key)
        assert engine.process(key) == "accepted"
        assert len(line.sent) == 1
        assert json.loads(model.seen[0]["input"])["messages"] == ["Primeira", "Segunda", "Terceira"]
