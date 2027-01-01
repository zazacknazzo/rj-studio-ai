"""A hot business shares the scheduler with 99 independent one-turn businesses."""

import json
import os
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import httpx
import pytest
from capacity_v7 import answer, distribution, incoming, meets_p95, predict, register
from fastapi.testclient import TestClient
from tribel_lab import Line, authority, offer, permit, platform, switch

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import activation, dispatch, observe, scheduler
from rj_studio_ai.tribel.ingress import create_hooks
from rj_studio_ai.tribel.storage import Storage

pytestmark = pytest.mark.skipif(
    not all(
        os.getenv(k) == "1" for k in ("LIVIA_PG_TEST", "LIVIA_WORKER_TEST", "LIVIA_CAPACITY_TEST")
    )
    or os.getenv("LIVIA_COMPOSE") != "0",
    reason="Fictional businesses only in the disposable local load exercise",
)


def send_positions(sent, hot):
    positions = []
    accepted = 0
    for item in sent:
        if item["from"] == hot:
            accepted += 1
        else:
            positions.append(accepted)
    return positions


def test_provider_order_is_independent_of_how_completed_futures_were_collected():
    from concurrent.futures import Future

    jobs = {"hot": Future(), "other": Future()}
    sent = []
    for who in ("other", "hot"):
        sent.append({"from": who})
        jobs[who].set_result("accepted")
    collected = [k for k, value in jobs.items() if value.result() == "accepted"]
    assert collected == ["hot", "other"]
    assert send_positions(sent, "hot") == [0]
    assert send_positions([*sent, *sent], "hot") == [0, 1]


