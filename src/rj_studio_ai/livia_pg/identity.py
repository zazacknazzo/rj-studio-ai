"""Single-process pilot identity. This database contains no conversation histories."""

import os
import re
import secrets
import smtplib
import tempfile
import time
from collections import deque
from email.message import EmailMessage
from hashlib import sha256
from pathlib import Path
from threading import BoundedSemaphore, Lock
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
from fastapi import APIRouter, HTTPException, Request
from nacl.exceptions import InvalidkeyError
from nacl.pwhash import argon2id
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ADMIN = "admin@livia.local"
STALE = "Este registro mudou. Atualize o painel antes de salvar."
DENIED = "Entre novamente para continuar."
OK = {"ok": True}

# Company keys never originate from a form when a new company is provisioned.
Key = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]
Password = Annotated[str, Field(min_length=12, max_length=128)]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=200),
]


class Form(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Mail(Form):
    email: Email

    def model_post_init(self, context):
        # This conservative subset is also used as the local mailbox filename.
        if not re.fullmatch(r"[a-z0-9][a-z0-9._+-]*@[a-z0-9][a-z0-9.-]*\.[a-z]{2,}", self.email):
            raise ValueError("E-mail inválido.")


class Manager(Mail):
    company: Key
    previous: Email | None = None


class Login(Mail):
    password: Password = Field(repr=False)


class Reset(Login):
    code: str = Field(min_length=1, max_length=128, repr=False)


class User(Mail):
    company: Key
    role: Literal["operator", "reader"]
    active: bool
    password: Password | None = Field(default=None, repr=False)
    revision: Key | None = None


class Company(Form):
    key: Key | None = None
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\p{Cc}]+$"
        ),
    ]
    limit: int = Field(ge=1, le=10000)
    summary: bool
    paused: bool
    revision: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")


