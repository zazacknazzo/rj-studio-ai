"""No database or network. Delivery uses an in-process stand-in for SMTP."""

import json
import secrets
from threading import Event
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")

from rj_studio_ai.tribel import command, notice, runtime, settings, signals
from rj_studio_ai.tribel.storage import private

BASE = 1798760000


@pytest.fixture
def box(tmp_path, monkeypatch):
    sent = []

    def accept(self, email, subject, text):
        sent.append((email, subject, text))

    monkeypatch.setattr(settings.SMTP, "send", accept)
    feed = tmp_path / "in"
    state = tmp_path / "out"
    for folder in (feed, state):
        folder.mkdir(mode=0o700)
    plan = dict(
        installation=secrets.token_hex(32),
        mode="aggregate",
        recipient="operacao@time.test",
        smtp=dict(
            host="smtp.time.test",
            port=465,
            sender="notifica@time.test",
            username="private-fixture",
            password=secrets.token_hex(16),
        ),
    )
    cfg = tmp_path / "notice.json"
    command.export(cfg, plan)
    options = notice.Options.model_validate(plan)

    def pulse(t, critical=None, warning=None):
        reading = signals.Pulse(
            installation=options.installation, at=t, critical=critical or {}, warning=warning or {}
        )
        signals.publish(feed, "pulse.json", reading)

    def go(t, **kwargs):
        return notice.cycle(options, feed, state, t, **kwargs)["transport"]

    return SimpleNamespace(**locals())


def test_rollup_never_forwards_fields_or_repeats_and_clears_only_after_distinct_readings(box):
    b = box
    b.pulse(BASE)
    assert b.go(BASE) == "quiet" and not b.sent
    b.pulse(BASE, warning={"models": 2, "notifications": 1})
    assert b.go(BASE) == "accepted"
    assert b.sent[0][0] == "operacao@time.test" and "artificial · 2" in b.sent[0][2]
    assert b.go(BASE + 1) == "quiet"
    b.pulse(BASE + 5, {"conversation": 1})
    assert b.go(BASE + 5) == "deferred"
    assert b.go(BASE + 60) == "accepted" and len(b.sent) == 2
    b.pulse(BASE + 130, warning={"notifications": 1})
    assert b.go(BASE + 130) == "quiet"
    assert b.go(BASE + 160) == "quiet"
    b.pulse(BASE + 163)
    assert b.go(BASE + 163) == "accepted" and "normalizadas" in b.sent[-1][1]
    assert b.go(BASE + 200) == "quiet"
    assert b.options.installation not in str(b.sent)
    for item in (b.state / "book.json", b.state / "status.json"):
        raw = private(item)
        assert (
            b"@" not in raw
            and b"private-fixture" not in raw
            and b.options.smtp.password.get_secret_value().encode() not in raw
        )


@pytest.mark.parametrize("issue", ["absent", "foreign", "old", "future", "modified", "readable"])
def test_lost_or_invalid_feed_only_raises_anonymous_monitor_issue(box, issue):
    b = box
    t = BASE
    if issue == "absent":
        assert b.go(BASE) == "starting" and not b.sent
        t += 151
    else:
        b.pulse(t - 155 if issue == "old" else t + 1 if issue == "future" else t, {"models": 429})
        target = b.feed / "pulse.json"
        if issue == "foreign":
            target.write_text(target.read_text().replace(b.options.installation, "0" * 64))
        elif issue == "modified":
            target.write_text(target.read_text().replace("models", "private@not-allowed.test"))
        elif issue == "readable":
            target.chmod(0o644)
    assert b.go(t) == "accepted"
    address, subject, body = b.sent[0]
    assert "Monitor" in subject and "independente" in body
    assert "429" not in body and "@" not in body and "private" not in body
    assert len(b.sent) == 1 and b.go(t + 100) == "quiet"


def test_ambiguous_transport_persists_the_reservation_without_immediate_retry(
    box, monkeypatch, caplog
):
    b = box
    probe = secrets.token_hex()

    def offline(*_):
        raise TimeoutError(probe)

    with monkeypatch.context() as patch:
        patch.setattr(settings.SMTP, "send", offline)
        b.pulse(BASE, {"custody": 1})
        assert b.go(BASE) == "unconfirmed"
        assert probe not in caplog.text and probe not in (b.state / "book.json").read_text()
        assert not signals.read(b.state, signals.Status, b.options.installation, BASE).healthy
    b.pulse(BASE + 899, {"custody": 2})
    assert b.go(BASE + 899) == "quiet" and not b.sent
    assert b.go(BASE + 900) == "accepted"
    assert len(b.sent) == 1 and "recuperação · 2" in b.sent[0][2]
    assert signals.read(b.state, signals.Status, b.options.installation, BASE + 900).healthy
    with pytest.raises(ValueError):
        b.go(BASE + 890)


def test_crash_between_smtp_and_receipt_keeps_the_cooldown(box, monkeypatch):
    b = box
    b.pulse(BASE, {"system": 2})

    def lost(*args):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(settings.SMTP, "send", lost)
        with pytest.raises(KeyboardInterrupt):
            b.go(BASE)
    assert b.go(BASE + 99) == "quiet" and not b.sent
    assert not signals.read(b.state, signals.Status, b.options.installation, BASE + 99).healthy
    stale = b.options.model_copy(update={"recipient": "outra@time.test"})
    with pytest.raises(ValueError):
        notice.cycle(stale, b.feed, b.state, BASE + 120)
    assert not b.sent


