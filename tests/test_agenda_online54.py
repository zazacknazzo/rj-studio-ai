"""Dedicated staff service. Only disposable PostgreSQL, reserved addresses and fake mail."""

import os
import secrets
import ssl
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
import test_agenda_team53 as team
from test_agenda_pg import MANAGER, appointment, get, post

from rj_studio_ai.livia_pg import app, memory, online_access

fresh = team.fresh
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
ORIGIN = "https://agenda.example.test"
ADMIN = "admin@agenda.test"
HEADERS = {"Origin": ORIGIN, "X-Forwarded-Proto": "https"}


def configuration():
    return online_access.Config(
        origin=ORIGIN,
        admin=ADMIN,
        company="Figueira",
        smtp_user="user",
        smtp_password=secrets.token_hex(),
        smtp_host="smtp.example.test",
        smtp_port=587,
        smtp_from="no-reply@agenda.test",
        mfa_key=secrets.token_hex(32),
    )


@contextmanager
def served(root, config, initialize=False):
    application = app.create_app(
        root, team=True, origin=ORIGIN, online=config, initialize=initialize
    )
    with TestClient(application, base_url=ORIGIN, headers=HEADERS) as c:
        yield c


def enrolled(c, email, code):
    assert len(code) == 8 and code.isdigit()
    form = dict(email=email, code=code)
    result = c.post("/api/login", json=form).json()
    assert set(result) == {"email", "company", "role", "token"}
    assert c.post("/api/login", json=form).status_code == 401
    ticket = result["token"]
    c.headers["Authorization"] = "Bearer " + ticket
    return ticket


@pytest.fixture
def mailbox(monkeypatch):
    inbox = {}

    def deliver(self, email, code, *, invitation):
        inbox[email] = (code, invitation)

    monkeypatch.setattr(online_access.Config, "send", deliver)
    return inbox


def start(c, mailbox):
    c.post("/api/login/code", json={"email": ADMIN}).raise_for_status()
    assert not mailbox[ADMIN][1]
    return enrolled(c, ADMIN, mailbox[ADMIN][0])


