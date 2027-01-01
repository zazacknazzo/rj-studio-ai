"""Signed, synthetic identities. A local mailbox cannot be installed on a live domain."""

import secrets
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("jwt")
from fastapi import HTTPException
from tribel_lab import ADMIN, Web, google_fixture, isolated, platform_fixture, web_fixture  # noqa: F401

from rj_studio_ai.tribel import auth, provision
from rj_studio_ai.tribel.directory import Directory
from rj_studio_ai.tribel.http import MAX_BODY

pytestmark = isolated


def test_code_expiration_and_race(web):
    form = web.mail("  Exemplo@Aurora.test ")
    assert len(form["code"]) == 8
    with web.store.control() as db:
        challenge = db.execute("SELECT digest,proof FROM challenges").fetchone()
        assert challenge["proof"] != form["code"] and challenge["digest"] != form["challenge"]
    with ThreadPoolExecutor(2) as pool:
        status = list(
            pool.map(lambda _: web.client.post("/api/login/code", json=form).status_code, range(2))
        )
    assert sorted(status) == [200, 401]
    web.request("login/code", body=form, status=401)
    web.request("login/email", body={"email": "exemplo@aurora.test"}, status=429)
    wrong = web.mail("outra@aurora.test")
    for i in range(5):
        code = f"{(int(wrong['code']) + i + 1) % 10**8:08d}"
        web.request("login/code", body=wrong | {"code": code}, status=401)
    web.request("login/code", body=wrong, status=401)
    expired = web.mail("mais@aurora.test")
    with web.store.control() as db:
        db.execute("UPDATE challenges SET expires_at=now()")
        db.execute("UPDATE sessions SET expires_at=now()")
    web.request("login/code", body=expired, status=401)
    auth.prune(web.store)
    with web.store.control() as db:
        assert db.execute("SELECT count(*) n FROM challenges").fetchone()["n"] == 0
        assert db.execute("SELECT count(*) n FROM sessions").fetchone()["n"] == 0


def test_onboarding_grants_and_revocation(web):
    user = web.login("dona@empresa.test")
    data = dict(name="Negócio", vertical="beleza", operation=uuid4().hex)
    with ThreadPoolExecutor(2) as pool:
        first, again = list(pool.map(lambda _: web.request("account/signup", user, data), range(2)))
    assert first == again
    key = first["id"]
    web.request("account/signup", user, data | {"vertical": "clinica"}, 409)
    web.request("account/signup", user, data | {"operation": uuid4().hex}, 409)
    web.request("account/enter", user, {"company": key}, 403)
    assert provision.provision_one(web.store)
    owner = web.enter(user, key)
    web.request("account", user, status=401)
    assert web.request("context", owner)["role"] == "owner"
    web.request("account", owner, status=403)
    web.request("team", owner, dict(email="dona@empresa.test", role="agenda"), 403)
    grant = dict(email="equipe@empresa.test", role="manager")
    web.request("team", owner, grant | dict(role="owner"), 422)
    one = web.request("team", owner, grant)
    assert one["revision"] == 1
    other = web.login(grant["email"])
    web.request("account/enter", other, {"company": uuid4().hex}, 403)
    manager = web.enter(other, key)
    assert web.request("context", manager)["role"] == "manager"
    web.request("team", manager, grant, 403)
    web.request("team", owner, grant | dict(role="agenda"), 409)
    web.request("team", owner, grant | dict(role="agenda", revision=1))
    web.request("context", manager, status=401)
    with web.store.control() as db:
        db.execute("DELETE FROM rate_windows")
    desk = web.enter(web.login(grant["email"]), key)
    context = web.request("context", desk)
    assert context["modules"] == ["agenda"] and "plan" not in context
    web.request("team", desk, status=403)
    web.request("team", owner, grant | dict(enabled=False, revision=2))
    web.request("context", desk, status=403)
    web.request("team", owner, grant | dict(revision=3))
    web.request("context", desk, status=401)
    user = web.request("leave", owner, {})["token"]
    web.request("context", owner, status=401)
    assert web.request("account", user)["companies"][0]["id"] == key
    web.request("logout", user, {})
    web.request("account", user, status=401)


