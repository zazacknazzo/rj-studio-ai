"""End-to-end, offline multi-company booking with competing reservations and refusals."""

import json
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import date

import httpx
import pytest
from capacity_v7 import distribution, register
from capacity_v7 import pytestmark as pytestmark
from fastapi.testclient import TestClient
from tribel_lab import WEB, Line, Model, authority, offer, permit, platform, switch

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import activation, dispatch, metrics, observe, runtime, scheduler
from rj_studio_ai.tribel.ingress import create_hooks
from rj_studio_ai.tribel.storage import Storage


def outcome(i):
    return {0: "stopped", 9: "review"}.get(i % 10, "accepted")


def question(i):
    return f"Sou Lua Monte. Posso marcar uma avaliação na Loja {i} amanhã às 9h com a Lia?"


def price(i):
    return f"R$ {(12000 + i) // 100},{i % 100:02d}"


def answer(i, proposal):
    details = f"Loja {i} · avaliação com Lia amanhã às 09:00 por {price(i)}"
    return (
        f"Lua, posso confirmar? {details}"
        if proposal
        else f"Lua, sua visita foi confirmada! {details}"
    )


def competing(i):
    # Alternate a reservation already made with one made mid-confirmation.
    return i % 20 == 9


def reserve(line, key, form, reception):
    user = reception[key]
    result = line.web.request("agenda", user, form)["result"]
    assert line.web.request("agenda", user, form)["result"] == result
    return result["id"]


def model(seats, delay, conflict):
    # Only the two HTTP adapters are synthetic. Check the business facts in the
    # actual prompts, including the writer and the independent reader.
    days = {f"Loja {i}": (key, i, form) for key, (i, form) in seats.items()}

    def predict(req):
        data = json.loads(req.content)
        p = json.loads(data["input"])
        context = p.get("context", p)
        key, i, form = days[context["company"]]
        day = form["day"]
        first = context["messages"] == [question(i)]
        assert first or (
            context["messages"] == ["Sim"] and (outcome(i) == "accepted" or competing(i))
        )
        stage = data["text"]["format"]["name"]
        stub = Model()
        if stage == "plan7":
            assert first
            stub.plan(
                "book", name="Lua Monte", day=day, items=[dict(staff="p1", service="s1", start=540)]
            )
        else:
            assert p["command"] == ("book" if first else "confirmation")
            proof = p["tool"]
            assert proof["proposal"] is first
            assert proof["effect"] == (None if first else "book")
            facts = proof["facts"]
            assert price(i) in facts and "09:00" in facts and "Avaliação com Lia" in facts
            assert date.fromisoformat(day).strftime("%d/%m/%Y") in facts
            words = answer(i, first)
            if stage == "write7":
                stub.write(words)
            else:
                assert stage == "review7" and p["proposed"] == words
                if not first and competing(i):
                    # The confirmation text is ready. Do not return the
                    # review until a separate reception request has committed.
                    conflict(key, form)
                stub.review()
        if delay:
            time.sleep(delay / 1000)
        return stub.http(req)

    return httpx.MockTransport(predict)


def operators(line, seats):
    web = line.web
    reception = {}
    for key, (i, _) in seats.items():
        if outcome(i) != "review":
            continue
        email = f"recepcao{i}@loja.test"
        web.client = TestClient(
            web.app, base_url=WEB, headers={"Origin": WEB}, client=(f"192.0.2.{i}", 41000 + i)
        )
        web.request("team", line.users[key], dict(email=email, role="agenda"))
        token = web.enter(web.login(email), key)
        assert web.request("agenda", token)["scheduleOnly"]
        web.request("inbox", token, status=403)
        web.request("crm", token, status=403)
        reception[key] = token
    return reception


