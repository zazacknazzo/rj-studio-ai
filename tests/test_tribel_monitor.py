"""Real control and company databases, anonymous aggregate feed and local sockets only."""

import json
import secrets
import time
from datetime import date, datetime
from threading import Event

import pytest

pytest.importorskip("psycopg")
from test_tribel_runtime import invoke
from tribel_lab import (  # noqa: F401
    ADMIN,
    CLIENT,
    WEB,
    custody_reports,
    isolated,
    live_plan,
    offer,
    platform_fixture,
    subscribe,
    web_fixture,
)

from rj_studio_ai.tribel import billing, command, observe, runtime, signals, supervisor
from rj_studio_ai.tribel.archive_data import durable
from rj_studio_ai.tribel.storage import private

pytestmark = isolated


def work(tmp_path):
    feed = tmp_path / "signals"
    feed.mkdir(mode=0o700)
    return feed


def run(store, feed, *more):
    args = ("--root", store.root, "observe", "--once", "--feed", feed, *more)
    return command.execute(command.parser().parse_args(list(map(str, args))))


def test_cli_runs_the_scheduled_plan_once_prunes_credentials_and_reports_custody(
    web, tmp_path, monkeypatch
):
    clock = date(2026, 12, 31)
    monkeypatch.setattr(billing, "today", lambda _: clock)
    admin, key, _ = live_plan(web)
    store = web.store
    web.request("tribel/plan", admin, offer("segundo", monthly_cents=4321))
    subscribe(web, admin, key, 3, "plan", plan="segundo")
    with store.control() as db:
        observe.signal(db, "conteudo-nao-publicavel", tenant=key)
        db.execute("""INSERT INTO rate_windows(bucket,expires_at,uses)
             VALUES ('expired',now()-interval '1 day',1)""")
    feed = work(tmp_path)
    clock = date(2027, 2, 28)
    for _ in range(2):
        stats = run(store, feed)
        assert stats["critical"] >= 4
        assert (
            signals.read(feed, signals.Pulse, store.instance, int(time.time())).summary() == stats
        )
    data = web.request("tribel", admin)
    assert [(item["plan"], item["monthly_cents"]) for item in data["invoices"]] == [
        ("segundo", 4321),
        ("segundo", 4321),
        ("essencial", 12345),
    ]
    assert data["statistics"][0]["tenant"] == key
    open_codes = {x["code"] for x in data["incidents"] if not x["resolved_at"]}
    assert {
        "backup.unproven",
        "restore.unproven",
        "provision.offline",
        "edge.web",
        "edge.hooks",
        "alert.unconfirmed",
    } <= open_codes
    with store.control() as db:
        assert not db.execute("SELECT 1 FROM rate_windows WHERE bucket='expired'").fetchone()
    raw = private(feed / "pulse.json").decode()
    assert key not in raw and "conteudo" not in raw and "@" not in raw and "segundo" not in raw
    assert json.loads(raw)["critical"]["other"] == 1
    with pytest.raises(BlockingIOError), runtime.single(feed):
        run(store, feed)
    with pytest.raises(ValueError):
        run(store, store.root / "companies")


def test_complete_proofs_for_other_businesses_do_not_make_the_new_one_green(web):
    web.signup()
    with web.store.control() as db:
        custody_reports(web.store, db)
    assert observe.monitor(web.store)
    web.signup("nova@loja.test")
    assert not observe.monitor(web.store)
    with web.store.control() as db:
        gap = [
            r["metrics"].get("missing_companies")
            for r in observe.snapshot(db, web.store)
            if r["health"] == "degraded" and r["component"] in ("backup", "restore")
        ]
        assert gap == [1, 1]
        assert {
            x["code"] for x in db.execute("SELECT code FROM incidents WHERE resolved_at IS NULL")
        } == {"backup.incomplete", "restore.incomplete"}
        custody_reports(web.store, db)
    assert observe.monitor(web.store)