def test_private_site_tls_bound_replay_safe_and_restart(fresh, monkeypatch, mailbox):
    root, config = fresh("online"), configuration()
    with served(root, config, True) as c:
        assert not mailbox
        assert c.get("/health").status_code == 200
        assert not (root / "admin.txt").exists() and not (root / "mail").exists()
        assert c.get("/api/context").json() == dict(
            team=True,
            mode="team",
            online=True,
            recovery="mail",
            inbox=None,
            capture=False,
        )
        assert c.get("/api/context", headers={"Host": "other.test"}).status_code == 403
        assert c.get("/health", headers={"X-Forwarded-Proto": "http"}).status_code == 403
        assert c.get("/laboratorio.html").status_code == 404
        assert c.get("/api/agenda").status_code == 401
        assert (
            c.post(
                "/api/login/code", json={"email": ADMIN}, headers={"Origin": "https://other.test"}
            ).status_code
            == 403
        )
        assert c.post("/api/login/code", json={"email": "missing@agenda.test"}).json() == {
            "ok": True
        }
        assert not mailbox
        admin = start(c, mailbox)
        assert (
            c.post(
                "/api/admin/company", json=dict(name="Demo", limit=30, paused=True, summary=True)
            ).status_code
            == 403
        )
        result = c.get("/api/admin").json()
        assert result["online"] and not result["users"]
        (company,) = result["companies"]
        data = dict(company=company["key"], email=MANAGER, role="operator", active=True)
        assert (
            c.post("/api/admin/user", json=dict(data, password=secrets.token_hex())).status_code
            == 403
        )
        assert c.post("/api/admin/user", json=data).json() == dict(ok=True, invited=True)
        assert mailbox[MANAGER][1]
        appoint = dict(company=data["company"], email=MANAGER)
        assert c.post("/api/admin/manager", json=appoint).status_code == 403
        manager = enrolled(c, MANAGER, mailbox[MANAGER][0])
        c.headers["Authorization"] = "Bearer " + admin
        c.post("/api/admin/manager", json=appoint).raise_for_status()
        users = {}
        for email in (team.DESK, team.PRO):
            c.headers["Authorization"] = "Bearer " + admin
            c.post("/api/admin/user", json=dict(data, email=email)).raise_for_status()
            users[email] = enrolled(c, email, mailbox[email][0])
        c.headers["Authorization"] = "Bearer " + manager
        assert not get(c)["visits"]
        assert c.get("/api/admin").status_code == 403
        assert c.post("/api/automation", json=dict(paused=False, admission="x")).status_code in (
            403,
            422,
        )
        monkeypatch.setattr(team, "login", lambda *a: None)
        hair, _, day = team.setup(c, {MANAGER: None})
        (root / "FREEZE").touch()
        post(c, "visit", expected=423, day=day, **appointment(hair, 600))
        assert not get(c)["visits"]
        (root / "FREEZE").unlink()
        c.headers["Authorization"] = "Bearer " + users[team.DESK]
        operation = dict(day=day, key=uuid4().hex, **appointment(hair, 600))
        post(c, "visit", **operation)  # lose the response and retry after the restart
        (visit,) = get(c)["visits"]
        store = c.app.state.pumps[data["company"]].store
        customer = visit["customer"]
        with store._connect() as db:
            memory.seed(db, customer, "Prazo", "Vencida", days=1)
        witness = store.nonce
        (root / "FREEZE").touch()
        assert c.get("/api/state").is_success
        observed = c.get("/api/memory/" + customer)
        assert observed.is_success and "Vencida" not in observed.text
        assert store.nonce == witness
        with store._connect() as db:
            assert db.execute("SELECT 1 FROM care_memory WHERE value='Vencida'").fetchone()
        (root / "FREEZE").unlink()
        assert c.get("/api/memory/" + customer).is_success
        with store._connect() as db:
            assert not db.execute("SELECT 1 FROM care_memory WHERE value='Vencida'").fetchone()
        c.headers["Authorization"] = "Bearer " + users[team.PRO]
        assert not get(c)["visits"]
        assert c.get("/api/crm").status_code == 403
        c.headers["Authorization"] = "Bearer " + users[team.DESK]
        assert len(get(c)["visits"]) == 1
        assert c.get("/api/crm").status_code == 200
        c.headers["Authorization"] = "Bearer " + admin
        user = next(u for u in c.get("/api/admin").json()["users"] if u["email"] == MANAGER)
        assert user["verified"]
        change = dict(company=company["key"], email=team.DESK, previous=MANAGER)
        assert c.post("/api/admin/manager", json=change).status_code == 409
        c.post(
            "/api/admin/user", json=dict(data, revision=user["revision"], active=False)
        ).raise_for_status()
        assert (
            c.get("/api/agenda", headers={"Authorization": "Bearer " + manager}).status_code == 401
        )
        c.post("/api/admin/manager", json=change).raise_for_status()
        assert c.post("/api/admin/manager", json=change).status_code == 409
        assert c.get("/api/admin").json()["companies"][0]["manager"] == team.DESK
        c.app.state.accounts.revoke_factor(MANAGER)
        previous = next(u for u in c.get("/api/admin").json()["users"] if u["email"] == MANAGER)
        assert not previous["active"] and not previous["verified"]
    with pytest.raises(ValueError):
        app.create_app(root, team=True, capture=True)
    with served(root, config, True) as c:
        assert c.get("/api/me", headers={"Authorization": "Bearer " + admin}).status_code == 401
        assert c.get("/health").status_code == 200
    monkeypatch.setattr(app, "provision_db", lambda *a: pytest.fail("runtime used migration owner"))
    with served(root, config) as c:
        assert c.get("/health").status_code == 200
        (pump,) = c.app.state.pumps.values()
        assert pump.store.manual_only and not pump.store.local_capture
        c.post("/api/login/code", json=dict(email=team.DESK)).raise_for_status()
        enrolled(c, team.DESK, mailbox[team.DESK][0])
        post(c, "visit", **operation)
        assert len(get(c)["visits"]) == 1
        with pump.store._connect() as db:
            assert db.execute("SELECT count(*) FROM manager_history").fetchone()[0] == 2
        pump.store.close()
        assert c.get("/health").status_code == 503


