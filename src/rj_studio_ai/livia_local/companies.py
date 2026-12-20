"""S3 composition. Only local synthetic channels, never configurable URLs."""

import fcntl
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from alembic.util.exc import CommandError
from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError

from rj_studio_ai.persistence import PersistenceUnavailable
from rj_studio_ai.sqlite import SqliteDurabilityError

from . import surface
from .company_store import CompanyCapture, CompanyStore, MeteredModel, Settings, configuration
from .pipeline import Command, Pump, execute

ORIGIN = "http://127.0.0.1:4184"
CHANNELS = {key: f"simulation-{key}" for key in "ABC"}


@dataclass(frozen=True)
class Membership:
    company: str
    channel: str
    role: str


class Accounts:
    def __init__(self):
        self.expires = time.monotonic() + 8 * 3600
        self.members = {}
        self.tickets = {}
        for key, channel in CHANNELS.items():
            for role in ("operator", "reader"):
                account = f"{key}-{role}"
                self.members[account] = Membership(key, channel, role)
                self.tickets[account] = secrets.token_urlsafe(32)

    def authorize(self, request):
        if time.monotonic() >= self.expires or request.url.query:
            return False
        if any(
            name in request.headers
            for name in (
                "x-company",
                "x-company-id",
                "x-tenant",
                "x-tenant-id",
                "x-channel",
                "x-channel-id",
            )
        ):
            return False
        value = request.headers.get("authorization", "").encode()
        for account, token in self.tickets.items():
            if secrets.compare_digest(value, ("Bearer " + token).encode()):
                member = self.members.get(account)
                if (
                    not member
                    or CHANNELS.get(member.company) != member.channel
                    or member.role not in {"operator", "reader"}
                    or account != f"{member.company}-{member.role}"
                ):
                    return False
                request.state.member = member
                return True
        return False


def private_file(path):
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_uid != os.getuid()
        or path.stat().st_nlink != 1
    ):
        raise ValueError("Arquivo local inválido")


def private(directory: Path, *, root=False):
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    if (
        directory.is_symlink()
        or directory.stat().st_mode & 0o077
        or directory.stat().st_uid != os.getuid()
    ):
        raise ValueError("Diretório privado obrigatório")
    for child in directory.iterdir():
        if root and (child.name in CHANNELS or child.name in {f"witness-{k}" for k in CHANNELS}):
            continue
        private_file(child)


class Switch(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    admission: str = Field(pattern="^[a-f0-9]{64}$")
    paused: bool


def create_companies(directory: Path, settings=None, *, store_factory=CompanyStore):
    private(directory, root=True)
    lease = (directory / "operator.lock").open("a")
    stores = {}
    pumps = {}
    config = configuration() if settings is None else settings
    accounts = Accounts()
    try:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for key in CHANNELS:
            folder = directory / key
            try:
                private(folder)
                witness = directory / f"witness-{key}"
                if witness.exists() or witness.is_symlink():
                    private_file(witness)
                store = store_factory(
                    folder, key, CHANNELS[key], Settings.model_validate(config.get(key))
                )
                pumps[key] = Pump(store, model=MeteredModel(store), sender=CompanyCapture(store))
                stores[key] = store
            except (
                OSError,
                sqlite3.Error,
                ValueError,
                PersistenceUnavailable,
                CommandError,
                SQLAlchemyError,
                SqliteDurabilityError,
            ):
                continue  # Quarantine only this company.
    except Exception:
        lease.close()
        raise

    @asynccontextmanager
    async def lifespan(app):
        with lease:
            for pump in pumps.values():
                pump.thread.start()
            try:
                yield
            finally:
                for pump in pumps.values():
                    pump.stop.set()
                for pump in pumps.values():
                    pump.thread.join()
                    if hasattr(pump.store, "close"):
                        pump.store.close()

    app = surface(lifespan, ORIGIN, accounts.authorize)
    app.state.pumps = pumps
    app.state.accounts = accounts
    app.state.stores = stores

    def scope(request, write=False):
        member = request.state.member
        if not accounts.authorize(request) or request.state.member != member:
            raise HTTPException(401)
        if write and member.role != "operator":
            raise HTTPException(403)
        store = stores.get(member.company)
        if not store or store.channel != member.channel:
            raise HTTPException(503)
        return store

    @app.get("/api/state")
    def state(request: Request):
        store = scope(request)
        return present(request, store.view())

    def present(request, data):
        scope(request)
        member = request.state.member
        return dict(
            data,
            summary=stores[member.company].settings.summary and member.role == "operator",
            company="Empresa " + member.company,
            writable=member.role == "operator",
        )

    @app.post("/api/action")
    def action(request: Request, command: Command):
        store = scope(request, True)
        try:
            with store.journal.lock:
                scope(request, True)
                if command.action == "customer" and (command.review or command.confirmed):
                    raise ValueError()
                return present(request, execute(store, command, datetime.now(UTC)))
        except ValueError:
            raise HTTPException(409, "review_required") from None

    @app.post("/api/automation")
    def automation(request: Request, command: Switch):
        store = scope(request, True)
        try:
            with store.journal.lock:
                scope(request, True)
                store.pause(command.paused, command.admission)
            return state(request)
        except ValueError:
            raise HTTPException(409, "review_required") from None

    @app.get("/api/summary")
    def summary(request: Request):
        store = scope(request, True)
        if not store.settings.summary:
            raise HTTPException(403)
        data = store.view()
        scope(request, True)
        return {
            "received": sum(
                m["author"] == "Cliente" for chat in data["chats"] for m in chat["messages"]
            ),
            "captured": sum(
                m["author"] == "Lívia" for chat in data["chats"] for m in chat["messages"]
            ),
        }

    return app
