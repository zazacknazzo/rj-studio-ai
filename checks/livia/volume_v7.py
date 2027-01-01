"""One synthetic salon at depth. No installation, network provider or generation."""

import gc
import json
import os
import statistics
import tracemalloc
from datetime import timedelta
from time import perf_counter

import pytest

pytest.importorskip("psycopg")
from test_tribel_simulation import scene, turn
from tribel_lab import check_business, isolated, web_fixture  # noqa: F401
from tribel_scale import catalogue, hire

from rj_studio_ai.tribel import assistant, cases, language

pytestmark = [
    isolated,
    pytest.mark.skipif(os.getenv("LIVIA_CAPACITY_TEST") != "1", reason="explicit volume lab only"),
]
DEPTH = 5000


def booking(v, *, days):
    (key,) = v.db.execute(
        "SELECT id FROM agenda_records WHERE kind='staff' ORDER BY seq LIMIT 1"
    ).fetchone()
    return assistant.Choice(
        action="book",
        name="Ana Exemplo",
        risk="routine",
        day=(cases.local(v).date() + timedelta(days=days)).isoformat(),
        items=[assistant.Part(staff=key, service="service-n-0", start=540)],
    )


def fill(web, owner):
    with scene(web, owner) as view:
        t = turn(view, web)
        v = assistant.automated(view)
        chosen = booking(v, days=2)
        proposal = assistant.plan(v, t, chosen, "demo")
        assert proposal.proposal
        result = assistant.accept(v, dict(t, pending=proposal.proposal), "demo", ["Sim"])
        assert result.effect and result.effect["kind"] == "book"
        own = assistant.person(v, t)
        assert own and own["name"] == "Ana Exemplo"
        # One old visit a day, same record shape as the confirmed synthetic visit.
        with view.db.cursor() as db:
            db.execute(
                """INSERT INTO agenda_records(kind,id,body)
                SELECT 'customers',test.id,source.body || jsonb_build_object(
                 'id',test.id,'conversation',NULL,'phone','110'||lpad(i::text,8,'0'),
                 'preferences',repeat('Texto privado de outra ficha. ',12),
                 'name','Outra Pessoa '||i::text)
                FROM agenda_records source CROSS JOIN (
                SELECT 'c'||lpad(i::text,31,'0') AS id,i FROM generate_series(1,%s) i) test
                WHERE source.kind='customers' AND source.id=%s""",
                (DEPTH, own["id"]),
            )
            assert db.rowcount == DEPTH
            db.execute(
                """INSERT INTO agenda_records(kind,id,body)
                SELECT 'visits',test.id,source.body || jsonb_build_object(
                'id',test.id, 'day',(%s::date-i)::text, 'status','done',
                'note','Texto privado de outra visita.', 'customer','c'||lpad(i::text,31,'0'))
                FROM agenda_records source CROSS JOIN (
                SELECT 'v'||lpad(i::text,31,'0') AS id,i FROM generate_series(1,%s) i) test
                WHERE source.kind='visits'""",
                (cases.local(v).date(), DEPTH),
            )
            assert db.rowcount == DEPTH
    return t


def timed(fn, *, n=5, heap=False):
    times = []
    for _ in range(n):
        start = perf_counter()
        fn()
        times.append(1000 * (perf_counter() - start))
    result = dict(median_ms=round(statistics.median(times), 2), max_ms=round(max(times), 2))
    if heap:
        gc.collect()
        tracemalloc.start()
        try:
            fn()
            result["peak_kib"] = tracemalloc.get_traced_memory()[1] // 1024
        finally:
            tracemalloc.stop()
    return result


def test_salon_at_depth(web):
    _, owner = web.signup()
    hire(web, owner, catalogue(web, owner), 3)
    assert check_business(web, owner)["canReview"]
    t = fill(web, owner)
    out = dict(extra_customers=DEPTH, extra_visits=DEPTH)
    with scene(web, owner) as view:
        v = assistant.automated(view)
        next_visit = booking(v, days=3)
        price = assistant.Choice(action="price", risk="routine", service="service-n-0")

        def identity():
            assert assistant.person(v, t)["name"] == "Ana Exemplo"

        def scope():
            frame = language.snapshot(v, t, ["Quanto custa o corte?"], [])
            assert len(frame.visits) == 1 and len(frame.workers) == 3 and len(frame.services) == 150
            assert "Texto privado" not in language.planning(frame)["input"]
            assert "Outra Pessoa" not in language.planning(frame)["input"]

        def quote():
            assert "85,00" in assistant.plan(v, t, price, "demo").body

        def propose():
            result = assistant.plan(v, t, next_visit, "demo")
            assert result.proposal and "85,00" in result.body

        for key, f in (
            ("identity", identity),
            ("context", scope),
            ("price", quote),
            ("availability", propose),
        ):
            out[key] = timed(f, heap=key in ("context", "availability"))
            print("VOLUME", key, out[key], flush=True)

    for path in ("crm", "agenda"):

        def read(endpoint=path):
            payload = web.request(endpoint, owner)
            assert len(payload["customers"]) == DEPTH + 1
            if endpoint == "agenda":
                assert len(payload["visits"]) == DEPTH + 1

        out[path] = timed(read, n=3)
        print("VOLUME", path, out[path], flush=True)
    headers = {"Authorization": "Bearer " + owner, "X-Tribel-Clock": "header"}
    response = web.client.get("/api/agenda", headers=headers)
    assert response.status_code == 200 and "now" not in response.json()
    assert 0 <= int(response.headers["X-Tribel-Minute"]) < 1440
    out["calendar_bytes"] = len(response.content)
    headers["If-None-Match"] = response.headers["etag"]
    polls = []

    def poll():
        result = web.client.get("/api/agenda", headers=headers)
        polls.append(result.status_code)
        assert result.status_code in (200, 304)
        assert 0 <= int(result.headers["X-Tribel-Minute"]) < 1440
        headers["If-None-Match"] = result.headers["etag"]
        if result.status_code == 304:
            assert not result.content

    out["poll"] = timed(poll)
    assert polls.count(304) >= 4
    print("RESULT", json.dumps(out, sort_keys=True), flush=True)