def test_only_latest_code_can_start_a_session(fresh, mailbox, monkeypatch):
    with served(fresh("codes"), configuration(), True) as c:
        form = dict(email=ADMIN)
        assert c.post("/api/forgot", json=form).status_code == 405
        assert c.post("/api/reset", json=form).status_code == 405
        assert (
            c.post("/api/login", json=dict(form, password=secrets.token_hex())).status_code == 422
        )
        api = c.app.state.accounts
        with api._connect() as db:
            db.execute("UPDATE accounts SET last_step=1234, factor='legacy'")
        numbers = iter([123, 456, 789])
        monkeypatch.setattr(online_access.secrets, "randbelow", lambda n: next(numbers))
        for number in ["00000123", "00000456"]:
            assert c.post("/api/login/code", json=form).json() == {"ok": True}
            assert mailbox[ADMIN] == (number, False)
        assert c.post("/api/login", json=dict(form, code="00000123")).status_code == 401
        with api._connect() as db:
            assert (
                b"00000456"
                not in db.execute("SELECT reset_hash FROM accounts").fetchone()["reset_hash"]
            )

        def redeem(_):
            return c.post("/api/login", json=dict(form, code="00000456")).status_code

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(redeem, range(2))) == [200, 401]
        with api._connect() as db:
            assert db.execute(
                "SELECT last_step,factor,reset_hash FROM accounts"
            ).fetchone() == dict(last_step=1234, factor=b"legacy", reset_hash=None)
        c.post("/api/login/code", json=form).raise_for_status()
        with api._connect() as db:
            db.execute("UPDATE accounts SET reset_expires=now()-interval '1 second'")
        assert c.post("/api/login", json=dict(form, code=mailbox[ADMIN][0])).status_code == 401
        assert c.post("/api/login/code", json=form).status_code == 429


def test_wrong_guess_limit_and_smtp_failure(fresh, mailbox, monkeypatch):
    with served(fresh("attempts"), configuration(), True) as c:
        c.post("/api/login/code", json=dict(email=ADMIN)).raise_for_status()
        code = mailbox[ADMIN][0]
        wrong = str((int(code) + 1) % 100_000_000).zfill(8)
        for _ in range(5):
            assert c.post("/api/login", json=dict(email=ADMIN, code=wrong)).status_code == 401
        assert c.post("/api/login", json=dict(email=ADMIN, code=code)).status_code == 401
        start(c, mailbox)

        def failed(*args, **kwargs):
            raise OSError("smtp")

        monkeypatch.setattr(online_access.Config, "send", failed)
        assert c.post("/api/login/code", json={"email": ADMIN}).json() == {"ok": True}
        with c.app.state.accounts._connect() as db:
            assert db.execute("SELECT reset_hash FROM accounts").fetchone()["reset_hash"] is None
        c.app.state.accounts.revoke_factor(ADMIN)
        assert c.get("/api/me").status_code == 401


@pytest.mark.parametrize("port", [465, 587])
@pytest.mark.parametrize("invitation", [False, True])
def test_mail_auth_only_after_validated_tls(port, invitation, monkeypatch):
    config = configuration().model_copy(update={"smtp_port": port})
    calls = []

    @contextmanager
    def server(host, p, **kw):
        assert host == config.smtp_host and p == port

        def tls(context):
            assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
            calls.append("tls")

        if port == 465:
            tls(kw["context"])

        def send(message):
            assert message["To"] == ADMIN and ORIGIN in message.get_content()
            body = message.get_content()
            route = "convite" if invitation else "codigo"
            assert [line for line in body.splitlines() if ORIGIN in line] == [f"{ORIGIN}/#{route}"]
            assert ADMIN in body.splitlines() and body.splitlines().count(code) == 1
            assert ("Seu convite" in body) is invitation
            assert "senha" not in body and "autenticador" not in body
            assert "Já tenho um código" in body
            calls.append("send")

        yield SimpleNamespace(
            starttls=tls, login=lambda *a: calls.append("login"), send_message=send
        )

    monkeypatch.setattr(online_access.smtplib, "SMTP_SSL", server)
    monkeypatch.setattr(online_access.smtplib, "SMTP", server)
    code = secrets.token_urlsafe(24)
    config.send(ADMIN, code, invitation=invitation)
    assert calls == ["tls", "login", "send"]