def test_sliding_budget_reserves_two_slots_for_critical_events(box):
    b = box
    b.options.daily_limit = 4
    assert b.go(BASE, test=True) == "accepted"
    assert b.go(BASE + 60, test=True) == "accepted"
    assert b.go(BASE + 120, test=True) == "limited"
    b.pulse(BASE + 130, {"custody": 1})
    assert b.go(BASE + 130) == "accepted"
    b.pulse(BASE + 200, {"calendar": 1})
    assert b.go(BASE + 200) == "accepted"
    b.pulse(BASE + 270, {"system": 1})
    assert b.go(BASE + 270) == "limited"
    assert len(b.sent) == 4
    b.pulse(BASE + 86400, {"system": 1})
    assert b.go(BASE + 86400) == "accepted"
    assert len(b.sent) == 5


def test_cli_needs_explicit_config_cannot_mount_application_and_never_uses_postgres(
    box, monkeypatch
):
    b = box
    monkeypatch.setattr(command, "store_for", lambda _: pytest.fail("Emissor acessou banco"))
    cmd = [
        "--root",
        str(b.tmp_path / "empty"),
        "alerts",
        "--config",
        str(b.cfg),
        "--feed",
        str(b.feed),
        "--state",
        str(b.state),
        "--test",
    ]

    def execute():
        return command.execute(command.parser().parse_args(cmd))

    invalid = b.plan | dict(mode="forward")
    b.cfg.write_text(json.dumps(invalid))
    with pytest.raises(ValueError):
        execute()
    b.cfg.write_text(json.dumps(b.plan))
    (b.tmp_path / "empty").mkdir(mode=0o700)
    (b.tmp_path / "empty" / "key").touch(mode=0o600)
    with pytest.raises(ValueError):
        execute()
    cmd[1] = str(b.tmp_path / "no-access")
    with runtime.single(b.state), pytest.raises(BlockingIOError):
        execute()
    assert not b.sent
    assert execute() == dict(transport="accepted", healthy=True)
    assert len(b.sent) == 1 and "Teste" in b.sent[0][1]
    assert execute()["transport"] == "deferred"
    assert len(b.sent) == 1
    with pytest.raises(ValueError):
        notice.run(b.cfg, b.feed, b.feed, Event(), test=True)


@pytest.mark.parametrize("port", [465, 587, 2525])
def test_smtp_has_one_recipient_and_requires_tls_before_login(port, monkeypatch):
    seen = []

    class Local:
        def __init__(self, host, value, timeout, context=None):
            assert value == port and timeout == 8 and host == "smtp.time.test"
            self.tls = context is not None and context.check_hostname
            assert self.tls == (port == 465)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return None

        def starttls(self, context):
            assert port != 465 and context.check_hostname
            self.tls = True

        def login(self, user, secret):
            assert self.tls and user == "transport" and secret

        def send_message(self, message):
            assert (
                message.get_all("To") == ["operacao@time.test"]
                and not message.get_all("Cc")
                and not message.get_all("Bcc")
            )
            seen.append(str(message["Subject"]))
            return {}

    monkeypatch.setattr(settings.smtplib, "SMTP_SSL", Local)
    monkeypatch.setattr(settings.smtplib, "SMTP", Local)
    client = settings.SMTP(
        host="smtp.time.test",
        port=port,
        username="transport",
        password=secrets.token_hex(),
        sender="avisos@time.test",
    )
    client.deliver("operacao@time.test", "012345")
    client.send("operacao@time.test", *notice.message(None, BASE))
    assert len(seen) == 2 and "acesso" in seen[0] and "Teste" in seen[1]


def test_older_reading_cannot_clear_an_alert_and_initial_grace_never_restarts(box):
    b = box
    b.pulse(BASE, {"custody": 1})
    assert b.go(BASE) == "accepted"
    b.pulse(BASE - 1)
    assert b.go(BASE + 65) == "accepted" and "Monitor" in b.sent[-1][1]
    b.pulse(BASE + 90)
    assert b.go(BASE + 90) == "quiet"
    b.pulse(BASE + 130)
    assert b.go(BASE + 130) == "accepted"
    (b.feed / "pulse.json").unlink()
    assert b.go(BASE + 200) == "starting"
    assert b.go(BASE + 280) == "accepted" and "Monitor" in b.sent[-1][1]


@pytest.mark.parametrize("missing", [True, False])
def test_uncertain_attempt_does_not_mask_a_new_critical_group(box, monkeypatch, missing):
    b = box

    def offline(*args):
        raise TimeoutError

    with monkeypatch.context() as patch:
        patch.setattr(settings.SMTP, "send", offline)
        b.pulse(BASE, {} if missing else {"custody": 1}, warning={"models": 1})
        assert b.go(BASE) == "unconfirmed"
    if missing:
        (b.feed / "pulse.json").write_bytes(b"invalid")
    else:
        b.pulse(BASE + 3, {"calendar": 1})
    assert b.go(BASE + 3) == "deferred" and not b.sent
    assert b.go(BASE + 61) == "accepted" and len(b.sent) == 1
    assert ("Monitor" in b.sent[0][1]) == missing
    assert b.go(BASE + 122) == "quiet"


@pytest.mark.parametrize("transport", ["accepted", "unconfirmed", "deferred", "limited"])
def test_test_command_reports_failure_unless_smtp_accepted(transport, monkeypatch, capsys):
    monkeypatch.setattr(command, "execute", lambda _: dict(transport=transport, healthy=True))
    assert command.main(["alerts", "--config", "/none", "--test"]) == int(transport != "accepted")
    assert json.loads(capsys.readouterr().out)["transport"] == transport