def test_each_minute_counts_once_and_preserves_gaps_and_failures_across_months(store):
    def local(month, day, hour, minute):
        return int(datetime(2026, month, day, hour, minute, tzinfo=supervisor.ZONE).timestamp())

    with store.control() as db:
        for instant, web, hooks in [
            (local(1, 1, 0, 0), True, True),
            (local(2, 28, 23, 59), True, False),
            (local(3, 1, 0, 1), False, True),
            (local(3, 1, 0, 1) + 1, True, True),
            (local(3, 1, 0, 5), True, True),
        ]:
            supervisor.readings(db, instant, web, hooks)
        rows = {r["component"]: r for r in observe.snapshot(db, store)}
        recent = rows["web"]["metrics"]
        previous = recent.pop("previous")
        periods = recent.pop("day")["hours"]
        assert len(periods) == 24 and periods[-1] == [3, 1] and periods[:-1] == [[0, 0]] * 23
        assert recent == dict(minutes=6, unobserved=4, failed=1, sampled=2, month="2026-03")
        assert previous == dict(
            minutes=40320, unobserved=40319, failed=0, sampled=1, month="2026-02"
        )
        assert rows["hooks"]["metrics"]["previous"]["failed"] == 1
        assert db.execute("SELECT count(*) n FROM observed_minutes").fetchone()["n"] == 3
        assert not db.execute("SELECT 1 FROM incidents WHERE resolved_at IS NULL").fetchone()
        db.execute("UPDATE heartbeat SET observed_at=now()-interval '3 min'")
        assert all(row["health"] == "stale" for row in observe.snapshot(db, store))


def test_database_failure_still_publishes_without_any_exception_detail(
    store, monkeypatch, tmp_path
):
    feed = work(tmp_path)
    canary = secrets.token_hex()

    def unavailable(*_):
        raise OSError(canary)

    monkeypatch.setattr(supervisor, "cycle", unavailable)
    with pytest.raises(OSError):
        run(store, feed)
    result = signals.read(feed, signals.Pulse, store.instance, int(time.time()))
    assert result.critical == {"system": 1} and canary.encode() not in private(feed / "pulse.json")
    with pytest.raises(ValueError):
        signals.read(feed, signals.Pulse, "0" * 64, result.at)
    for moment in (result.at + 151, result.at - 1):
        with pytest.raises(ValueError):
            signals.read(feed, signals.Pulse, store.instance, moment)


def test_fresh_executable_sees_real_sockets_and_reports_disappearance(store, tmp_path):
    from test_tribel_runtime import launched

    feed = work(tmp_path)
    web, hooks = tmp_path / "web", tmp_path / "hooks"
    durable(
        web,
        json.dumps(
            dict(
                origin=WEB,
                admin=ADMIN,
                admin_key=secrets.token_urlsafe(32),
                google_client_id=CLIENT,
            )
        ).encode(),
    )
    durable(hooks, json.dumps(dict(hook_origin="https://hooks.tribel.test")).encode())
    with launched(store, "web", web) as app, launched(store, "hooks", hooks) as channel:
        args = (
            "--root",
            store.root,
            "observe",
            "--once",
            "--feed",
            feed,
            "--web-sockets",
            app.sockets,
            "--hook-sockets",
            channel.sockets,
        )
        with store.control() as db:
            custody_reports(store, db)
        runtime.prepare(store, Event(), once=True)
        status = invoke(*args)
        assert status["critical"] == 0 and status["warning"] >= 1
        with store.control() as db:
            statuses = {r["component"]: r["health"] for r in observe.snapshot(db, store)}
            assert statuses["hooks"] == statuses["web"] == statuses["observer"] == "ok"
    assert invoke(*args)["critical"] >= 2
    data = signals.read(feed, signals.Pulse, store.instance, int(time.time()))
    assert data.critical["system"] == 2


def test_monitor_counts_sessions_of_other_roles_and_reserves_operator_capacity(store):
    from contextlib import ExitStack

    from rj_studio_ai.livia_pg import cluster

    with ExitStack() as stack:
        for _ in range(4):
            stack.enter_context(cluster.owner())
        with store.control() as db:
            maximum = db.execute("""SELECT current_setting('max_connections')::int-
                     current_setting('superuser_reserved_connections')::int-
                     current_setting('reserved_connections')::int AS n""").fetchone()["n"]
        observe.monitor(store)
        with store.control() as db:
            item = next(r for r in observe.snapshot(db, store) if r["component"] == "observer")
        assert item["metrics"]["maximum"] == maximum and item["metrics"]["sessions"] >= 5