def messages(line, key, i, form, first, reception):
    if first:
        body = question(i)
    else:
        with line.store.company(key) as db:
            ((receipt,),) = db.execute("""SELECT external_id FROM whatsapp_entries
                        WHERE actor='assistant' AND state='accepted'""").fetchall()
        assert receipt
        line.emit(key, kind="message.updated", identity=receipt, changes={"status": "read"})
        if outcome(i) == "review" and not competing(i):
            reserve(line, key, form, reception)
        body = "Não quero mais\nreceber mensagens.\nObrigada." if outcome(i) == "stopped" else "Sim"
    # Same participant, IDs, receipt keys and hour across independent databases.
    phase = "request" if first else "reply"
    started = time.monotonic()
    for _ in range(2):
        line.emit(key, body, wamid=f"wamid-{phase}", identity=f"in-{phase}", event=f"event-{phase}")
    return started


def traffic(engine, line, seats, workers, interval, reception, *, first):
    required = {k: ("accepted" if first else outcome(i)) for k, (i, _) in seats.items()}
    expected = {k: v for k, v in required.items() if v != "stopped"}
    blocked = set(required) - set(expected)
    received = {}
    sent = {}
    seen = Counter()
    lag = []

    def produce(key):
        i, form = seats[key]
        planned = start + (i - 1) * interval / 1000
        if interval:
            time.sleep(max(0, planned - time.monotonic()))
        received[key] = messages(line, key, i, form, first, reception)
        lag.append(received[key] - planned)

    start = time.monotonic()
    with scheduler.Scheduler(engine, workers) as pool, ThreadPoolExecutor(8) as clients:
        admissions = [clients.submit(produce, key) for key in seats]
        while True:
            for job in admissions:
                if job.done():
                    job.result()
            for k, value in pool.step().items():
                seen[value] += 1
                if value != "idle":
                    assert k in expected and k not in sent and value == expected[k], (value, seen)
                    sent[k] = value
            if sent == expected and all(job.done() for job in admissions):
                for key in tuple(blocked):
                    with line.store.company(key) as db:
                        if db.execute("SELECT 1 FROM whatsapp_stops WHERE witnessed").fetchone():
                            blocked.remove(key)
                if not blocked:
                    break
            assert time.monotonic() - start < 260, (seen, len(received), len(blocked))
            pool.wait()
    assert len(received) == len(seats)
    return dict(
        seconds=round(time.monotonic() - start, 3),
        outcomes=dict(seen),
        peak_per_second=max(
            sum(a <= b < a + 1 for b in received.values()) for a in received.values()
        ),
        arrival_lag_ms=distribution(lag),
    )


