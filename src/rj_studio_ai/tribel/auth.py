"""Single-use credentials. Session selectors and login proofs never enter the audit trail."""

import secrets
from uuid import uuid4

import jwt
from fastapi import HTTPException

from rj_studio_ai.livia_pg import google_login

from .contracts import deny
from .storage import event


def random():
    return secrets.token_urlsafe(32)


def prune(store):
    with store.control() as db:
        for command in (
            "DELETE FROM challenges WHERE expires_at<=now()",
            "DELETE FROM rate_windows WHERE expires_at<=now()",
            "DELETE FROM sessions WHERE expires_at<=now()",
        ):
            db.execute(command)


def throttle(db, store, limits):
    for name, limit, seconds in limits:
        ok = db.execute(
            """INSERT INTO rate_windows AS r(bucket,expires_at,uses)
           VALUES (%s,now()+%s*interval '1 second',1)
           ON CONFLICT(bucket) DO UPDATE SET
           uses=CASE WHEN r.expires_at<=now() THEN 1 ELSE r.uses+1 END,
           expires_at=CASE WHEN r.expires_at<=now() THEN excluded.expires_at ELSE r.expires_at END
           WHERE r.expires_at<=now() OR r.uses<%s RETURNING 1""",
            (store.digest("rate", name), seconds, limit),
        ).fetchone()
        if not ok:
            raise HTTPException(429, "Aguarde um pouco antes de tentar novamente.")


def principal(db, email):
    return db.execute(
        """INSERT INTO principals(id,email) VALUES(%s,%s)
           ON CONFLICT(email) DO UPDATE SET email=excluded.email
           RETURNING id,email,google_sub,enabled,verified_at""",
        (uuid4().hex, email),
    ).fetchone()


def issue(
    db, store, user, *, scope="identity", company=None, version=None, admin=None, deadline=None
):
    token = random()
    seconds = {"identity": 43200, "company": 43200, "tribel": 1800}[scope]
    row = db.execute(
        """INSERT INTO sessions(digest,principal,scope,tenant,membership_revision,
            admin_binding,expires_at) VALUES (%s,%s,%s,%s,%s,%s,
                least(now()+%s*interval '1 second',coalesce(%s::timestamptz,'infinity')))
                RETURNING expires_at""",
        (store.digest("session", token), user, scope, company, version, admin, seconds, deadline),
    ).fetchone()
    return {"token": token, "scope": scope, "expires": row["expires_at"]}


def verified(db, store, email, sub=None):
    row = principal(db, email)
    if not row["enabled"]:
        return None
    if sub is not None:
        if row["google_sub"] is not None and row["google_sub"] != sub:
            return None
        if (
            db.execute(
                "SELECT FROM principals WHERE google_sub=%s AND id<>%s", (sub, row["id"])
            ).fetchone()
            is not None
        ):
            return None
    db.execute(
        """UPDATE principals SET google_sub=coalesce(google_sub,%s),verified_at=now()
        WHERE id=%s""",
        (sub, row["id"]),
    )
    event(db, row["id"], "login.google" if sub is not None else "login.email")
    return issue(db, store, row["id"])


class Login:
    def __init__(self, store, settings, *, deliver=None, keys=None):
        self.store = store
        self.settings = settings
        if (deliver or keys) and not (
            settings.origin.startswith("http://127.0.0.1:") or settings.origin.endswith(".test")
        ):
            raise ValueError("Provedores de teste exigem laboratório.")
        self.deliver = deliver or (settings.smtp.deliver if settings.smtp else None)
        self.keys = keys or jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)

    def begin(self, email, ip):
        if not self.deliver:
            raise HTTPException(503, "Acesso por e-mail indisponível.")
        token = random()
        code = f"{secrets.randbelow(10**8):08d}"
        store = self.store
        digest = store.digest("challenge", token)
        with store.control() as db:
            throttle(
                db,
                store,
                (
                    ("mail-ip:" + ip, 12, 900),
                    ("cooldown:" + email, 1, 60),
                    ("mail:" + email, 6, 3600),
                    ("mail-global", self.settings.mail_per_day, 86400),
                ),
            )
            db.execute(
                """INSERT INTO challenges(digest,purpose,address,proof,expires_at)
                VALUES (%s,'email',%s,%s,now()+interval '10 minutes')""",
                (digest, email, store.digest("proof", token + "." + code)),
            )
        try:
            self.deliver(email, code)
        except Exception:
            with store.control() as db:
                db.execute("DELETE FROM challenges WHERE digest=%s", (digest,))
            raise HTTPException(503, "Não foi possível enviar o código agora.") from None
        return {"challenge": token, "expiresIn": 600}

    def finish(self, form, ip):
        store = self.store
        digest = store.digest("challenge", form.challenge)
        result = None
        with store.control() as db:
            throttle(db, store, (("check:" + ip, 40, 900),))
            row = db.execute(
                """SELECT * FROM challenges WHERE digest=%s AND purpose='email'
                  AND attempts<5 AND expires_at>clock_timestamp() FOR UPDATE""",
                (digest,),
            ).fetchone()
            if row and secrets.compare_digest(
                row["proof"], store.digest("proof", form.challenge + "." + form.code)
            ):
                db.execute("DELETE FROM challenges WHERE digest=%s", (digest,))
                result = verified(db, store, row["address"])
            elif row:
                db.execute("UPDATE challenges SET attempts=attempts+1 WHERE digest=%s", (digest,))
        if not result:
            raise HTTPException(401, "Código inválido ou expirado. Confira a aba ou peça outro.")
        return result

    def google_nonce(self, ip):
        if not self.settings.google_client_id:
            deny()
        token = random()
        with self.store.control() as db:
            throttle(db, self.store, (("google:" + ip, 50, 900), ("google-total", 1000, 900)))
            db.execute(
                """INSERT INTO challenges(digest,purpose,expires_at)
                VALUES (%s,'google',now()+interval '5 minutes')""",
                (self.store.digest("challenge", token),),
            )
        return {"nonce": token, "client": self.settings.google_client_id}

    def google(self, form, ip):
        if not self.settings.google_client_id:
            deny()
        with self.store.control() as db:
            throttle(db, self.store, (("google-check:" + ip, 50, 900),))
            row = db.execute(
                """DELETE FROM challenges WHERE digest=%s AND purpose='google'
                   AND expires_at>clock_timestamp() RETURNING 1""",
                (self.store.digest("challenge", form.nonce),),
            ).fetchone()
        if not row:
            deny()
        email, sub = google_login.validate(
            self.keys, self.settings.google_client_id, form, allow_workspace=True
        )
        with self.store.control() as db:
            # Serialize binding the same subject across different e-mail addresses.
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,722))", (sub,))
            result = verified(db, self.store, email, sub)
        if not result:
            deny()
        return result
