"""S3 composition. Only local synthetic channels, never configurable URLs."""

import fcntl
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, Request

from rj_studio_ai.persistence import PersistenceUnavailable

from . import surface
from .state import LocalStore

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


def private(directory: Path):
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    if (
        directory.is_symlink()
        or directory.stat().st_mode & 0o077
        or directory.stat().st_uid != os.getuid()
    ):
        raise ValueError("Diretório privado obrigatório")
    for child in directory.iterdir():
        if (
            child.is_symlink()
            or child.stat().st_uid != os.getuid()
            or (not child.is_file() or child.stat().st_nlink != 1)
            and not (child.is_dir() and child.name in CHANNELS)
        ):
            raise ValueError("Arquivo local inválido")


def create_companies(directory: Path):
    private(directory)
    lease = (directory / "operator.lock").open("a")
    stores = {}
    accounts = Accounts()
    try:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for key in CHANNELS:
            folder = directory / key
            try:
                private(folder)
                stores[key] = LocalStore(folder)
            except (OSError, sqlite3.Error, ValueError, PersistenceUnavailable):
                continue  # Quarantine only this company.
    except Exception:
        lease.close()
        raise

    @asynccontextmanager
    async def lifespan(app):
        with lease:
            yield

    app = surface(lifespan, ORIGIN, accounts.authorize)
    app.state.accounts = accounts
    app.state.stores = stores

    def scope(request, write=False):
        member = request.state.member
        if write and member.role != "operator":
            raise HTTPException(403)
        store = stores.get(member.company)
        if not store:
            raise HTTPException(503)
        return store

    @app.get("/api/state")
    def state(request: Request):
        store = scope(request)
        member = request.state.member
        return dict(
            store.view(), company="Empresa " + member.company, writable=member.role == "operator"
        )

    return app