def test_two_memberships_and_scope_controls(web):
    a, owner = web.signup()
    b, agency = web.signup("outra@luz.test", "Luz", "agencia")
    grant = dict(email="pessoa@solar.test", role="agenda")
    web.request("team", agency, grant, 403)
    web.request("team", agency, grant | {"role": "manager"})
    web.request("team", owner, grant)
    user = web.login(grant["email"])
    account = web.request("account", user)
    assert {row["id"] for row in account["companies"]} == {a, b}
    desk = web.enter(user, a)
    assert web.request("context", desk)["modules"] == ["agenda"]
    web.request("account/enter", desk, {"company": b}, 403)
    web.request("account/tribel", desk, {"key": web.settings.admin_key.get_secret_value()}, 403)
    other_user = web.request("leave", desk, {})["token"]
    manager = web.enter(other_user, b)
    assert "agenda" not in web.request("context", manager)["modules"]
    web.request("context", desk, status=401)
    with web.store.control() as db:
        db.execute("UPDATE tenants SET state='suspended' WHERE id=%s", (b,))
    web.request("context", manager, status=403)
    assert web.request("context", owner)["company"] == "Solar"


def test_platform_key_cannot_read_company(web):
    wrong = web.login("outra@solar.test")
    web.request("account/tribel", wrong, {"key": web.settings.admin_key.get_secret_value()}, 403)
    admin = web.login(ADMIN)
    web.request("account/tribel", admin, {"key": secrets.token_urlsafe(32)}, 403)
    token = web.request(
        "account/tribel", admin, {"key": web.settings.admin_key.get_secret_value()}
    )["token"]
    web.request("context", token, status=403)
    web.request("team", token, status=403)
    web.request("account", admin, status=401)
    with Directory(web.store, web.settings).session(token, "tribel") as (_, user):
        assert user["email"] == ADMIN
    changed = Web(web.store)
    with (
        pytest.raises(HTTPException),
        Directory(web.store, changed.settings).session(token, "tribel"),
    ):
        pytest.fail()


def test_google_nonce_issuer_subject_and_domain(store):
    web, issue = google_fixture(store)
    user = issue(200)["token"]
    assert web.request("account", user)["email"] == "pessoa@studio.test"
    issue(200)
    issue(nonce=secrets.token_urlsafe(32))
    issue(hd=None)
    issue(hd="outra.test")
    issue(email_verified=False)
    issue(aud="other")
    issue(sub="456")
    issue(email="outra@studio.test")
    issue(200, email="fixture.tribel@gmail.com", sub="789", hd=None)


def test_no_public_secrets_and_origin(web):
    assert web.request("ready") == {"ready": True}
    assert web.client.get("/api/account?token=hidden").status_code == 403
    assert web.client.get("/api/login", headers={"Host": "errado.test"}).status_code == 403
    bad = web.client.post("/api/login/email", json={"email": "privado@solar.test", "role": "owner"})
    assert bad.status_code == 422 and "privado" not in bad.text
    assert (
        web.client.post(
            "/api/login/email",
            headers={"Origin": "https://outra.test"},
            json={"email": "no@solar.test"},
        ).status_code
        == 403
    )
    assert web.client.post("/api/login/email", json={"extra": "x" * MAX_BODY}).status_code == 413
    other = web.settings.model_copy(update={"origin": "https://app.example.com"})
    with pytest.raises(ValueError):
        auth.Login(web.store, other, deliver=web.codes.__setitem__)
    assert not web.codes


