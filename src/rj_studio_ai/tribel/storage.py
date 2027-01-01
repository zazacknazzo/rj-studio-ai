"""V7 runtime. One short transaction per scope, never open all tenant databases."""

import fcntl
import hashlib
import hmac
import os
import re
import stat
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore, Lock, local

import psycopg
from fastapi import HTTPException
from nacl.secret import Aead
from psycopg.rows import dict_row, tuple_row

from rj_studio_ai.livia_pg import cluster, driver

from .sessions import Sessions

CONTROL = "control"


def refuse():
    raise HTTPException(
        503, "Instalação indisponível. Verifique a vinculação antes de tentar de novo."
    )


def directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError("Diretório reservado ao serviço.")


def private(path):
    info = path.lstat()
    if not (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o077
        and info.st_nlink == 1
        and 0 < info.st_size <= 65536
    ):
        raise PermissionError("Arquivo privado inválido.")
    return path.read_bytes()


@lru_cache(maxsize=2)
def revisions(kind):
    if kind not in {CONTROL, "company"}:
        refuse()
    path = Path(__file__).parent / "sql"
    steps = []
    for number, file in enumerate(sorted(path.glob(f"{kind}-*.sql")), 1):
        if file.name != f"{kind}-{number:03}.sql":
            raise ValueError("Ordem de migração inválida")
        raw = file.read_bytes()
        steps.append((number, hashlib.sha256(raw).hexdigest(), raw.decode()))
    if not steps:
        raise ValueError("Revisão vazia")
    return tuple(steps)


def stamp(kind):
    return [(n, digest) for n, digest, _ in revisions(kind)]


def derive(key, purpose, value):
    return hmac.digest(key, (purpose + "\0" + value).encode(), "sha256").hex()