def verify(line, key, seat, row, service, observed):
    i, form = seat
    result = outcome(i)
    success = result == "accepted"
    stopped = result == "stopped"
    visits = line.web.request("agenda", line.users[key])
    assert len(visits["visits"]) == len(visits["customers"]) == int(not stopped)
    if not stopped:
        visit = visits["visits"][0]
        customer = visits["customers"][0]
        assert visit["day"] == form["day"] and visit["customer"] == customer["id"]
        assert visit["origin"] == ("WhatsApp" if success else "Recepção")
        (item,) = visit["items"]
        (requested,) = form["items"]
        assert item["staff"] == requested["staff"] and item["service"] == requested["service"]
        assert item["cents"] == 12000 + i
        assert item["start"] == requested["start"] == visit["start"] == 540
        assert item["end"] == visit["end"] == 600 and not visit["fit"]
        if success:
            assert customer["phone"] == "+15550003001" and customer["name"] == "Lua Monte"
            assert visit["status"] == "confirmed"
        else:
            assert customer["name"] == form["customer"]["name"] and visit["status"] == "booked"
            assert not customer["conversation"]
            assert customer["phone"] == form["customer"]["phone"]
    with line.store.company(key) as db:
        ((thread, peer),) = db.execute("SELECT id,peer FROM whatsapp_threads").fetchall()
        assert peer == "+15550003001"
        effects = db.execute("""SELECT thread,effect->>'kind',effect->>'id'
            FROM whatsapp_jobs WHERE effect IS NOT NULL""").fetchall()
        if success:
            assert customer["conversation"] == thread
            assert effects == [(thread, "book", visit["id"])]
        else:
            assert not effects
        assert db.execute("SELECT mode,pending FROM whatsapp_threads").fetchall() == [
            ("auto" if success else "stopped" if stopped else "human", None)
        ]
        assert db.execute(
            "SELECT count(*) FROM whatsapp_entries WHERE actor='peer'"
        ).fetchone() == (2,)
        assert not db.execute("""SELECT 1 FROM whatsapp_entries
            WHERE state IN ('queued','working','prepared','submitting','unknown')
            UNION ALL SELECT 1 FROM whatsapp_jobs
            WHERE state IN ('working','prepared','submitting','unknown')
            UNION ALL SELECT 1 FROM whatsapp_attempts
            WHERE settled_at IS NULL LIMIT 1""").fetchone()
        assert db.execute("SELECT count(*) FROM whatsapp_attempts").fetchone() == (
            7 if success else 6 if competing(i) else 4,
        )
        report = metrics.service(db)
        assert observed == report
        assert report["incoming"] == 2 and report["read"] == 1
        assert {k: v["sample"] for k, v in report["by_class"].items()} == (
            {"request": 1, "decision": 1} if success else {"request": 1}
        )
        assert (
            report["accepted"] == report["sample"] == report["timing"]["sample"] == 1 + int(success)
        )
        assert report["human"] == report["reviews"] == int(result == "review")
        assert not (report["uncertain"] or report["unsettled"] or report["waiting"])
        values = db.execute("""SELECT extract(epoch FROM j.accepted_at-e.seen_at),
                  extract(epoch FROM j.started_at-e.seen_at)
            FROM whatsapp_jobs j JOIN whatsapp_entries e ON j.leader=e.id
            WHERE j.state='sent' AND j.source='assistant' ORDER BY e.id""").fetchall()
        assert len(values) == 1 + int(success)
    witness = service.runtime.command(key, "status")
    calls = 5 if (success or competing(i)) else 3
    assert witness["active"] and witness["pending"] is None
    assert (
        witness["committed"] == row["settled_microbrl"] == row["committed_microbrl"] == 180 * calls
    )
    assert row["calls"] == row["successes"] == row["reservations"] == calls and not row["waiting"]
    return [(float(total), float(wait)) for total, wait in values]


def coverage(summary, seats):
    stats = summary["statistics"]
    snapshot = {v["tenant"]: v["service"] for v in stats}
    assert len(snapshot) == len(stats) and set(snapshot) == set(seats)
    (observer,) = [item["metrics"] for item in summary["health"] if item["component"] == "observer"]
    assert observer["expected"] == observer["checked"] == len(seats)
    assert not any(
        row["code"] in {"observer.incomplete", "database.unavailable"} and not row["resolved_at"]
        for row in summary["incidents"]
    )
    return snapshot


def missing_reading(line, seats, admin, patch):
    store = line.store
    company = store.company
    target = next(iter(seats))

    def disconnected(key, *, write=False):
        if key == target and not write:
            raise OSError("Synthetic reading failure")
        return company(key, write=write)

    with patch.context() as changed:
        changed.setattr(store, "company", disconnected)
        assert not observe.monitor(store)
    partial = line.web.request("tribel", admin)
    # Last good readings are retained. Counts alone cannot establish freshness.
    assert len(partial["statistics"]) == len(seats)
    errors = {v["code"] for v in partial["incidents"] if not v["resolved_at"]}
    assert {"database.unavailable", "observer.incomplete"} <= errors
    with pytest.raises(AssertionError):
        coverage(partial, seats)


def totals(numbers):
    latency, queue = zip(*numbers, strict=True)
    return dict(
        acceptance_ms=distribution(latency),
        queue_ms=distribution(queue),
        under_eight_seconds=sum(t < 8 for t in latency),
    )


