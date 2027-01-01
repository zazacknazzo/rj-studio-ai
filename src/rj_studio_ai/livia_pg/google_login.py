"""Optional Google Identity Services sign-in for existing online staff only."""

import secrets
import time
from threading import Lock
from typing import Literal

import jwt
from fastapi import HTTPException
from pydantic import Field

from . import identity


class Credential(identity.Form):
    credential: str = Field(max_length=6400, repr=False)
    nonce: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$", repr=False)


class Confirmation(identity.Form):
    proof: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$", repr=False)
    profile: Literal["agenda", "admin"]


def deny():
    raise HTTPException(401, identity.DENIED)


def validate(keys, client, form, *, allow_workspace=False):
    try:
        token = form.credential
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            deny()
        payload = jwt.decode(
            token,
            keys.get_signing_key(header["kid"]).key,
            algorithms=["RS256"],
            audience=client,
            issuer=["https://accounts.google.com", "accounts.google.com"],
            options={
                "strict_aud": True,
                "require": ["exp", "iat", "sub", "iss", "aud", "nonce", "email"],
            },
        )
        email = payload["email"]
        sub = payload["sub"]
        hosted = payload.get("hd")
        workspace = (
            allow_workspace
            and isinstance(hosted, str)
            and bool(hosted)
            and isinstance(email, str)
            and email.lower().partition("@")[2] == hosted.lower()
        )
        if (
            payload.get("email_verified") is not True
            or payload.get("azp", client) != client
            or payload["nonce"] != form.nonce
            or not isinstance(email, str)
            or not (email.lower().endswith("@gmail.com") or workspace)
            or not isinstance(sub, str)
            or not 1 <= len(sub) <= 255
        ):
            deny()
        return identity.Mail(email=email.lower()).email, sub
    except (jwt.PyJWTError, TypeError, ValueError, OverflowError, OSError):
        deny()


def install(app, accounts):
    # One process per installation. Restart drops all in-progress challenges.
    client = accounts.config.google_client_id
    keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)
    pending = {}
    lock = Lock()

    def issue(kind, data):
        token = secrets.token_urlsafe(32)
        now = time.monotonic()
        with lock:
            for key in list(pending):
                if pending[key][0] <= now:
                    del pending[key]
            if len(pending) >= 512:
                raise HTTPException(429)
            pending[kind, token] = (now + 300, data)
        return token

    def check(kind, token):
        with lock:
            key = (kind, token)
            entry = pending.pop(key, None)
            if not entry or entry[0] <= time.monotonic():
                deny()
            return entry[1]

    @app.post("/api/google/start")
    def start():
        accounts._throttle("google", "nonce", 60)
        return dict(client=client, nonce=issue("nonce", True))

    @app.post("/api/google/verify")
    def verify(form: Credential):
        check("nonce", form.nonce)
        email, sub = validate(keys, client, form)
        accounts._throttle(email, "google", 10)
        targets = [email]
        # Only the installation owner may also have the explicit operational alias.
        if email == accounts.config.admin:
            targets.append(email.replace("@", "+agenda@"))
        choices = {}
        with accounts._connect() as db:
            for row in db.execute(
                "SELECT email,role,revision FROM accounts WHERE active AND email=ANY(%s) "
                "AND (google_sub IS NULL OR google_sub=%s)",
                (targets, sub),
            ):
                if row["email"] != email and row["role"] != "operator":
                    continue
                profile = "admin" if row["role"] == "admin" else "agenda"
                choices[profile] = (row["email"], row["revision"])
        if not choices:
            deny()
        return dict(proof=issue("proof", (sub, choices)), profiles=sorted(choices), email=email)

    @app.post("/api/google/confirm")
    def confirm(form: Confirmation):
        sub, choices = check("proof", form.proof)
        if form.profile not in choices:
            deny()
        email, revision = choices[form.profile]
        accounts._throttle(email, "google_confirm", 10)
        with accounts._connect() as db:
            row = db.execute(
                "SELECT email,role,company FROM accounts WHERE email=%s AND revision=%s "
                "AND active AND (google_sub IS NULL OR google_sub=%s) FOR UPDATE",
                (email, revision, sub),
            ).fetchone()
            if not row or (row["role"] == "admin") != (form.profile == "admin"):
                deny()
            db.execute("UPDATE accounts SET google_sub=%s WHERE email=%s", (sub, email))
            return accounts.complete_login(db, row)