def test_registration_limit_disabled_actor_and_private_errors(store, monkeypatch, caplog):
    web = Web(store, max_companies=1)
    a = web.login("a@limite.test")
    b = web.login("b@limite.test")
    data = dict(name="Duas lojas", vertical="beleza", operation=uuid4().hex)

    def signup(token):
        return web.client.post(
            "/api/account/signup", headers={"Authorization": "Bearer " + token}, json=data
        ).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(signup, [a, b])) == [200, 409]
    assert not any(web.request("account", who)["verticals"] for who in (a, b))
    with store.control() as db:
        db.execute("UPDATE principals SET enabled=false")
    web.request("account", b, status=401)
    assert not provision.provision_one(store)

    def offline():
        raise RuntimeError("signing_private_marker")

    monkeypatch.setattr(store, "control", offline)
    failed = web.request("ready", status=503)
    assert "signing_private_marker" not in str(failed) + caplog.text
    assert "http.failure" in caplog.text


def test_delivery_failure_never_leaves_a_valid_challenge(store):
    from fastapi.testclient import TestClient
    from tribel_lab import WEB

    from rj_studio_ai.tribel.http import create_app

    def offline(email, code):
        raise OSError("smtp_response_private")

    app = create_app(store, Web(store).settings, deliver=offline)
    with TestClient(app, base_url=WEB, headers={"Origin": WEB}) as client:
        response = client.post("/api/login/email", json={"email": "falha@studio.test"})
        assert response.status_code == 503 and "smtp_response_private" not in response.text
        with store.control() as db:
            assert db.execute("SELECT count(*) n FROM challenges").fetchone()["n"] == 0


def test_admin_trust_requires_identity_and_separate_key(web):
    from rj_studio_ai.tribel.http import DEVICE

    user = web.login(ADMIN)
    key = web.settings.admin_key.get_secret_value()
    web.request("account/tribel", user, {"remember": True}, 403)
    assert not web.client.cookies.get(DEVICE)
    res = web.client.post(
        "/api/account/tribel",
        headers={"Authorization": "Bearer " + user},
        json={"key": key, "remember": True},
    )
    assert res.status_code == 200
    cookie = res.headers["set-cookie"].lower()
    assert all(
        x in cookie for x in ["secure", "httponly", "samesite=strict", "max-age=2592000", "path=/"]
    )
    device = web.client.cookies[DEVICE]
    assert device != key and key not in res.text and device not in res.text
    web.request("tribel/access", device, status=401)
    web.request("logout", res.json()["token"], {})
    outsider = web.login("other@studio.test")
    assert not web.request("account", outsider)["trusted"]
    web.request("account/tribel", outsider, {}, 403)
    with web.store.control() as db:
        principal = db.execute("SELECT id FROM principals WHERE email=%s", (ADMIN,)).fetchone()[
            "id"
        ]
        identity = auth.issue(db, web.store, principal)["token"]
        another = auth.issue(db, web.store, principal)["token"]
    assert web.request("account", identity)["trusted"]
    other = Web(web.store)
    other.client.cookies.set(DEVICE, device)
    assert not other.request("account", identity)["trusted"]
    web.request("account/tribel", identity, {"remember": True}, 403)
    active = web.request("account/tribel", identity, {})["token"]
    web.request("tribel/access", active)
    web.request("tribel/forget", another, {}, 403)
    web.request("tribel/forget", active, {})
    assert not web.client.cookies.get(DEVICE)
    web.client.cookies.set(DEVICE, device)
    web.request("account/tribel", another, {}, 403)
    assert not web.request("account", another)["trusted"]


def test_admin_device_expires_without_sliding(web):
    user = web.login(ADMIN)
    web.request(
        "account/tribel", user, dict(key=web.settings.admin_key.get_secret_value(), remember=True)
    )
    with web.store.control() as db:
        row = db.execute("""UPDATE sessions SET expires_at=now()-interval '1 second'
        WHERE admin_binding LIKE 'device:%' RETURNING principal""").fetchone()
        token = auth.issue(db, web.store, row["principal"])["token"]
    assert not web.request("account", token)["trusted"]
    web.request("account/tribel", token, {}, 403)