def challenge(line, seats, run, service):
    hot, *others = seats
    burst = 24
    clients = len(others)
    interval = int(os.getenv("TRIBEL_LAB_INTERVAL_MS", "500"))
    assert 0 <= interval <= 1000 and 0 <= int(os.getenv("TRIBEL_LAB_MODEL_MS", "0")) <= 2000
    start = time.monotonic()
    mobile = [f"+15550003{i:03d}" for i in range(1, burst + 1)]
    for i, peer in enumerate(mobile):
        ref = f"initial-{i}"
        for _ in range(2):
            line.emit(hot, incoming("Loja 1"), peer=peer, identity=ref, wamid=ref, event=ref)
    began = Event()

    def predict_once(request):
        began.set()
        return predict(request)

    def add_others():
        assert began.wait(30)
        arrival = time.monotonic()
        for i, key in enumerate(others):
            time.sleep(max(0, arrival + i * interval / 1000 - time.monotonic()))
            line.emit(
                key,
                incoming(f"Loja {seats[key][0]}"),
                identity="initial-0",
                wamid="initial-0",
                event="initial-0",
            )

    accepted = Counter()
    early = None
    engine = dispatch.Dispatcher(run, fixture=httpx.MockTransport(predict_once))
    with scheduler.Scheduler(engine, 8) as pool, ThreadPoolExecutor(1) as client:
        task = client.submit(add_others)
        while sum(accepted.values()) < burst + clients:
            if task.done():
                task.result()
            for key, action in pool.step().items():
                assert action in ("accepted", "idle"), (action, sum(accepted.values()))
                if action == "accepted":
                    accepted[key] += 1
            if accepted[hot] >= 4 and early is None:
                assert observe.scan_business(line.store, hot)
                with line.store.control(snapshot=True) as db:
                    q = db.execute(
                        "SELECT service FROM statistics WHERE tenant=%s", (hot,)
                    ).fetchone()["service"]
                    early = dict(
                        threads=q["waiting_threads"],
                        oldest_ms=q["oldest_ms"],
                        accepted=q["sample"],
                        late=q["late"],
                        warned=bool(
                            db.execute(
                                "SELECT 1 FROM incidents WHERE tenant=%s AND code='queue.pressure' "
                                "AND level='warning' AND resolved_at IS NULL",
                                (hot,),
                            ).fetchone()
                        ),
                    )
                    assert early["warned"] == bool(q["pressure"] and not early["late"])
                    if os.getenv("TRIBEL_LAB_MODEL_MS") == "1500":
                        assert early["warned"] and early["accepted"] < 20 and not early["late"]
            assert time.monotonic() - start < 180
            if sum(accepted.values()) < burst + clients:
                pool.wait()
        task.result()
    assert accepted == Counter({key: burst if key == hot else 1 for key in seats})
    completed = send_positions(line.sent, line.keys[hot]["number"])
    assert len(completed) == clients and min(completed) < burst
    if clients == 99 and interval == 500 and os.getenv("TRIBEL_LAB_MODEL_MS") == "1500":
        assert max(completed) < burst
    assert len(line.sent) == burst + clients
    actual = [(r["from"], r["to"], r["text"]["body"]) for r in line.sent]
    assert [peer for sender, peer, text in actual if sender == line.keys[hot]["number"]] == mobile
    expected = {
        (line.keys[key]["number"], "+15550003001", answer(f"Loja {seats[key][0]}"))
        for key in others
    }
    expected.update((line.keys[hot]["number"], peer, answer("Loja 1")) for peer in mobile)
    assert set(actual) == expected
    result = dict(
        others=clients,
        burst=burst,
        workers=8,
        interval_ms=interval,
        model_ms=int(os.getenv("TRIBEL_LAB_MODEL_MS", "0")),
        before_last=sum(n < burst for n in completed),
        first_other_at_hot=completed[0],
        last_other_at_hot=completed[-1],
        early=early,
        elapsed_seconds=round(time.monotonic() - start, 3),
    )
    normal = []
    for key, n in accepted.items():
        status = service.runtime.command(key, "status")
        assert status["active"] and status["pending"] is None and status["committed"] == 360 * n
        with line.store.company(key) as db:
            rows = db.execute("""SELECT extract(epoch FROM j.accepted_at-e.seen_at)
             FROM whatsapp_jobs j
             JOIN whatsapp_entries e ON e.id=j.leader WHERE j.state='sent'""").fetchall()
            assert len(rows) == n and db.execute(
                "SELECT count(*) FROM whatsapp_entries"
            ).fetchone() == (2 * n,)
            assert not db.execute(
                "SELECT 1 FROM whatsapp_attempts WHERE settled_at IS NULL"
            ).fetchone()
            values = [float(row[0]) for row in rows]
            if key == hot:
                result["hot"] = distribution(values)
                result["hot"]["within_goal"] = meets_p95(values, 8000)
            else:
                normal.extend(values)
    result["normal"] = distribution(normal)
    assert observe.scan_business(line.store, hot)
    with line.store.control() as db:
        warning = db.execute(
            "SELECT 1 FROM incidents WHERE tenant=%s AND code='service.slow' "
            "AND resolved_at IS NULL",
            (hot,),
        ).fetchone()
        assert bool(warning) == (burst >= 20 and not result["hot"]["within_goal"])
        result["warning"] = bool(warning)
        assert not db.execute(
            "SELECT 1 FROM incidents WHERE tenant=%s AND code LIKE 'queue.%%' "
            "AND resolved_at IS NULL",
            (hot,),
        ).fetchone()
    return result


def test_heavy_sender(tmp_path):
    assert cluster.LOCAL["host"] == "127.0.0.1"
    count = int(os.getenv("TRIBEL_LAB_COUNT", "100"))
    assert 3 <= count <= 100
    with platform(tmp_path, slots=12, samples=False) as store:
        line = Line(store, mail_per_day=500)
        hook = Storage(store.root, slots=6)
        line.hooks = TestClient(create_hooks(hook, line.web.settings), base_url=line.host)
        admin = line.web.admin()
        line.web.request("tribel/plan", admin, offer(cap_microbrl=1_000_000))
        seats, _ = register(line, count, admin)
        with (
            authority(store.instance, limit=100_000_000) as service,
            activation.Run(store, service.runtime, client=line.client) as run,
            line.hooks,
            hook.reuse(),
            store.reuse(),
        ):
            for key in seats:
                run.beat()
                switch(line, line.users[key])
                permit(line, key, service, cap=1_000_000, sends=25, calls=50)
                assert run.activate(key)
            print("activated", count, flush=True)
            result = challenge(line, seats, run, service)
            print("FAIR", json.dumps(result, sort_keys=True), flush=True)
