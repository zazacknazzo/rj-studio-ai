"""Disposable V7 load exercise. ASGI, PostgreSQL, local workerd, synthetic HTTP."""

import json
import math
import os
import secrets
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from threading import Event
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from tribel_lab import (
    WEB,
    Line,
    Model,
    authority,
    check_business,
    offer,
    permit,
    platform,
    profile,
    staff,
    subscribe,
    switch,
    visit,
)

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import (
    activation,
    archive,
    archive_data,
    dispatch,
    observe,
    runtime,
    scheduler,
    supervisor,
)
from rj_studio_ai.tribel.ingress import create_hooks
from rj_studio_ai.tribel.storage import Storage
from rj_studio_ai.tribel.vault import Vault

pytestmark = pytest.mark.skipif(
    not all(
        os.environ.get(k) == "1"
        for k in ("LIVIA_PG_TEST", "LIVIA_WORKER_TEST", "LIVIA_CAPACITY_TEST")
    )
    or os.getenv("LIVIA_COMPOSE") != "0",
    reason="local disposable V7 capacity lab only",
)


def distribution(samples):
    values = sorted(samples)
    return dict(
        n=len(values),
        **{
            k: round(values[math.ceil(p * len(values)) - 1] * 1000, 1)
            for k, p in (("p50", 0.5), ("p95", 0.95), ("p99", 0.99), ("max", 1))
        },
    )


