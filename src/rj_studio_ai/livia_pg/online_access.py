"""Single-site team access. No public signup, laboratory mailbox or bootstrap password."""

import logging
import os
import re
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage
from pathlib import Path
from typing import Literal
from uuid import uuid4

import pyotp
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
        action = "Ative seu acesso" if invitation else "Redefina sua senha"
        route = "convite" if invitation else "recuperar"
        message["Subject"] = f"{action} · Agenda da Lívia"
        steps = (
            "escolha “Ativar meu convite”"
            if invitation
            else "escolha “Esqueci minha senha” e depois “Já tenho um código”"
        )
        message.set_content(
            f"{action} na Agenda de {self.company}.\n\n"
            f"{self.origin}/#{route}\n\n"
            f"Use este e-mail exatamente como aparece aqui\n{email}\n\n"
            f"Código de uso único, válido por 15 minutos\n{code}\n\n"
            "Depois de criar a senha, confirme o acesso com um aplicativo autenticador. "
            "O código de seis dígitos vem desse aplicativo.\n\n"
            f"Se o link abrir a tela de entrada, {steps}. "
            "Nunca compartilhe códigos ou senhas. "
            "Se não esperava este e-mail, ignore e avise a administração."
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


class SignIn(identity.Login):
    otp: str | None = Field(default=None, pattern=r"^[0-9]{6}$", repr=False)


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

    def login(self, form: SignIn):
        self._throttle(form.email, "login", 10)
        with self._connect() as db:
            account = self._authenticate(db, form)
            return self.factor(db, account, form.otp)

    def factor(self, db, account, otp):
        """Caller holds the account row lock and has verified the first factor."""
        email = account["email"]
        row = db.execute(
            "SELECT factor,last_step FROM accounts WHERE email=%s", (email,)
        ).fetchone()
        context = email.encode()
        last = row["last_step"]
        if row["factor"] is None:
            if last is not None or otp is not None:
                raise HTTPException(401, identity.DENIED)
            secret = pyotp.random_base32()
            db.execute(
                "UPDATE accounts SET factor=%s WHERE email=%s",
                (bytes(self.box.encrypt(secret.encode(), context)), email),
            )
        else:
            secret = self.box.decrypt(row["factor"], context).decode()
        if otp is None:
            if last is None:
                return dict(challenge="enroll", secret=secret)
            return dict(challenge="otp")
        totp = pyotp.TOTP(secret)
        now = int(time.time()) // totp.interval
        # Keep the row locked through both replay check and session issuance.
        for step in (now, now - 1, now + 1):
            if (last is None or step > last) and totp.verify(otp, for_time=step * totp.interval):
                db.execute("UPDATE accounts SET last_step=%s WHERE email=%s", (step, email))
                return self._start_session(db, account)
        raise HTTPException(401, identity.DENIED)

    def invitation(self, request: Request, form: Invitation):
        with self._connect() as db:
            self._admin(request, db)
        self._throttle(form.email, "invite", 3)
        sent = self._send_code(form.email, invitation=True, revision=form.revision)
        return dict(ok=True, invited=sent)

    def _send_code(self, email, *, invitation=False, revision=None):
        code = secrets.token_urlsafe(24)
        digest = identity._digest(code)
        account = identity._digest(email)
        with self._connect() as db:
            # Serialize the rolling quota across invites, password resets and restarts.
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
                (digest, email, revision, revision),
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
                    "WHERE email=%s AND reset_hash=%s",
                    (email, digest),
                )
            return False
        return True

    def _reset_completed(self, db, email):
        db.execute("UPDATE accounts SET factor=NULL WHERE email=%s AND last_step IS NULL", (email,))

    def forgot(self, form: identity.Mail, background: BackgroundTasks):
        self._throttle(form.email, "forgot", 3)
        background.add_task(self._send_code, form.email)
        return identity.OK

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
            raise HTTPException(403, "Cada pessoa define a própria senha.")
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
        """Offline operator only. A password reset by itself never disables TOTP."""
        with self._connect() as db:
            if not db.execute(
                "UPDATE accounts SET factor=NULL,last_step=NULL,password_hash=%s,"
                "reset_hash=NULL,reset_expires=NULL,revision=%s WHERE email=%s",
                (self._hash(secrets.token_urlsafe(32)), uuid4().hex, email),
            ).rowcount:
                raise ValueError("Conta não encontrada.")
            db.execute("DELETE FROM sessions WHERE email=%s", (email,))
