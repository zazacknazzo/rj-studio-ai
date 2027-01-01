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


def test_backlog_counts_contacts_and_paginates_oldest_first_under_ties(line):
    with operating(line) as (key, user, admin, lab, run):
        web = line.web
        call = web.request
        _, other = line.setup(2)
        email = "agenda@solar.test"
        call("team", user, dict(email=email, role="agenda"))
        desk = web.enter(web.login(email), key)
        form = dict(mode="waiting", limit=1)
        call("inbox/search", desk, form, 403)
        call("reports", desk, status=403)
        line.emit(key, text="Primeira mensagem privada")
        line.emit(key, text="Complemento")
        line.emit(key, peer="+15550003002")
        with line.store.company(key, write=True) as db:
            db.execute("""UPDATE whatsapp_entries SET seen_at=now()-interval '12 seconds'
                  WHERE state='queued'""")
        second = call("inbox/search", user, form)["queue"]
        assert second["waiting"] == 3 and second["waiting_threads"] == 2 and not second["pressure"]
        line.emit(key, peer="+15550003003")
        expected = sorted(x["id"] for x in call("inbox", user) if "3003" not in x["name"])
        third = call("inbox/search", user, dict(mode="waiting", term="3003"))
        assert len(third["items"]) == 1
        expected.append(third["items"][0]["id"])
        assert len(expected) == 3
        more = None
        for i, item in enumerate(expected):
            page = call("inbox/search", user, form | dict(before=more))
            assert [row["id"] for row in page["items"]] == [item]
            if i < 2:
                assert page["items"][0]["wait_ms"] == page["queue"]["oldest_ms"] >= 12000
            more = page["more"]
            assert bool(more) == (i < 2)
            foreign = call("inbox/search", other, form | dict(before=more))
            assert not foreign["items"] and foreign["queue"] == dict(
                waiting=0, waiting_threads=0, late=0, oldest_ms=None, pressure=False
            )
        assert page["queue"]["waiting"] == 4 and page["queue"]["waiting_threads"] == 3
        assert page["queue"]["pressure"] and not page["queue"]["late"]
        assert observe.scan_business(line.store, key)

        def incidents():
            panel = call("tribel", admin)
            assert "Primeira mensagem privada" not in str(panel) and "+15550003001" not in str(
                panel
            )
            return {
                i["code"]: i["level"]
                for i in panel["incidents"]
                if i["code"].startswith("queue.") and not i["resolved_at"]
            }

        assert incidents() == {"queue.pressure": "warning"}
        with line.store.company(key, write=True) as db:
            db.execute("""UPDATE whatsapp_entries SET seen_at=now()-interval '61 seconds'
                  WHERE state='queued'""")
        assert observe.scan_business(line.store, key)
        assert incidents() == {"queue.delayed": "critical"}
        switch(line, user, "pause")
        with line.store.control() as db:
            db.execute(
                "UPDATE statistics SET observed_at=now()+interval '1 hour' WHERE tenant=%s", (key,)
            )
        assert observe.scan_business(line.store, key)
        assert incidents() == {"queue.delayed": "critical"}
        with line.store.control() as db:
            db.execute(
                "UPDATE statistics SET observed_at=now()-interval '1 hour' WHERE tenant=%s", (key,)
            )
        assert observe.scan_business(line.store, key)
        assert not incidents()
        assert not call("inbox/search", user, form)["items"]
        assert call("reports", user)["service"]["oldest_ms"] is None
        assert not line.sent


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
        assert data["by_class"] == {
            "information": {
                k: data[k] for k in ("sample", "under_eight_seconds", "median_ms", "p95_ms")
            }
        }
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        line.emit(key, "Outra mensagem")
        with line.store.company(key, write=True) as db:
            db.execute("""UPDATE whatsapp_entries SET seen_at=now()-interval '2 minutes'
                  WHERE state='queued'""")
        assert observe.scan_business(line.store, key)
        panel = web("tribel", admin)
        observed = panel["statistics"][0]["service"]
        assert observed["delivered"] == observed["read"] == 1
        assert observed["by_class"] == data["by_class"]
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