def meets_p95(samples, goal_ms):
    # Match percentile_disc with an unrounded strict target in milliseconds.
    assert samples and goal_ms > 0
    return sorted(samples)[(95 * len(samples) + 99) // 100 - 1] < goal_ms / 1000


def test_p95_uses_unrounded_durations():
    sample = [7.999999] * 23 + [8.0]
    assert distribution(sample)["p95"] == 8000
    assert meets_p95(sample, 8000)
    sample[0] = 8
    assert not meets_p95(sample, 8000)
    assert meets_p95([0.999999], 1000)
    assert not meets_p95([1], 1000)


def answer(company):
    return f"Olá! Você está falando com a {company}. Posso ajudar?"


def incoming(company):
    return f"Oi, aqui é a {company}?"


def predict(req):
    # Keep the real model client, parser and ledger. No paid API and no network.
    data = json.loads(req.content)
    prompt = json.loads(data["input"])
    context = prompt.get("context", prompt)
    name = context["company"]
    assert context["messages"] == [incoming(name)]
    stub = Model()
    if data["text"]["format"]["name"] == "plan7":
        stub.plan(speech=answer(name))
    else:
        assert prompt["proposed"] == answer(name)
        stub.review()
    if delay := int(os.getenv("TRIBEL_LAB_MODEL_MS", "0")):
        time.sleep(delay / 1000)
    return stub.http(req)


def register(line, count, admin):
    timings = []
    seats = {}
    for i in range(1, count + 1):
        start = time.monotonic()
        web = line.web
        # Each independent enterprise has its own login and source address.
        web.client = TestClient(
            web.app, base_url=WEB, headers={"Origin": WEB}, client=(f"192.0.2.{i}", 30000 + i)
        )
        key, user = line.setup(i)
        subscribe(web, admin, key)
        profile(web, user, price=12000 + i)
        professional = staff(web, user)
        assert check_business(web, user)["canReview"]
        seats[key] = (i, visit(user, web, professional, operation="a" * 32))
        timings.append(time.monotonic() - start)
        if i % 20 == 0:
            print("prepared", i, flush=True)
    if count == 100:
        extra = web.login("espera@loja.test")
        web.request(
            "account/signup",
            extra,
            dict(name="Em espera", vertical="beleza", operation=uuid4().hex),
            409,
        )
    return seats, distribution(timings)


def work(line, seats, run, workers, *, windows=None):
    web = line.web
    accepted = {}

    class Measured(dispatch.Dispatcher):
        def process(self, key, *, epoch=None):
            began = time.monotonic()
            result = super().process(key, epoch=epoch)
            if result == "accepted":
                assert key not in accepted
                accepted[key] = (began, time.monotonic())
            return result

    engine = Measured(run, fixture=httpx.MockTransport(predict))
    posted = {}
    replay = {}
    planned = {}
    started = {}
    first_hook = {}
    sent = {}
    seen = Counter()
    sample = {"booking": [], "receipt": [], "agenda": [], "hook": [], "duplicate": [], "inbox": []}

    per_model = int(os.getenv("TRIBEL_LAB_MODEL_MS", "0"))
    interval = int(os.getenv("TRIBEL_LAB_INTERVAL_MS", "0"))
    assert 0 <= per_model <= 3000 and 0 <= interval <= 1000

    def check(key):
        i, form = seats[key]
        planned[key] = start + (i - 1) * interval / 1000
        if interval:
            time.sleep(max(0, planned[key] - time.monotonic()))
        started[key] = time.monotonic()
        user = line.users[key]

        def request(label, path, body=None):
            t = time.monotonic()
            data = web.request(path, user, body)
            sample[label].append(time.monotonic() - t)
            return data

        saved = request("booking", "agenda", form)
        assert saved["result"] == request("receipt", "agenda", form)["result"]
        view = request("agenda", "agenda")
        assert len(view["visits"]) == 1 and view["visits"][0]["items"][0]["cents"] == 12000 + i
        posted[key] = time.monotonic()
        for label in ("hook", "duplicate"):
            t = time.monotonic()
            if label == "hook" and windows is not None:
                windows["pulse"].set()
            line.emit(
                key,
                incoming(f"Loja {i}"),
                wamid="same-wamid",
                identity="same-inbound",
                event="same-event",
            )
            if label == "hook":
                first_hook[key] = time.monotonic()
            sample[label].append(time.monotonic() - t)
        replay[key] = time.monotonic()

    start = time.monotonic()
    with scheduler.Scheduler(engine, workers) as pool, ThreadPoolExecutor(8) as clients:
        futures = [clients.submit(check, k) for k in seats]
        while len(sent) < len(seats):
            for entry in futures:
                if entry.done():
                    entry.result()
            for key, result in pool.step().items():
                seen[result] += 1
                assert result in {"accepted", "idle"}, (result, seen)
                if result == "accepted":
                    assert key not in sent
                    sent[key] = accepted[key][1]
            assert time.monotonic() - start < 180, (seen, len(posted))
            if len(sent) < len(seats):
                pool.wait()
        for entry in futures:
            entry.result()
        assert len(replay) == len(seats)
        drain = time.monotonic() - start
    if windows is not None:
        windows.update(
            admission=[(posted[k], first_hook[k]) for k in seats],
            dispatch=list(accepted.values()),
        )
    assert len(line.sent) == len(seats)
    expected = {line.keys[k]["number"]: answer(f"Loja {i}") for k, (i, _) in seats.items()}
    assert {row["from"]: row["text"]["body"] for row in line.sent} == expected
    assert all(row["to"] == "+15550003001" for row in line.sent)

    def check_inbox(key):
        start = time.monotonic()
        user = line.users[key]
        (thread,) = web.request("inbox", user)
        data = web.request("inbox/" + thread["id"], user)
        assert [row["state"] for row in data["messages"]] == ["answered", "accepted"]
        assert expected[line.keys[key]["number"]] in str(data["messages"])
        sample["inbox"].append(time.monotonic() - start)
        with line.store.company(key) as db:
            (durations,) = db.execute("""
                   SELECT extract(epoch FROM j.started_at-e.seen_at),
                          extract(epoch FROM j.accepted_at-j.started_at),
                          extract(epoch FROM j.accepted_at-e.seen_at)
                   FROM whatsapp_jobs j JOIN whatsapp_entries e ON j.leader=e.id
                   WHERE j.state='sent' AND j.source='assistant'""").fetchall()
            wait, execution, total = durations
            assert not db.execute("""SELECT 1 FROM whatsapp_entries
                     WHERE state IN ('queued','working','prepared','submitting','unknown')
                UNION ALL SELECT 1 FROM whatsapp_jobs WHERE state<>'sent'
                UNION ALL SELECT 1 FROM whatsapp_attempts WHERE settled_at IS NULL
                UNION ALL SELECT 1 FROM whatsapp_reviews WHERE closed_at IS NULL
                LIMIT 1""").fetchone()
            assert db.execute("SELECT count(*) FROM whatsapp_attempts").fetchone() == (3,)
            sample["accepted"].append(float(total))
            sample["queue"].append(float(wait))
            sample["handling"].append(float(execution))

    sample.update(queue=[], handling=[], accepted=[])
    with ThreadPoolExecutor(8) as clients:
        list(clients.map(check_inbox, seats))
    sample["turn"] = [sent[k] - posted[k] for k in seats]
    sample["start_lag"] = [started[k] - planned[k] for k in seats]
    sample["arrival_lag"] = [posted[k] - planned[k] for k in seats]
    sample["complete"] = [sent[k] - planned[k] for k in seats]
    peak = max(sum(a <= t < a + 1 for a in posted.values()) for t in posted.values())
    actual = max(first_hook.values()) - min(posted.values())
    peak_active = max(sum(posted[k] <= t < sent[k] for k in seats) for t in posted.values())
    goal = int(os.getenv("TRIBEL_LAB_SLO_MS", "0"))
    return dict(
        goal_ms=goal,
        goal_met=meets_p95(sample["accepted"], goal) if goal else None,
        workers=workers,
        clients=8,
        max_arrivals_per_second=peak,
        max_outstanding=peak_active,
        arrivals_per_second=round(len(seats) / actual, 3),
        interval_ms=interval,
        model_ms=per_model,
        milliseconds={k: distribution(s) for k, s in sample.items()},
        load_seconds=round(max(replay.values()) - start, 3),
        drain_seconds=round(drain, 3),
        outcomes=dict(seen),
    )


@contextmanager
def background(root, folder, report):
    """Overlap real edge checks and a local capture with the admission/dispatch load."""
    if os.getenv("TRIBEL_LAB_BACKGROUND") != "1":
        yield
        return
    from test_tribel_runtime import launched
    from tribel_lab import ADMIN, CLIENT

    settings = folder / "edge.json"
    hooks = folder / "hooks.json"
    feed = folder / "feed"
    feed.mkdir(mode=0o700)
    archive_data.durable(
        settings,
        json.dumps(
            dict(
                origin=WEB,
                admin=ADMIN,
                admin_key=secrets.token_urlsafe(32),
                google_client_id=CLIENT,
            )
        ).encode(),
    )
    archive_data.durable(hooks, json.dumps(dict(hook_origin="https://hooks.tribel.test")).encode())
    monitor = Storage(root, slots=4)
    registrar = Storage(root, slots=4)
    saved = Storage(root, slots=4)
    stop = Event()
    samples = []
    reserved = []
    pulse = Event()
    windows = {"pulse": pulse}
    sub = folder / "overlap"
    sub.mkdir(mode=0o700)

    def sensors(app, channel):
        with runtime.single(root), runtime.single(feed), monitor.reuse():
            while not stop.is_set():
                start = time.monotonic()
                pulse = supervisor.cycle(monitor, app.sockets, channel.sockets, None)
                supervisor.signals.publish(feed, "pulse.json", pulse)
                samples.append(time.monotonic() - start)
                stop.wait(max(2, supervisor.WINDOW - samples[-1]))

    def recorder(observer):
        with observer.control(snapshot=True) as db:
            result = db.execute("""SELECT count(*) FILTER(WHERE backend_type='client backend'
                       OR (backend_type IS NULL AND usesysid IS NOT NULL)) AS n
                 FROM pg_stat_activity""").fetchone()
        return result["n"]

    def connections():
        observer = Storage(root, slots=1)
        with observer.reuse():
            while not stop.is_set():
                pulse.clear()
                began = time.monotonic()
                observed = recorder(observer)
                reserved.append((began, time.monotonic(), observed))
                pulse.wait(0.5)

    def snapshot():
        return custody(sub, saved, copies=1, windows=windows)

    with (
        launched(monitor, "web", settings) as app,
        launched(monitor, "hooks", hooks) as channel,
        ThreadPoolExecutor(4) as tasks,
    ):
        runtime.prepare(registrar, stop, once=True)
        watch = tasks.submit(sensors, app, channel)
        counter = tasks.submit(connections)
        copy = tasks.submit(snapshot)
        provision = tasks.submit(runtime.prepare, registrar, stop)
        try:
            yield windows
        finally:
            stop.set()
        watch.result()
        counter.result()
        proof = copy.result()
        assert provision.result()["completed"] == 0
    assert samples and reserved and len(proof) == 1
    with monitor.control(snapshot=True) as db:
        assert not db.execute(
            "SELECT 1 FROM observed_minutes WHERE NOT web OR NOT hooks"
        ).fetchone()
        assert db.execute("SELECT 1 FROM observed_minutes").fetchone()
    windows.pop("pulse")
    report["overlap"] = dict(
        monitor_ms=distribution(samples),
        connection_samples=len(reserved),
        peak_sessions=max(n for _, _, n in reserved),
        **simultaneous(windows, reserved),
        snapshot=proof[0],
    )
    assert proof[0]["companies"] == report["companies"] and max(samples) < supervisor.WINDOW


def simultaneous(windows, samples):
    assert set(windows) == {"admission", "dispatch", "backup"}
    # Only actual intake and completed worker invocations count. Gaps, retries
    # and time spent waiting to collect futures are outside the intersection.
    lo, hi = windows["backup"]
    overlap = sorted(
        (max(lo, a, x), min(hi, b, y))
        for a, b in windows["admission"]
        for x, y in windows["dispatch"]
        if max(lo, a, x) < min(hi, b, y)
    )
    merged = []
    for a, b in overlap:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    shared = [
        count for begin, end, count in samples if any(a <= begin <= end < b for a, b in merged)
    ]
    assert shared, "No measured overlap between intake, dispatch and backup"
    return dict(
        shared_ms=round(sum(b - a for a, b in merged) * 1000, 1),
        shared_samples=len(shared),
        shared_peak=max(shared),
    )


def test_cold_repository_start_does_not_count_as_a_concurrent_capture():
    loading = dict(admission=[(1, 8)], dispatch=[(3, 12)])
    samples = [(2, 2.2, 50), (5, 5.1, 15), (9, 9.1, 32)]
    with pytest.raises(AssertionError):
        simultaneous(dict(**loading, backup=(13, 18)), samples)
    with pytest.raises(AssertionError):
        simultaneous(dict(**loading, backup=(6, 9)), samples)
    assert simultaneous(dict(**loading, backup=(4, 10)), samples) == dict(
        shared_ms=4000.0, shared_samples=1, shared_peak=15
    )


def test_gaps_and_partially_observed_queries_never_count_twice():
    sets = dict(admission=[(0, 4), (2, 5), (8, 11)], dispatch=[(1, 4), (3, 5), (9, 12)])
    samples = [(3, 3.1, 20), (4.9, 5.1, 21), (6, 6.2, 40), (10, 10.2, 17)]
    for key in ("admission", "dispatch"):
        with pytest.raises(AssertionError):
            simultaneous(sets | {key: [(1, 10)], "backup": (5, 8)}, samples)
    with pytest.raises(AssertionError):
        simultaneous(dict(**sets, backup=(1, 11)), samples[1:3])
    assert simultaneous(dict(**sets, backup=(2, 11)), samples) == dict(
        shared_ms=5000.0, shared_samples=2, shared_peak=20
    )


def measured_backup(store, vault, spool, windows):
    for attempt in range(4):
        start = time.monotonic()
        try:
            capture = archive.backup(store, vault, spool)
        except archive.Busy:
            if attempt == 3:
                raise
            time.sleep(0.1 * (attempt + 1))
        else:
            if windows is not None:
                windows["backup"] = (start, time.monotonic())
            return capture


def test_capture_retries_only_preflight_busy(monkeypatch):
    from unittest.mock import Mock

    backup = Mock(side_effect=[archive.Busy(), {"companies": 1}])
    monkeypatch.setattr(archive, "backup", backup)
    windows = {}
    assert measured_backup(None, None, None, windows) == {"companies": 1}
    assert "backup" in windows and backup.call_count == 2
    windows.clear()
    backup.side_effect = OSError
    with pytest.raises(OSError):
        measured_backup(None, None, None, windows)
    assert not windows and backup.call_count == 3
    backup.side_effect = archive.Busy
    with pytest.raises(archive.Busy):
        measured_backup(None, None, None, windows)
    assert not windows and backup.call_count == 7


def custody(tmp_path, store, *, copies=2, windows=None):
    spool = tmp_path / "spool"
    spool.mkdir(mode=0o700)
    phrase = tmp_path / "pass"
    archive_data.write(phrase, secrets.token_hex(32).encode())
    vault = Vault(repository=str(tmp_path / "repo"), password_file=str(phrase))
    vault._run("init", cwd=tmp_path)
    reports = []
    for _ in range(copies):
        capture = measured_backup(store, vault, spool, windows)
        reports.append({k: capture[k] for k in ("companies", "seconds", "bytes", "added_bytes")})
    return reports


def test_hundred_isolated(tmp_path):
    assert cluster.LOCAL["host"] == "127.0.0.1"
    count = int(os.environ.get("TRIBEL_LAB_COUNT", "100"))
    workers = int(os.environ.get("TRIBEL_LAB_WORKERS", "6"))
    assert 1 <= count <= 100 and 1 <= workers <= 16
    # Only the disposable exercise may exceed the released limit of ten
    # simultaneous companies. Reserve two slots for control and retirement.
    slots = max(runtime.SLOTS["worker"], workers + 2)
    result = {
        "companies": count,
        "processors": os.cpu_count(),
        "worker_slots": slots,
        "experimental": slots > runtime.SLOTS["worker"],
    }
    with platform(tmp_path, slots=8, samples=False) as store:
        hook_store = Storage(store.root, slots=6)
        worker_store = Storage(store.root, slots=slots)
        services = {"app": store, "hooks": hook_store, "worker": worker_store}
        line = Line(store, mail_per_day=500)
        line.hooks = TestClient(create_hooks(hook_store, line.web.settings), base_url=line.host)
        admin = line.web.admin()
        line.web.request("tribel/plan", admin, offer(cap_microbrl=100000))
        seats, result["setup_ms"] = register(line, count, admin)
        with (
            authority(store.instance, limit=10_000_000) as service,
            activation.Run(worker_store, service.runtime, client=line.client) as run,
            line.web.client,
            line.hooks,
        ):
            for k in seats:
                run.beat()
                switch(line, line.users[k])
                permit(line, k, service)
                assert run.activate(k)
            print("activated", count, flush=True)
            reuse = os.getenv("TRIBEL_LAB_SESSIONS", "1") == "1"
            with ExitStack() as stack:
                ledgers = {}
                for name, service_store in services.items():
                    if reuse:
                        for kind, ledger in stack.enter_context(service_store.reuse()).items():
                            ledgers[name + "-" + kind] = ledger
                result["setup_commands"] = service.count
                with background(store.root, tmp_path.resolve(), result) as windows:
                    result.update(work(line, seats, run, workers, windows=windows))
                result["connections"] = {
                    k: dict(created=v.created, reused=v.reused, peak=v.peak)
                    for k, v in ledgers.items()
                }
            assert all(not x.live for x in ledgers.values())
            result["load_commands"] = service.count - result["setup_commands"]
            for tenant in seats:
                witness = service.runtime.command(tenant, "status")
                assert (
                    witness["active"] and witness["pending"] is None and witness["committed"] == 360
                )
            result["verification_commands"] = (
                service.count - result["load_commands"] - result["setup_commands"]
            )
            run.beat()
            t = time.monotonic()
            assert not observe.monitor(store)  # No external custody.
            result["monitor_ms"] = round((time.monotonic() - t) * 1000, 1)
            t = time.monotonic()
            report = line.web.request("tribel", admin)
            result["dashboard_ms"] = round((time.monotonic() - t) * 1000, 1)
            assert len(report["usage"]) == count
            assert all(
                r["settled_microbrl"] == r["committed_microbrl"] == 360
                and r["calls"] == r["reservations"] == r["successes"] == 2
                and r["waiting"] == 0
                for r in report["usage"]
            )
            assert "Pessoa de exemplo" not in str(report) and "Oi, aqui é" not in str(report)
            with store.control() as db:
                assert db.execute("SELECT count(*) n FROM tenants").fetchone()["n"] == count
                stats = db.execute(
                    "SELECT metrics FROM heartbeat WHERE component='observer'"
                ).fetchone()["metrics"]
                assert stats["expected"] == stats["checked"] == count
                assert (
                    db.execute("SELECT count(*) n FROM channels WHERE state='active'").fetchone()[
                        "n"
                    ]
                    == count
                )
                incidents = [
                    r["code"]
                    for r in db.execute("""SELECT code FROM incidents
                          WHERE resolved_at IS NULL AND level='critical' ORDER BY code""")
                ]
                assert incidents == ["backup.unproven", "restore.unproven"]
                result["critical"] = incidents
                result["max_connections"] = stats["maximum"]
                result["postgres"] = db.info.server_version
            result["connection_peaks"] = {name: s.peak.copy() for name, s in services.items()}
        sizes = []
        for k in seats:
            with store.company(k) as db:
                sizes.append(
                    db.execute("SELECT pg_database_size(current_database())").fetchone()[0]
                )
        result["db_bytes"] = sum(sizes)
        result["db_max"] = max(sizes)
        if os.getenv("LIVIA_RESTORE_TEST") == "1":
            result["custody"] = custody(tmp_path.resolve(), store)
        print("CAPACITY", json.dumps(result, sort_keys=True), flush=True)
        if result["goal_ms"]:
            assert result["goal_met"]