def test_tls_smtp_round_trip_without_relay(tmp_path, monkeypatch):
    import socket
    from email import policy
    from email.parser import BytesParser

    from aiosmtpd.controller import Controller
    from aiosmtpd.smtp import AuthResult, LoginPassword

    cert, key = team.certificate(tmp_path)
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(cert, key)
    trusted = ssl.create_default_context(cafile=cert)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    config = configuration().model_copy(update={"smtp_host": "127.0.0.1", "smtp_port": port})
    messages = []

    class Sink:
        async def handle_DATA(self, server, session, envelope):
            assert session.ssl and session.authenticated
            assert envelope.rcpt_tos == [ADMIN]
            messages.append(BytesParser(policy=policy.default).parsebytes(envelope.content))
            return "250 OK"

    def authenticate(server, session, envelope, mechanism, credentials):
        assert session.ssl and isinstance(credentials, LoginPassword)
        valid = (
            credentials.login == config.smtp_user.get_secret_value().encode()
            and credentials.password == config.smtp_password.get_secret_value().encode()
        )
        return AuthResult(success=valid, handled=valid)

    smtp = Controller(
        Sink(),
        hostname="127.0.0.1",
        port=port,
        tls_context=server_context,
        require_starttls=True,
        auth_required=True,
        authenticator=authenticate,
    )
    smtp.start()
    try:
        code = secrets.token_urlsafe(24)
        with pytest.raises(ssl.SSLCertVerificationError):
            config.send(ADMIN, code, invitation=False)
        assert not messages
        monkeypatch.setattr(online_access.ssl, "create_default_context", lambda: trusted)
        config.send(ADMIN, code, invitation=True)
        assert len(messages) == 1 and code in messages[0].get_content()
    finally:
        smtp.stop()


def test_restart_invalidates_codes_but_preserves_rolling_mail_limit(fresh, mailbox):
    config = configuration().model_copy(update={"mail_limit": 2})
    root = fresh("quota")
    with served(root, config, True) as c:
        for email in [ADMIN, "unknown@agenda.test"]:
            unauthorized = dict(company="a" * 32, email=email, role="operator", active=True)
            assert c.post("/api/admin/user", json=unauthorized).status_code == 401
        for _ in range(2):
            c.post("/api/login/code", json={"email": ADMIN}).raise_for_status()
            pending = mailbox.pop(ADMIN)[0]
    with served(root, config) as c:
        assert c.post("/api/login", json=dict(email=ADMIN, code=pending)).status_code == 401
        assert c.post("/api/login/code", json={"email": ADMIN}).json() == {"ok": True}
        assert not mailbox
        with c.app.state.accounts._connect() as db:
            db.execute("UPDATE mail_attempts SET at=now()-interval '25 hours'")
        c.post("/api/login/code", json={"email": ADMIN}).raise_for_status()
        assert mailbox


def test_deferred_invitation_requires_admin_and_current_active_user(fresh, mailbox):
    with served(fresh("deferred"), configuration(), True) as c:
        start(c, mailbox)
        company = c.get("/api/admin").json()["companies"][0]["key"]
        body = dict(company=company, role="operator", active=False, email=MANAGER)
        c.post("/api/admin/user", json=body).raise_for_status()

        def request():
            user = c.get("/api/admin").json()["users"][0]
            return dict(email=user["email"], revision=user["revision"])

        assert c.post("/api/login/code", json=dict(email=MANAGER)).json() == {"ok": True}
        assert MANAGER not in mailbox
        old = request()
        url = "/api/admin/invitation"
        assert not c.post(url, json=old).json()["invited"]
        c.post(
            "/api/admin/user", json=dict(body, **{"revision": old["revision"], "active": True})
        ).raise_for_status()
        assert not c.post(url, json=old).json()["invited"]
        assert MANAGER not in mailbox
        current = request()
        c.post("/api/login/code", json=dict(email=MANAGER)).raise_for_status()
        pending = mailbox[MANAGER][0]
        c.post("/api/admin/user", json=dict(body, revision=current["revision"])).raise_for_status()
        assert c.post("/api/login", json=dict(email=MANAGER, code=pending)).status_code == 401
        c.post("/api/admin/user", json={**body, **request(), "active": True}).raise_for_status()
        current = request()
        assert c.post("/api/login", json=dict(email=MANAGER, code=pending)).status_code == 401
        assert c.post(url, json=current).json()["invited"]
        assert mailbox[MANAGER][1]
        enrolled(c, MANAGER, mailbox[MANAGER][0])
        assert c.post(url, json=current).status_code == 403