def test_older_snapshot_cannot_close_alerts_from_a_later_check(line, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor, wait

    with operating(line) as (key, _, admin, lab, run):
        captured = threading.Event()
        resume = threading.Event()
        totals = observe.totals

        def held(db):
            if not captured.is_set():
                captured.set()
                assert resume.wait(6)
            return totals(db)

        monkeypatch.setattr(observe, "totals", held)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(observe.scan_business, line.store, key)
            try:
                assert captured.wait(3)
                line.emit(key, "Ainda na fila")
                with line.store.company(key, write=True) as db:
                    db.execute("""UPDATE whatsapp_entries SET seen_at=now()-interval '2 minutes'
                    WHERE state='queued'""")
                second = pool.submit(observe.scan_business, line.store, key)
                wait([second], timeout=0.6)
            finally:
                resume.set()
            assert first.result(timeout=5) and second.result(timeout=5)
        panel = line.web.request("tribel", admin)
        assert panel["statistics"][0]["service"]["late"] == 1
        assert any(
            row["code"] == "queue.delayed" and not row["resolved_at"] for row in panel["incidents"]
        )


def test_health_snapshot_cannot_dismiss_a_newer_failure(line, monkeypatch):
    with operating(line) as (key, _, admin, lab, run):
        totals = observe.totals

        def fail_after_snapshot(db):
            with line.store.control() as live:
                observe.signal(live, "database.unavailable", tenant=key)
                observe.signal(live, "effect.unknown", tenant=key)
            return totals(db)

        def unresolved():
            return {
                r["code"]
                for r in line.web.request("tribel", admin)["incidents"]
                if not r["resolved_at"]
            }

        with monkeypatch.context() as m:
            m.setattr(observe, "totals", fail_after_snapshot)
            assert observe.scan_business(line.store, key)
        codes = {"database.unavailable", "effect.unknown"}
        assert unresolved() >= codes
        assert observe.scan_business(line.store, key)
        assert not (codes & unresolved())


def test_automatic_time_breakdown_uses_one_complete_cohort_including_the_burst(line, monkeypatch):
    from time import sleep

    from rj_studio_ai.providers.ycloud import YCloudAPI

    with operating(line) as (key, user, admin, lab, run):
        model = Model()
        model.say()
        model.callback = lambda phase: sleep(0.012)
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        authorize, settle, exchange = lab.runtime.consume, lab.runtime.settle, YCloudAPI._exchange

        def consume(*args, **kw):
            sleep(0.005)
            return authorize(*args, **kw)

        def confirm(*args, **kw):
            sleep(0.006)
            return settle(*args, **kw)

        def send(*args, **kw):
            sleep(0.017)
            return exchange(*args, **kw)

        call = line.web.request
        assert call("reports", user)["service"]["timing"]["sample"] == 0
        with monkeypatch.context() as patch:
            patch.setattr(lab.runtime, "consume", consume)
            patch.setattr(lab.runtime, "settle", confirm)
            patch.setattr(YCloudAPI, "_exchange", send)
            line.emit(key, "Mensagem privada de teste")
            line.emit(key, "Mais uma mensagem")
            flush(line, key)
            assert engine.process(key) == "accepted"
        data = call("reports", user)["service"]
        split = data["timing"]
        assert split["sample"] == data["sample"] == 1 and data["incoming"] == 2
        assert split["model_ms"] >= 24 and split["transport_ms"] >= 17
        assert split["authorization_ms"] >= 27
        assert split["mean_ms"] == data["median_ms"]
        fields = ["queue_ms", "authorization_ms", "model_ms", "transport_ms", "platform_ms"]
        assert all(split[k] >= 0 for k in fields)
        assert abs(sum(split[k] for k in fields) - split["mean_ms"]) <= 3
        assert observe.scan_business(line.store, key)
        panel = call("tribel", admin)
        assert panel["statistics"][0]["service"]["timing"] == split
        assert "Mensagem privada" not in str(panel)
        with line.store.company(key, write=True) as db:
            # A batch can begin before midnight and finish in the next month.
            db.execute("""UPDATE whatsapp_entries SET seen_at=(SELECT
                 (date_trunc('month',now() AT TIME ZONE zone) AT TIME ZONE zone)
                 -interval '30 seconds' FROM agenda_control)
                 WHERE id=(SELECT min(id) FROM whatsapp_entries WHERE actor='peer')""")
        next_month = call("reports", user)["service"]
        assert next_month["incoming"] == 1 and next_month["sample"] == 1
        assert next_month["timing"]["queue_ms"] >= 30000
        assert next_month["median_ms"] >= 30000
        with line.store.company(key, write=True) as db:
            db.execute("UPDATE whatsapp_attempts SET authorize_us=NULL WHERE phase='review'")
        missing = call("reports", user)["service"]
        assert missing["sample"] == 1 and missing["timing"]["sample"] == 0
        assert all(v is None for k, v in missing["timing"].items() if k != "sample")
        with line.store.company(key, write=True) as db:
            db.execute("UPDATE whatsapp_jobs SET reconciled_delivery=true")
        repaired = call("reports", user)["service"]
        assert repaired["sample"] == repaired["timing"]["sample"] == 0
        assert repaired["by_class"] == {}


def test_acceptance_precedes_recording_and_defines_the_outbound_month(line, monkeypatch):
    import time
    from datetime import UTC, datetime

    from rj_studio_ai.tribel import delivery

    with operating(line) as (key, user, _, lab, run):
        model = Model()
        model.say()
        engine = dispatch.Dispatcher(run, fixture=model.transport)
        began = []
        record = delivery.Submission.record

        def stalled(tx, outcome, external):
            assert outcome == "accepted"
            began.append(datetime.now(UTC))
            time.sleep(0.08)
            record(tx, outcome, external)

        with monkeypatch.context() as patch:
            patch.setattr(delivery.Submission, "record", stalled)
            line.emit(key)
            flush(line, key)
            assert engine.process(key) == "accepted"
        with line.store.company(key, write=True) as db:
            seen, done = db.execute("""SELECT e.seen_at,j.finished_at FROM whatsapp_jobs j
                     JOIN whatsapp_entries e ON e.id=j.leader""").fetchone()
            assert (done - began[0]).total_seconds() >= 0.075
            db.execute("""UPDATE whatsapp_entries SET seen_at=(SELECT
                    (date_trunc('month',now() AT TIME ZONE zone) AT TIME ZONE zone)
                    - interval '10 seconds' FROM agenda_control)
                    WHERE actor='assistant'""")
        request = line.web.request
        monthly = request("reports", user)["service"]
        assert monthly["median_ms"] <= 1 + round((began[0] - seen).total_seconds() * 1000)
        assert monthly["accepted"] == monthly["sample"] == monthly["timing"]["sample"] == 1
        with line.store.company(key) as db:
            (accepted,) = db.execute("SELECT accepted_at FROM whatsapp_jobs").fetchone()
        assert seen <= accepted <= began[0]
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        later = request("reports", user)["service"]
        assert later["read"] == later["accepted"] == 1
        assert later["timing"] == monthly["timing"]
        assert later["median_ms"] == monthly["median_ms"]
        with line.store.company(key, write=True) as db:
            db.execute("UPDATE whatsapp_jobs SET accepted_at=NULL")
        # Older accepted records and manual reconciliations do not have the clock.
        legacy = request("reports", user)["service"]
        assert legacy["sample"] == legacy["timing"]["sample"] == 0
        assert legacy["accepted"] == legacy["read"] == 1


def test_slow_warning_uses_exact_percentile_before_rounding(line):
    # The panel displays 8.000 s for both 7.999999 s and 8 s. Only the
    # second value misses the target. Keep the same month of provider receipt.
    with operating(line) as (key, user, admin, lab, run):
        model = Model()
        model.say()
        line.emit(key)
        flush(line, key)
        assert dispatch.Dispatcher(run, fixture=model.transport).process(key) == "accepted"
        with line.store.company(key, write=True) as db:
            db.execute("""WITH peers AS (
                INSERT INTO whatsapp_entries(thread,channel,actor,identity,happened_at,
                          body,epoch,state,seen_at)
                SELECT thread,channel,'peer','sample-'||n,now()-interval '8 seconds','Oi',
                          epoch,'answered',now()-interval '8 seconds'
                FROM whatsapp_entries CROSS JOIN generate_series(1,19) AS n
                WHERE actor='peer' RETURNING id,identity,thread,channel,epoch)
                INSERT INTO whatsapp_jobs(id,thread,revision,channel,epoch,leader,state,
                                          token,started_at,finished_at,accepted_at)
                SELECT identity,thread,1,channel,epoch,id,'sent',identity,
                       now()-interval '6 seconds',now(),now() FROM peers""")
            db.execute("""UPDATE whatsapp_entries e SET job=j.id,
                seen_at=j.accepted_at-interval '7999999 microseconds'
                FROM whatsapp_jobs j WHERE e.id=j.leader""")
            db.execute("""WITH replies AS (
                INSERT INTO whatsapp_entries(thread,channel,actor,identity,happened_at,
                          body,epoch,state,seen_at,job)
                SELECT thread,channel,'assistant',id,accepted_at,'Exemplo',epoch,'accepted',
                       accepted_at,id FROM whatsapp_jobs WHERE prepared IS NULL
                RETURNING id,job)
                UPDATE whatsapp_jobs j SET prepared=r.id FROM replies r WHERE j.id=r.job""")

        def check(misses):
            with line.store.company(key, write=True) as db:
                db.execute(
                    """UPDATE whatsapp_entries e SET
                    seen_at=j.accepted_at-interval '8 seconds'
                    FROM whatsapp_jobs j WHERE j.id=%s AND e.id=j.leader""",
                    (f"sample-{misses}",),
                )
            assert observe.scan_business(line.store, key)
            d = line.web.request("tribel", admin)
            s = d["statistics"][0]["service"]
            assert s["sample"] == s["accepted"] == 20
            assert s["under_eight_seconds"] == 20 - misses and s["p95_ms"] == 8000
            return any(x["code"] == "service.slow" and not x["resolved_at"] for x in d["incidents"])

        assert not check(1)
        assert check(2)
        data = line.web.request("reports", user)["service"]
        assert data["by_class"]["unclassified"]["sample"] == 19
        assert data["by_class"]["information"]["sample"] == 1
        assert data["by_class"]["unclassified"]["under_eight_seconds"] == 17
        assert data["by_class"]["unclassified"]["p95_ms"] == 8000
