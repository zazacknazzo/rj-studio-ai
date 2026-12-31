"""Single-site team access. No public signup, laboratory mailbox or bootstrap password."""

import hmac
import logging
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import BackgroundTasks, HTTPException, Request
from nacl.secret import Aead
from pydantic import Field, SecretStr, ValidationError, model_validator

from . import identity

LOG = logging.getLogger("uvicorn.error")


class Config(identity.Form):
    google_client_id: str | None = Field(
        default=None, max_length=220, pattern=r"^[0-9]+-[a-z0-9]+\.apps\.googleusercontent\.com$"
    )
    origin: str
    admin: identity.Email
    company: str
    mail_limit: int = Field(default=80, ge=1, le=80)
    smtp_host: str
    smtp_port: Literal[465, 587, 2525]
    smtp_user: SecretStr
    smtp_password: SecretStr
    smtp_from: identity.Email
    mfa_key: SecretStr

    @model_validator(mode="after")
    def check(self):
        identity.validate_origin(self.origin)
        identity.Mail(email=self.smtp_from)
        identity.Mail(email=self.admin)
        identity.Company(name=self.company, limit=1, summary=False, paused=True)
        if (
            not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*[.][a-z]{2,}", self.origin)
            or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*[.][a-z]{2,}", self.smtp_host)
            or self.admin == identity.ADMIN
            or self.company != self.company.strip()
            or not self.smtp_user.get_secret_value()
            or not self.smtp_password.get_secret_value()
            or not re.fullmatch(r"[a-f0-9]{64}", self.mfa_key.get_secret_value())
        ):
            raise ValueError("Configuração incompleta")
        return self

    @classmethod
    def read(cls, path: Path):
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_mode & 0o077
            or path.stat().st_uid != os.getuid()
        ):
            raise PermissionError("Proteja a configuração da Agenda.")
        try:
            return cls.model_validate_json(path.read_bytes())
        except ValidationError:
            raise ValueError("Revise a configuração privada da Agenda.") from None

    def send(self, email, code, *, invitation):
        message = EmailMessage()
        message["From"], message["To"] = self.smtp_from, email
        action = "Seu convite" if invitation else "Seu código de acesso"
        route = "convite" if invitation else "codigo"
        message["Subject"] = f"{action} · Agenda da Lívia"
        message.set_content(
            f"{action} para a Agenda de {self.company}.\n\n"
            f"{code}\n\n"
            "Este código vale por 15 minutos e só pode ser usado uma vez. "
            "Use sempre o código mais recente.\n\n"
            f"{self.origin}/#{route}\n\n"
            f"Informe o endereço completo abaixo e o código acima.\n{email}\n\n"
            "Se já abriu a tela de entrada, escolha “Já tenho um código”. "
            "Nunca compartilhe o código. Se for inesperado, avise a administração."
        )
        tls = ssl.create_default_context()
        args = dict(timeout=6, local_hostname="localhost")
        implicit = self.smtp_port == 465
        if implicit:
            args["context"] = tls
        transport = smtplib.SMTP_SSL if implicit else smtplib.SMTP
        with transport(self.smtp_host, self.smtp_port, **args) as server:
            if not implicit:
                server.starttls(context=tls)
            server.login(self.smtp_user.get_secret_value(), self.smtp_password.get_secret_value())
            if server.send_message(message):
                raise OSError("Convite recusado.")


class Invitation(identity.Mail):
    revision: identity.Key


class SignIn(identity.Mail):
    code: str = Field(pattern=r"^[0-9]{8}$", repr=False)


def migrate(db):
    if (
        db.execute("SELECT to_regclass('public.accounts')").fetchone()[0]
        and not db.execute("SELECT to_regclass('public.online_team')").fetchone()[0]
    ):
        raise ValueError("Exige controle exclusivo da Agenda online.")
    identity.migrate(db)
    # Online admin uses their own verified mailbox, never the local placeholder.
    db.execute("""
        ALTER TABLE accounts DROP CONSTRAINT IF EXISTS accounts_check;
        ALTER TABLE accounts ADD CONSTRAINT accounts_check CHECK (
            ((role='admin' AND company IS NULL)
            OR (role IN ('operator','reader') AND company IS NOT NULL))
            AND email <> 'admin@livia.local'
        );
        CREATE UNIQUE INDEX IF NOT EXISTS only_admin ON accounts(role) WHERE role='admin';
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS factor bytea;
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS last_step bigint;
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS google_sub text;
        CREATE TABLE IF NOT EXISTS mail_attempts(
            at timestamptz NOT NULL DEFAULT now(), account bytea NOT NULL
        );
        CREATE TABLE IF NOT EXISTS online_team(
            singleton int PRIMARY KEY CHECK(singleton=1),
            seal bytea NOT NULL
        );
    """)


