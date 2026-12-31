"""Local signed fixtures only. Never call the provider or send invites."""

import os
import secrets
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("jwt")
import jwt
import test_agenda_online54 as suite
from cryptography.hazmat.primitives.asymmetric import rsa
from test_agenda_online54 import configuration, served

isolated = suite.fresh

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
CLIENT = "123-example.apps.googleusercontent.com"
ADMIN = "fictional.test.owner@gmail.com"
ALIAS = ADMIN.replace("@", "+agenda@")


mailbox = suite.mailbox


def test_signed_identity_and_profile_selection(isolated, monkeypatch, mailbox):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        jwt.PyJWKClient, "get_signing_key", lambda self, kid: SimpleNamespace(key=key.public_key())
    )
    cfg = configuration().model_copy(update={"admin": ADMIN, "google_client_id": CLIENT})
    with served(isolated("gis"), cfg, True) as c:
        assert c.get("/api/context").json()["google"] is True
        assert "accounts.google.com" not in c.get("/").text
        assert c.get("/google.html").headers["content-security-policy"] == "frame-ancestors 'self'"
        api = c.app.state.accounts
        with api._connect() as db:
            db.execute(
                "INSERT INTO accounts(email,role,active,revision,password_hash,company) "
                "SELECT %s,'operator',true,%s,%s,key FROM companies",
                (ALIAS, uuid4().hex, api._hash(secrets.token_urlsafe(25))),
            )

        def credential(**overrides):
            start = c.post("/api/google/start", json={}).json()
            assert start["client"] == CLIENT
            now = int(time.time())
            claims = dict(
                iss="https://accounts.google.com",
                sub="123",
                aud=CLIENT,
                exp=now + 300,
                iat=now,
                nonce=start["nonce"],
                email=ADMIN,
                email_verified=True,
            )
            claims.update(overrides)
            return dict(
                credential=jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"}),
                nonce=start["nonce"],
            )

        def verify(**kwargs):
            return c.post("/api/google/verify", json=credential(**kwargs))

        for bad in [
            dict(iss="bad"),
            dict(aud="bad"),
            dict(azp="bad"),
            dict(email_verified=False),
            dict(email="uninvited@gmail.com"),
            dict(nonce="wrong"),
            dict(exp=1),
            dict(email="external@agenda.test"),
        ]:
            assert verify(**bad).status_code == 401
        good = credential()
        result = c.post("/api/google/verify", json=good).json()
        assert c.post("/api/google/verify", json=good).status_code == 401
        assert set(result["profiles"]) == {"admin", "agenda"} and "token" not in result

        def confirm(profile="agenda", **fields):
            return c.post(
                "/api/google/confirm", json=dict(proof=result["proof"], profile=profile, **fields)
            )

        c.post("/api/login/code", json=dict(email=ALIAS)).raise_for_status()
        session = confirm().json()
        assert set(session) == {"email", "company", "role", "token"}
        token = session["token"]
        assert (
            c.post("/api/login", json=dict(email=ALIAS, code=mailbox[ALIAS][0])).status_code == 401
        )
        assert (
            c.get("/api/me", headers={"Authorization": "Bearer " + token}).json()["email"] == ALIAS
        )
        assert confirm("admin").status_code == 401
        result = verify().json()
        assert confirm().json()["role"] == "operator"
        result = verify().json()
        with api._connect() as db:
            db.execute("UPDATE accounts SET active=false WHERE email=%s", (ALIAS,))
        assert confirm().status_code == 401
        assert verify().json()["profiles"] == ["admin"]
        with api._connect() as db:
            db.execute(
                "UPDATE accounts SET active=true,revision=%s WHERE email=%s", (uuid4().hex, ALIAS)
            )
        result = verify().json()
        with api._connect() as db:
            db.execute("UPDATE accounts SET revision=%s WHERE email=%s", (uuid4().hex, ALIAS))
        assert confirm().status_code == 401
        assert verify(sub="different").json()["profiles"] == ["admin"]
        result = verify().json()
        admin = confirm("admin").json()
        assert admin["role"] == "admin" and admin["email"] == ADMIN
        c.headers["Authorization"] = "Bearer " + admin["token"]
        assert c.get("/api/admin").json()["users"][0]["verified"]
        assert verify(sub="different").status_code == 401