def migrate(db):
    """Version 1 of the dedicated control database. Run as migration owner only."""
    if db.execute("SELECT to_regclass('public.livia_schema') IS NOT NULL").fetchone()[0]:
        raise ValueError("O controle de acesso exige banco próprio")
    db.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            key text PRIMARY KEY CHECK (key ~ '^[a-f0-9]{32}$'),
            name text NOT NULL,
            quota integer NOT NULL CHECK (quota BETWEEN 1 AND 10000),
            summary boolean NOT NULL,
            paused boolean NOT NULL,
            revision text NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS company_name ON companies(lower(name));
        CREATE TABLE IF NOT EXISTS accounts (
            email text PRIMARY KEY,
            password_hash bytea NOT NULL,
            role text NOT NULL,
            company text REFERENCES companies(key),
            active boolean NOT NULL,
            revision text NOT NULL,
            reset_hash bytea,
            reset_expires timestamptz,
            CHECK ((role = 'admin' AND company IS NULL AND email = 'admin@livia.local')
                OR (role IN ('operator','reader') AND company IS NOT NULL
                    AND email <> 'admin@livia.local'))
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash bytea PRIMARY KEY,
            email text NOT NULL REFERENCES accounts(email),
            boot text NOT NULL,
            expires timestamptz NOT NULL
        );
        CREATE INDEX IF NOT EXISTS session_account ON sessions(email);
    """)


def _digest(value):
    return sha256(value.encode()).digest()


def _private(path, body):
    # Atomic replacement prevents partial reads and never follows a file symlink.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(body.encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)


def validate_origin(origin):
    """One canonical, direct TLS listener or an explicit loopback port. No proxy headers."""
    url = urlsplit(origin)
    if not (
        re.fullmatch(
            r"(?:https://[a-z0-9][a-z0-9.-]*(?::[1-9][0-9]{0,4})?"
            r"|http://127[.]0[.]0[.]1:[1-9][0-9]{0,4})",
            origin,
        )
        and (url.port or 443) <= 65535
    ):
        raise ValueError("Origem inválida para o painel.")
    return origin


def _deliver(port, email, code):
    """Private rehearsal only. The address cannot select an SMTP host or a relay."""
    message = EmailMessage()
    message["From"] = "acesso@livia.test"
    message["To"] = email
    message["Subject"] = "Agenda da Lívia · recuperação de acesso"
    message.set_content(f"{code}\n\nCódigo de uso único por 15 minutos. Não compartilhe.")
    with smtplib.SMTP("127.0.0.1", port, timeout=3, local_hostname="localhost") as box:
        box.send_message(message)


def _token(request):
    headers = request.headers.getlist("authorization")
    if len(headers) != 1 or not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43}", headers[0]):
        raise HTTPException(401, DENIED)
    if request.url.query or any(
        key in request.headers
        for key in (
            "x-company",
            "x-company-id",
            "x-tenant",
            "x-tenant-id",
            "x-channel",
            "x-channel-id",
        )
    ):
        raise HTTPException(403, "Escopo inválido.")
    return _digest(headers[0][7:])


def _company_revision(company, usage):
    return sha256(
        f"{company['revision']}/{usage['revision']}/{int(usage['paused'])}".encode()
    ).hexdigest()


class Identity:
    def __init__(self, dsn: str, folder: Path, provision, usage, *, manager=None, smtp_port=None):
        if smtp_port is not None and (type(smtp_port) is not int or not 1024 <= smtp_port <= 65535):
            raise ValueError("Use uma porta de teste local.")
        self.manager = manager
        self.smtp_port = smtp_port
        self.dsn, self.folder = dsn, folder
        self.provision, self.usage = provision, usage
        self.boot = uuid4().hex
        self._attempts = deque()
        self._lock = Lock()
        self._hash_slots = BoundedSemaphore(2)
        self._dummy = self._hash(secrets.token_urlsafe(32))
        self.router = APIRouter(prefix="/api")
        for path, handler in {
            "/login": self.login,
            "/logout": self.logout,
            **self._access_routes(),
            "/admin/company": self.company,
            "/admin/user": self.user,
        }.items():
            self.router.post(path)(handler)
        self.router.get("/me")(self.me)
        self.router.get("/admin")(self.admin)

    def _access_routes(self):
        return {"/forgot": self.forgot, "/reset": self.reset}

    def _connect(self):
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=3)

    def _hash(self, password):
        with self._hash_slots:
            return argon2id.str(
                password.encode(),
                opslimit=argon2id.OPSLIMIT_INTERACTIVE,
                memlimit=argon2id.MEMLIMIT_INTERACTIVE,
            )

    def bootstrap(self):
        for path in [self.folder] if self.manager else [self.folder, self.folder / "mail"]:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
            if (
                path.is_symlink()
                or path.stat().st_uid != os.getuid()
                or path.stat().st_mode & 0o077
            ):
                raise ValueError("Diretório de identidade deve ser privado")
        with self._connect() as db:
            if not db.execute(
                "SELECT current_user=current_database() AND current_user ~ '^lv_[a-f0-9]{24}$' "
                "AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb) "
                "AND NOT has_schema_privilege('public', 'CREATE') "
                "AND to_regclass('public.livia_schema') IS NULL AS valid "
                "FROM pg_roles WHERE rolname=current_user"
            ).fetchone()["valid"]:
                raise ValueError("Banco ou papel de acesso inválido")
            db.execute("DELETE FROM sessions WHERE boot <> %s", (self.boot,))
            self._bootstrap_admin(db)

    def _bootstrap_admin(self, db):
        if db.execute("SELECT to_regclass('public.online_team') AS site").fetchone()["site"]:
            raise ValueError("Agenda online exige identidade própria.")
        if not db.execute("SELECT 1 FROM accounts WHERE role='admin'").fetchone():
            password = secrets.token_urlsafe(24)
            db.execute(
                "INSERT INTO accounts(email,password_hash,role,active,revision) "
                "VALUES (%s,%s,'admin',true,%s)",
                (ADMIN, self._hash(password), uuid4().hex),
            )
            _private(self.folder / "admin.txt", f"{ADMIN}\n{password}\n")

    def _throttle(self, email, operation, limit):
        # All requests are loopback. Cap per account, then globally, per process.
        with self._lock:
            now = time.monotonic()
            while self._attempts and self._attempts[0][0] <= now - 60:
                self._attempts.popleft()
            key = (_digest(email), operation)
            if len(self._attempts) >= 90 or sum(k == key for _, k in self._attempts) >= limit:
                raise HTTPException(429, "Muitas tentativas. Tente novamente em um minuto.")
            self._attempts.append((now, key))

    def login(self, form: Login):
        self._throttle(form.email, "login", 10)
        with self._connect() as db:
            return self._start_session(db, self._authenticate(db, form))

    def _authenticate(self, db, form):
        account = db.execute(
            "SELECT email,role,company,password_hash,active FROM accounts "
            "WHERE email=%s FOR UPDATE",
            (form.email,),
        ).fetchone()
        encoded = account.pop("password_hash") if account else self._dummy
        with self._hash_slots:
            try:
                argon2id.verify(encoded, form.password.encode())
            except InvalidkeyError:
                raise HTTPException(401, "E-mail ou senha incorretos.") from None
        if not account or not account.pop("active"):
            raise HTTPException(401, "E-mail ou senha incorretos.")
        return account

    def _start_session(self, db, account):
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires <= now()")
        db.execute(
            "INSERT INTO sessions VALUES (%s,%s,%s,now() + interval '8 hours')",
            (_digest(token), account["email"], self.boot),
        )
        return dict(account, token=token)

    def logout(self, request: Request):
        with self._connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=%s", (_token(request),))
        return OK

    def forgot(self, form: Mail):
        self._throttle(form.email, "forgot", 3)
        if self.manager and not self.smtp_port:
            raise HTTPException(503, "Recuperação indisponível.")
        code = secrets.token_urlsafe(24)
        with self._connect() as db:
            found = db.execute(
                "UPDATE accounts SET reset_hash=%s,reset_expires=now() + interval '15 minutes' "
                "WHERE email=%s AND active",
                (_digest(code), form.email),
            ).rowcount
            if found and not self.smtp_port:
                _private(self.folder / "mail" / f"{form.email}.txt", code + "\n")
        if found and self.smtp_port:
            try:
                _deliver(self.smtp_port, form.email, code)
            except OSError:
                # Invalidate only this attempt. Do not expose membership or fall back to disk.
                with self._connect() as db:
                    db.execute(
                        "UPDATE accounts SET reset_hash=NULL, reset_expires=NULL "
                        "WHERE email=%s AND reset_hash=%s",
                        (form.email, _digest(code)),
                    )
        return OK

    def reset(self, form: Reset):
        self._throttle(form.email, "reset", 8)
        with self._connect() as db:
            updated = db.execute(
                "UPDATE accounts SET password_hash=%s,reset_hash=NULL,reset_expires=NULL,"
                "revision=%s WHERE email=%s AND active AND reset_hash=%s AND reset_expires > now()",
                (self._hash(form.password), uuid4().hex, form.email, _digest(form.code.strip())),
            )
            if not updated.rowcount:
                raise HTTPException(400, "Código inválido ou expirado.")
            db.execute("DELETE FROM sessions WHERE email=%s", (form.email,))
            self._reset_completed(db, form.email)
            if not self.manager:
                (self.folder / "mail" / f"{form.email}.txt").unlink(missing_ok=True)
            if form.email == ADMIN:
                (self.folder / "admin.txt").unlink(missing_ok=True)
        return OK

    def _reset_completed(self, db, email):
        """Online identity must also forget an unconfirmed authenticator."""

    def me(self, request: Request):
        with self._connect() as db:
            account = db.execute(
                "SELECT a.email,a.role,a.company FROM sessions s JOIN accounts a USING(email) "
                "WHERE token_hash=%s AND boot=%s AND expires > now() AND active",
                (_token(request), self.boot),
            ).fetchone()
            if not account:
                raise HTTPException(401, DENIED)
            return account

    def authorize(self, request: Request, write=False):
        account = self.me(request)
        if not account["company"] or (write and account["role"] != "operator"):
            raise HTTPException(403, "Você não tem permissão para esta ação.")
        return account

    def _admin(self, request, db):
        # Retain a shared lock on the session until the administrative action commits.
        row = db.execute(
            "SELECT role FROM sessions JOIN accounts USING(email) "
            "WHERE token_hash=%s AND boot=%s AND expires > now() AND active FOR SHARE",
            (_token(request), self.boot),
        ).fetchone()
        if not row:
            raise HTTPException(401, DENIED)
        if row["role"] != "admin":
            raise HTTPException(403, "Acesso restrito à administração.")

    def companies(self):
        with self._connect() as db:
            return db.execute(
                'SELECT key,name,quota AS "limit",summary,paused FROM companies ORDER BY name'
            ).fetchall()

    def admin(self, request: Request):
        with self._connect() as db:
            self._admin(request, db)
            users = db.execute(
                "SELECT email,company,role,active,revision FROM accounts "
                "WHERE role <> 'admin' ORDER BY email"
            ).fetchall()
            companies = db.execute(
                'SELECT key,name,quota AS "limit",summary,revision FROM companies ORDER BY name'
            ).fetchall()
            for company in companies:
                if self.manager:
                    company["manager"] = self.manager(company["key"])
                usage = self.usage(company["key"])
                if not usage:
                    company.update(used=None, paused=True, revision=None)
                    continue
                company.update(
                    used=usage["used"],
                    paused=bool(usage["paused"]),
                    revision=_company_revision(company, usage),
                )
            return dict(companies=companies, users=users)

    def company(self, request: Request, form: Company):
        try:
            with self._connect() as db:
                self._admin(request, db)
                company = form.model_dump(exclude={"revision"})
                values = (form.name, form.limit, form.summary, form.paused, uuid4().hex)
                if form.key is None:
                    if form.revision is not None:
                        raise HTTPException(409, STALE)
                    company["key"] = uuid4().hex
                    db.execute(
                        "INSERT INTO companies(name,quota,summary,paused,revision,key) "
                        "VALUES (%s,%s,%s,%s,%s,%s)",
                        (*values, company["key"]),
                    )
                else:
                    row = db.execute(
                        "SELECT revision FROM companies WHERE key=%s FOR UPDATE", (form.key,)
                    ).fetchone()
                    usage = self.usage(form.key) if row else None
                    if not usage or _company_revision(row, usage) != form.revision:
                        raise HTTPException(409, STALE)
                    company.update(
                        expected_pause_revision=usage["revision"], expected_paused=usage["paused"]
                    )
                    db.execute(
                        "UPDATE companies SET name=%s,quota=%s,summary=%s,paused=%s,revision=%s "
                        "WHERE key=%s",
                        (*values, form.key),
                    )
                with self.provision(company, create=form.key is None):
                    db.commit()
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "Já existe uma empresa com este nome.") from None
        return OK

    def user(self, request: Request, form: User):
        with self._connect() as db:
            self._admin(request, db)
            if form.email == ADMIN:
                raise HTTPException(403, "Conta de administração protegida.")
            if not db.execute("SELECT 1 FROM companies WHERE key=%s", (form.company,)).fetchone():
                raise HTTPException(409, "Empresa inválida.")
            hashed = self._hash(form.password) if form.password else None
            values = (form.company, form.role, form.active, uuid4().hex, hashed, form.email)
            if form.revision is None:
                if not hashed:
                    raise HTTPException(400, "Informe a senha inicial.")
                result = db.execute(
                    "INSERT INTO accounts(company,role,active,revision,password_hash,email) "
                    "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    values,
                )
            else:
                result = db.execute(
                    "UPDATE accounts SET company=%s,role=%s,active=%s,revision=%s,"
                    "password_hash=COALESCE(%s,password_hash),reset_hash=NULL,reset_expires=NULL "
                    "WHERE email=%s AND revision=%s AND role <> 'admin'",
                    (*values, form.revision),
                )
            if not result.rowcount:
                raise HTTPException(409, STALE)
            db.execute("DELETE FROM sessions WHERE email=%s", (form.email,))
        return OK