class Storage:
    def __init__(self, root: Path, slots: int = 12, *, quarantine_key=None):
        if not 1 <= slots <= 32 or not root.is_absolute():
            raise ValueError("Confira a capacidade e a pasta da plataforma.")
        directory(root)
        directory(root / "companies")
        self.root = root
        self._isolated = quarantine_key is not None
        if self._isolated and private(root / "QUARANTINE") != b"reconciliation required\n":
            refuse()
        self._key = quarantine_key if self._isolated else private(root / "key")
        if len(self._key) != Aead.KEY_SIZE:
            refuse()
        self.instance = self.digest("instance", "v7")
        self._capacity = {k: BoundedSemaphore(slots) for k in (CONTROL, "company")}
        self.slots = slots
        self._guard = Lock()
        self.active = {CONTROL: 0, "company": 0}
        self.peak = dict(self.active)
        self._sessions = {}
        self._thread = local()

    @contextmanager
    def serving(self):
        # Acquire on every transaction, even outside of a packaged process.
        # Only a cold capture may borrow the operator lock on this same thread.
        if not self.available():
            refuse()
        exclusive = getattr(self._thread, "capture", None)
        if exclusive is not None:
            if exclusive.closed or not os.path.samestat(
                os.fstat(exclusive.fileno()), (self.root / "initialized").stat()
            ):
                refuse()
            yield
            return
        try:
            marker = self.root / "initialized"
            handle = os.fdopen(os.open(marker, os.O_NOFOLLOW | os.O_RDONLY), "rb")
        except OSError:
            refuse()
        with handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
                if (
                    not os.path.samestat(os.fstat(handle.fileno()), marker.stat())
                    or not self.available()
                ):
                    refuse()
            except OSError:
                refuse()
            yield

    @contextmanager
    def reuse(self):
        """One bounded collection for each database kind in this service process."""
        with self.serving(), self._pool() as ledgers:
            yield ledgers

    @contextmanager
    def _pool(self):
        with self._guard:
            if self._sessions or any(self.active.values()) or not self.available():
                refuse()
            ledgers = {kind: Sessions(self.slots) for kind in self._capacity}
            self._sessions = ledgers
        try:
            yield ledgers
        finally:
            with self._guard:
                for ledger in ledgers.values():
                    ledger.close()
                self._sessions = {}

    def digest(self, purpose, value):
        return derive(self._key, purpose, value)

    def seal(self, context, plaintext):
        return bytes(Aead(self._key).encrypt(plaintext.encode(), aad=context.encode()))

    def unseal(self, context, encrypted):
        return Aead(self._key).decrypt(bytes(encrypted), aad=context.encode()).decode()

    def location(self, key):
        if key == CONTROL:
            return self.root, CONTROL
        if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{32}", key):
            refuse()
        return self.root / "companies" / key, "company"

    def available(self):
        return not self._isolated and all(
            not os.path.lexists(self.root / marker)
            for marker in ("FREEZE", "QUARANTINE", "upgrade.json", "retired.json", "return.json")
        )

    def draining(self):
        return os.path.lexists(self.root / "DRAIN")

    def marker(self, key):
        path, kind = self.location(key)
        material = private(path / ("db-" + kind))
        return self.digest("initialized:" + key, hashlib.sha256(material).hexdigest()).encode()

    def verify(self, key):
        path, _ = self.location(key)
        if not hmac.compare_digest(private(path / "initialized"), self.marker(key)):
            raise ValueError("Outra plataforma, empresa ou revisão.")

    @contextmanager
    def effect_fence(self, key):
        """Free of DB connections. Excludes a live effect even after UI pause or timeout."""
        folder, kind = self.location(key)
        directory(folder)
        if kind == CONTROL:
            refuse()
        self.verify(key)
        with (
            self.serving(),
            os.fdopen(os.open(folder / "initialized", os.O_NOFOLLOW | os.O_RDONLY), "rb") as lock,
        ):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    @contextmanager
    def _open(self, key, *, write=False, snapshot=False):
        with self.serving(), self._transaction(key, write=write, snapshot=snapshot) as db:
            yield db

    @contextmanager
    def _transaction(self, key, *, write, snapshot):
        if not self.available():
            refuse()
        path, kind = self.location(key)
        if not self._capacity[kind].acquire(timeout=4):
            raise HTTPException(503, "Atendimento ocupado. Tente novamente em instantes.")
        try:
            with self._guard:
                self.active[kind] += 1
                self.peak[kind] = max(self.peak[kind], self.active[kind])
            if not self.available():
                refuse()
            directory(path)
            try:
                self.verify(key)
            except (OSError, ValueError):
                refuse()
            dsn = cluster.dsn_for(path, kind)
            factory = dict_row if kind == CONTROL else tuple_row
            ledger = self._sessions.get(kind)
            connection = (
                ledger.lease(key, dsn, factory)
                if ledger
                else psycopg.connect(
                    dsn,
                    connect_timeout=3,
                    options="-c search_path=public -c lock_timeout=5000 -c statement_timeout=10000 "
                    "-c idle_in_transaction_session_timeout=30000",
                    row_factory=factory,
                )
            )
            with connection as db:
                if snapshot:
                    db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                elif kind != CONTROL:
                    if write:
                        # Identical key to the dedicated driver, scoped to this database.
                        db.execute("SELECT pg_advisory_xact_lock(405261)")
                    else:
                        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                with db.cursor(row_factory=tuple_row) as cur:
                    cur.execute(
                        """SELECT version,digest FROM tribel_schema
                         WHERE installation=%s AND tenant=%s AND current_user=current_database()
                         AND EXISTS(SELECT FROM pg_roles WHERE rolname=current_user
                           AND rolcanlogin AND has_database_privilege(current_database(),'CONNECT')
                           AND (rolvaliduntil IS NULL OR rolvaliduntil>clock_timestamp())
                           AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb))
                         AND NOT has_schema_privilege('public','CREATE') ORDER BY version""",
                        (self.instance, key),
                    )
                    if cur.fetchall() != stamp(kind):
                        refuse()
                if kind != CONTROL and (not driver.current_schema(db) or not identity_guard(db)):
                    refuse()
                if not self.available():
                    refuse()
                yield db
        finally:
            with self._guard:
                self.active[kind] -= 1
            self._capacity[kind].release()

    def control(self, *, snapshot=False):
        return self._open(CONTROL, snapshot=snapshot)

    def company(self, tenant, *, write=False):
        if tenant == CONTROL:
            refuse()
        return self._open(tenant, write=write)


def identity_guard(db):
    return db.execute("""SELECT count(*)=3 FROM pg_trigger t
        WHERE t.tgenabled='O' AND NOT t.tgisinternal AND
            tgfoid='public.tribel_contact_edited()'::regprocedure AND
            (tgrelid,tgname) IN (
               ('public.crm_contacts'::regclass, 'tribel_contact_revision'),
               ('public.agenda_records'::regclass, 'tribel_customer_revision'),
               ('public.crm_profiles'::regclass,'tribel_profile_revision'))""").fetchone()[0]


def event(db, actor, action, *, tenant=None, target=None, revision=None):
    db.execute(
        """INSERT INTO admin_events(actor,event,tenant,object_id,revision)
                  VALUES (%s,%s,%s,%s,%s)""",
        (actor, action, tenant, target, revision),
    )
