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
    platform,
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
        # Two unrelated installations may have healthy edges on the same host.
        with platform(tmp_path) as other:
            second = tmp_path / "other-feed"
            second.mkdir(mode=0o700)
            assert (
                invoke("--root", other.root, "probe", "web", "--sockets", app.sockets, status=1)[
                    "task"
                ]
                == "probe"
            )
            observed = invoke(
                "--root", other.root, "observe", "--once", "--feed", second, *args[-4:]
            )
            assert observed["critical"] >= 2
            with other.control() as db:
                ticks = db.execute("SELECT web,hooks FROM observed_minutes").fetchall()
                assert ticks == [{"web": False, "hooks": False}]
        # Even a socket with the wrong process in the expected path must fail.
        (app.sockets / "web.sock").rename(app.sockets / "hooks.sock")
        try:
            assert not supervisor.sample(store, app.sockets, "hooks")
        finally:
            (app.sockets / "hooks.sock").rename(app.sockets / "web.sock")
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


def test_reception_of_mailer_status_never_implies_confirmed_delivery(store, tmp_path, monkeypatch):
    from rj_studio_ai.tribel import notice, settings

    feed = work(tmp_path)
    folder = tmp_path / "receiver"
    folder.mkdir(mode=0o700)
    now = int(time.time())
    config = notice.Options(
        installation=store.instance,
        mode="aggregate",
        recipient="owner@studio.test",
        smtp=dict(
            sender="alertas@studio.test",
            host="smtp.studio.test",
            port=465,
            username="fixture",
            password=secrets.token_hex(),
        ),
    )
    sent = []
    monkeypatch.setattr(settings.SMTP, "send", lambda _, *args: sent.append(args))

    def check(t):
        with store.control() as db:
            supervisor.service_status(db, store, t, folder)
            status = next(r for r in observe.snapshot(db, store) if r["component"] == "alerts")
            codes = {
                r["code"]
                for r in db.execute("SELECT code FROM incidents WHERE resolved_at IS NULL")
            }
            return status, codes

    assert {"alert.offline", "alert.unconfirmed"} <= check(now)[1]
    assert notice.cycle(config, feed, folder, now, test=True) == dict(
        transport="accepted", healthy=True
    )
    status, codes = check(now)
    assert len(sent) == 1 and status["health"] == "ok"
    assert status["metrics"] == dict(configured=True, test_accepted=now, last_accepted=now)
    assert not {"alert.offline", "alert.unconfirmed"} & codes
    assert "alert.offline" in check(now + 151)[1]


def test_real_starttls_to_reserved_loopback_rejects_bad_certificate_then_delivers_summary(
    tmp_path, monkeypatch
):
    import socket
    import ssl
    from email import policy
    from email.parser import BytesParser

    from aiosmtpd.controller import Controller
    from aiosmtpd.smtp import AuthResult, LoginPassword
    from test_agenda_team53 import certificate

    from rj_studio_ai.tribel import notice, settings

    feed = work(tmp_path)
    state = tmp_path / "receiver"
    state.mkdir(mode=0o700)
    stamp = int(time.time())
    config = notice.Options(
        installation=secrets.token_hex(32),
        mode="aggregate",
        recipient="owner@studio.test",
        smtp=dict(
            host="smtp.tribel.test",
            port=587,
            username="operations",
            password=secrets.token_hex(),
            sender="signals@tribel.test",
        ),
    )
    cert, key = certificate(tmp_path)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    trusted = ssl.create_default_context(cafile=cert)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    config.smtp = config.smtp.model_copy(update={"host": "127.0.0.1", "port": port})
    messages = []

    class Sink:
        async def handle_DATA(self, server, session, envelope):
            assert session.ssl and session.authenticated and envelope.rcpt_tos == [config.recipient]
            messages.append(BytesParser(policy=policy.default).parsebytes(envelope.content))
            return "250 OK"

    def authenticate(server, session, envelope, mechanism, credentials):
        assert session.ssl and isinstance(credentials, LoginPassword)
        valid = (
            credentials.login == b"operations"
            and credentials.password == config.smtp.password.get_secret_value().encode()
        )
        return AuthResult(success=valid, handled=valid)

    smtp = Controller(
        Sink(),
        hostname="127.0.0.1",
        port=port,
        tls_context=context,
        require_starttls=True,
        auth_required=True,
        authenticator=authenticate,
    )
    smtp.start()
    try:
        assert notice.cycle(config, feed, state, stamp, test=True)["transport"] == "unconfirmed"
        assert not messages
        monkeypatch.setattr(settings.ssl, "create_default_context", lambda: trusted)
        assert notice.cycle(config, feed, state, stamp + 60, test=True)["transport"] == "accepted"
        packet = signals.Pulse(
            installation=config.installation,
            at=stamp + 121,
            critical={"registration": 2},
            warning={},
        )
        signals.publish(feed, "pulse.json", packet)
        assert notice.cycle(config, feed, state, stamp + 121)["transport"] == "accepted"
        assert len(messages) == 2 and "Teste" in str(messages[0]["Subject"])
        assert "Cadastro de empresas · 2" in messages[1].get_content()
        assert config.installation not in messages[1].get_content()
    finally:
        smtp.stop()


def test_observer_is_unique_across_feeds_and_rejects_another_home(store, tmp_path):
    feed = work(tmp_path)
    with runtime.single(store.root):
        assert (
            invoke("--root", store.root, "observe", "--feed", feed, "--once", status=1)["error"]
            == "BlockingIOError"
        )
        assert not list(feed.iterdir())
        with store.control() as db:
            assert not db.execute("SELECT 1 FROM observed_minutes").fetchone()
    with platform(tmp_path) as other:
        assert (
            invoke("--root", store.root, "observe", "--feed", other.root, "--once", status=1)[
                "error"
            ]
            == "ValueError"
        )
        assert not (other.root / "pulse.json").exists()
        from rj_studio_ai.tribel import archive

        with pytest.raises(ValueError):
            archive.backup(store, None, other.root)


def test_blocked_statistics_cannot_publish_a_successful_health_report(web, monkeypatch):
    from contextlib import contextmanager

    key, _ = web.signup()
    store = web.store
    with store.control() as db:
        custody_reports(store, db)
    assert observe.monitor(store)
    original = store.control

    @contextmanager
    def impatient(**kwargs):
        with original(**kwargs) as db:
            db.execute("SET LOCAL lock_timeout='100ms'")
            yield db

    def read():
        with original() as db:
            row = db.execute(
                "SELECT health, metrics FROM heartbeat WHERE component='observer'"
            ).fetchone()
            return (
                row["health"],
                row["metrics"]["checked"],
                row["metrics"]["expected"],
                signals.report(db, store.instance, int(time.time())).critical,
            )

    assert read() == ("ok", 1, 1, {})
    with original() as busy:
        busy.execute("SELECT 1 FROM statistics WHERE tenant=%s FOR UPDATE", (key,))
        monkeypatch.setattr(store, "control", impatient)
        assert not observe.monitor(store)
        assert read() == ("degraded", 0, 1, {"system": 1})
        assert not observe.monitor(store)
        assert read() == ("degraded", 0, 1, {"system": 1})
    assert observe.monitor(store)
    assert read() == ("ok", 1, 1, {})