class OnlineIdentity(identity.Identity):
    def __init__(self, *args, config, first, desk_binding=None, **kwargs):
        self.desk_binding = desk_binding
        self.config = config
        self.first = first
        # One process per installation. Never persist the mail verification key.
        self._mail_key = secrets.token_bytes(32)
        self.box = Aead(bytes.fromhex(config.mfa_key.get_secret_value()))
        super().__init__(*args, **kwargs)
        self.router.post("/admin/invitation")(self.invitation)

    def _bootstrap_admin(self, db):
        scope = "\n".join([self.config.origin, self.config.admin, self.config.company]).encode()
        if self.desk_binding:
            scope += b"\n" + self.desk_binding.encode()
        if self.first:
            db.execute(
                "INSERT INTO online_team VALUES(1,%s)",
                (bytes(self.box.encrypt(scope)),),
            )
            db.execute(
                "INSERT INTO accounts(email,password_hash,role,active,revision) "
                "VALUES (%s,%s,'admin',true,%s)",
                (self.config.admin, self._hash(secrets.token_urlsafe(32)), uuid4().hex),
            )
        seal = db.execute("SELECT seal FROM online_team").fetchone()
        if (
            not seal
            or self.box.decrypt(seal["seal"]) != scope
            or not db.execute(
                "SELECT 1 FROM accounts WHERE email=%s AND role='admin' AND active",
                (self.config.admin,),
            ).fetchone()
        ):
            raise ValueError("Identidade da instalação divergente.")
        # No code issued before a restart or restore may be redeemed.
        db.execute(
            "UPDATE accounts SET reset_hash=NULL, reset_expires=NULL WHERE reset_hash IS NOT NULL"
        )

    def provision_site(self, *, channel_key=None):
        if bool(channel_key) != bool(self.desk_binding):
            raise ValueError("Vínculo de atendimento inconsistente.")
        key = channel_key or uuid4().hex
        with self._connect() as db:
            db.execute(
                "INSERT INTO companies(name,quota,summary,paused,revision,key) "
                "VALUES (%s,1,false,true,%s,%s)",
                (self.config.company, uuid4().hex, key),
            )
            if channel_key:
                # A dedicated identity store, never a second CRM or calendar.
                db.commit()
                return
            with self.provision(
                dict(key=key, name=self.config.company, limit=1, summary=False, paused=True),
                create=True,
            ):
                db.commit()

    def company(self, request: Request, form: identity.Company):
        raise HTTPException(403, "A instalação pertence a uma única empresa.")

    def _access_routes(self):
        # The local password and recovery endpoints must not be mounted online.
        return {"/login/code": self.request_code}

    def request_code(self, form: identity.Mail, background: BackgroundTasks):
        self._throttle(form.email, "mail", 3)
        background.add_task(self._send_code, form.email)
        return identity.OK

    def _verifier(self, email, code):
        return hmac.digest(self._mail_key, f"{email}\0{code}".encode(), "sha256")

    def login(self, form: SignIn):
        self._throttle(form.email, "login", 10)
        with self._connect() as db:
            row = db.execute(
                "SELECT email,role,company,reset_hash FROM accounts "
                "WHERE email=%s AND active AND reset_hash IS NOT NULL "
                "AND reset_expires > clock_timestamp() FOR UPDATE",
                (form.email,),
            ).fetchone()
            if row:
                stored = row.pop("reset_hash")
                if hmac.compare_digest(stored[1:], self._verifier(form.email, form.code)):
                    return self.complete_login(db, row)
                # First byte counts remaining guesses. Commit failures before returning 401.
                remaining = stored[0] - 1
                if remaining > 0:
                    db.execute(
                        "UPDATE accounts SET reset_hash=%s WHERE email=%s",
                        (bytes([remaining]) + stored[1:], form.email),
                    )
                else:
                    db.execute(
                        "UPDATE accounts SET reset_hash=NULL,reset_expires=NULL WHERE email=%s",
                        (form.email,),
                    )
        raise HTTPException(401, identity.DENIED)

    def complete_login(self, db, account):
        """Both paths hold the active account lock until session issuance."""
        # Existing first-access checks use non-null last_step. Preserve historic TOTP
        # steps and reserve -1 for a first sign-in without a legacy authenticator.
        db.execute(
            "UPDATE accounts SET last_step=COALESCE(last_step,-1),"
            "reset_hash=NULL,reset_expires=NULL WHERE email=%s",
            (account["email"],),
        )
        return self._start_session(db, account)

    def invitation(self, request: Request, form: Invitation):
        with self._connect() as db:
            self._admin(request, db)
        self._throttle(form.email, "invite", 3)
        sent = self._send_code(form.email, invitation=True, revision=form.revision)
        return dict(ok=True, invited=sent)

    def _send_code(self, email, *, invitation=False, revision=None):
        code = f"{secrets.randbelow(100_000_000):08d}"
        digest = self._verifier(email, code)
        account = identity._digest(email)
        with self._connect() as db:
            # Serialize the rolling quota across invites, sign-ins and restarts.
            # Failed and uncertain submissions consume the same allowance.
            db.execute("SELECT pg_advisory_xact_lock(540008)")
            db.execute("DELETE FROM mail_attempts WHERE at <= now()-interval '24 hours'")
            attempts = db.execute(
                "SELECT count(*) AS total, count(*) FILTER "
                "(WHERE account=%s AND at>now()-interval '1 hour') AS hourly FROM mail_attempts",
                (account,),
            ).fetchone()
            if attempts["total"] >= self.config.mail_limit or attempts["hourly"] >= 8:
                LOG.warning("agenda_mail_quota")
                return False
            if not db.execute(
                "UPDATE accounts SET reset_hash=%s,reset_expires=now() + interval '15 minutes' "
                "WHERE email=%s AND active AND (%s::text IS NULL OR "
                "(role <> 'admin' AND last_step IS NULL AND revision=%s))",
                (bytes([5]) + digest, email, revision, revision),
            ).rowcount:
                return False
            db.execute("INSERT INTO mail_attempts(account) VALUES(%s)", (account,))
        try:
            self.config.send(email, code, invitation=invitation)
        except (OSError, ValueError, smtplib.SMTPException):
            LOG.warning("agenda_mail_failed")
            with self._connect() as db:
                db.execute(
                    "UPDATE accounts SET reset_hash=NULL,reset_expires=NULL "
                    "WHERE email=%s AND substring(reset_hash FROM 2)=%s",
                    (email, digest),
                )
            return False
        return True

    def user(self, request: Request, form: identity.User):
        with self._connect() as db:
            self._admin(request, db)
        if (
            self.desk_binding
            and form.email in (self.manager(form.company), self.config.co_manager)
            and form.role != "operator"
        ):
            raise HTTPException(403, "Convide a gerência como Operação.")
        if form.password is not None or form.email == self.config.admin:
            raise HTTPException(403, "Use uma conta de equipe sem senha.")
        new = form.revision is None
        if new:
            form = form.model_copy(update={"password": secrets.token_urlsafe(32)})
        super().user(request, form)
        if new and form.active:
            return dict(ok=True, invited=self._send_code(form.email, invitation=True))
        return identity.OK

    def admin(self, request: Request):
        result = super().admin(request)
        with self._connect() as db:
            self._admin(request, db)
            verified = {
                r["email"]
                for r in db.execute("SELECT email FROM accounts WHERE last_step IS NOT NULL")
            }
        if self.desk_binding and self.config.co_manager:
            for company in result["companies"]:
                company["managers"] = [company["manager"], self.config.co_manager]
        for user in result["users"]:
            user["verified"] = user["email"] in verified
        return dict(result, online=True, **({"linked": True} if self.desk_binding else {}))

    def revoke_factor(self, email):
        """Offline operator only. Preserve suspension and the established Google binding."""
        with self._connect() as db:
            if not db.execute(
                "UPDATE accounts SET factor=NULL,last_step=NULL,password_hash=%s,"
                "reset_hash=NULL,reset_expires=NULL,revision=%s WHERE email=%s",
                (self._hash(secrets.token_urlsafe(32)), uuid4().hex, email),
            ).rowcount:
                raise ValueError("Conta não encontrada.")
            db.execute("DELETE FROM sessions WHERE email=%s", (email,))