def test_competing_and_duplicate_confirmations(tmp_path, monkeypatch):
    assert cluster.LOCAL["host"] == "127.0.0.1"
    count = int(os.getenv("TRIBEL_LAB_COUNT", "100"))
    workers = int(os.getenv("TRIBEL_LAB_WORKERS", "8"))
    delay = int(os.getenv("TRIBEL_LAB_MODEL_MS", "0"))
    interval = int(os.getenv("TRIBEL_LAB_INTERVAL_MS", "0"))
    assert 10 <= count <= 100 and count % 10 == 0
    assert 1 <= workers <= 10 and 0 <= delay <= 3000 and 0 <= interval <= 1000
    result = dict(companies=count, workers=workers, model_ms=delay, interval_ms=interval)
    with platform(tmp_path, slots=8, samples=False) as store:
        hooks = Storage(store.root, slots=6)
        worker = Storage(store.root, slots=runtime.SLOTS["worker"])
        line = Line(store, mail_per_day=500)
        line.hooks = TestClient(create_hooks(hooks, line.web.settings), base_url=line.host)
        admin = line.web.admin()
        line.web.request("tribel/plan", admin, offer(cap_microbrl=100000))
        seats, _ = register(line, count, admin)
        reception = operators(line, seats)
        with (
            authority(store.instance, limit=10_000_000) as service,
            activation.Run(worker, service.runtime, client=line.client) as run,
            line.web.client,
            line.hooks,
            ExitStack() as stack,
        ):
            for key in seats:
                run.beat()
                switch(line, line.users[key])
                permit(line, key, service)
                assert run.activate(key)
            print("activated", count, flush=True)
            for pool in store, hooks, worker:
                stack.enter_context(pool.reuse())
            competing_visits = {}
            desk = stack.enter_context(ThreadPoolExecutor(5))

            def conflict(key, form):
                with line.store.company(key) as db:
                    assert db.execute("""SELECT count(*) FROM whatsapp_jobs j
                        JOIN whatsapp_attempts a ON a.job=j.id
                        WHERE j.state='working' AND a.phase='review'
                        AND a.settled_at IS NULL""").fetchone() == (1,)
                assert key not in competing_visits
                competing_visits[key] = desk.submit(reserve, line, key, form, reception).result(
                    timeout=10
                )

            engine = dispatch.Dispatcher(run, fixture=model(seats, delay, conflict))
            for first, label in ((True, "offer"), (False, "confirmation")):
                mark = len(line.sent)
                result[label] = traffic(
                    engine, line, seats, workers, interval, reception, first=first
                )
                expected = {
                    line.keys[k]["number"]: answer(i, first)
                    for k, (i, _) in seats.items()
                    if first or outcome(i) == "accepted"
                }
                actual = line.sent[mark:]
                assert len(expected) == len(actual)
                assert {r["from"]: r["text"]["body"] for r in actual} == expected
                assert all(r["to"] == "+15550003001" for r in actual)
                if first:
                    for k in seats:
                        agenda = line.web.request("agenda", line.users[k])
                        assert not agenda["visits"] and not agenda["customers"]
                print(label, result[label], flush=True)
            run.beat()
            assert not observe.monitor(store)  # No off-site recovery in this lab.
            coverage(line.web.request("tribel", admin), seats)
            missing_reading(line, seats, admin, monkeypatch)
            run.beat()
            assert not observe.monitor(store)
            summary = line.web.request("tribel", admin)
            assert not any(
                p in str(summary) for p in ("Lua Monte", "Pessoa de exemplo", "+15550003001")
            )
            usage = {r["tenant"]: r for r in summary["usage"]}
            assert len(summary["usage"]) == len(usage) == count
            assert set(competing_visits) == {k for k, (i, _) in seats.items() if competing(i)}
            snapshots = coverage(summary, seats)
            durations = [
                verify(line, k, seat, usage[k], service, snapshots[k]) for k, seat in seats.items()
            ]
            for k, ref in competing_visits.items():
                assert line.web.request("agenda", line.users[k])["visits"][0]["id"] == ref
            result["offer"].update(totals([v[0] for v in durations]))
            result["confirmation"].update(totals([v[1] for v in durations if len(v) == 2]))
            result["totals"] = dict(
                contacts=count,
                duplicate_events=2 * count,
                during_confirmation=len(competing_visits),
                already_taken=len(reception) - len(competing_visits),
                accepted=len(line.sent),
                calls=sum(r["calls"] for r in usage.values()),
                **Counter(outcome(i) + "_contacts" for i, _ in seats.values()),
            )
            print("BOOKING", json.dumps(result), flush=True)
