"""Local composition for the pilot. The browser cannot select any database or gateway."""

import fcntl
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from rj_studio_ai.livia_local import ASSETS
from rj_studio_ai.livia_local.companies import Switch
from rj_studio_ai.livia_local.company_store import CompanyCapture, Settings
from rj_studio_ai.livia_local.pipeline import Command, Pump, execute
from rj_studio_ai.persistence import PersistenceUnavailable

from . import identity
from .cluster import credentials, provision_db
from .simulation import Simulator
from .store import PgStore
from .studio import Change, IntegrationSettings, Published, integrations, migrate_studio

ORIGIN = "http://127.0.0.1:4185"
FAILURES = (psycopg.Error, PersistenceUnavailable, OSError, sqlite3.Error)


def create_app(root: Path):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise PermissionError()
    lease = (root / "operator.lock").open("a")
    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    pumps = {}

    def usage(key):
        if key not in pumps:
            return None
        store = pumps[key].store
        with store.journal.lock:
            if not store.running:
                return None
            return dict(used=store.used, paused=bool(store.paused), revision=store.revision)

    def provision(company, *, create=False, boot=False):
        key = company["key"]
        settings = Settings(
            tone="adaptavel", closing=18, limit=company["limit"], summary=company["summary"]
        )
        if boot or create:
            if boot:
                credentials(root, key)
            dsn = provision_db(root, key, migrate_studio)
            store = PgStore(dsn, root / key, key, "simulation-" + key, settings)
            try:
                store.profile = Published(store, company["name"], create)
                if create and company["paused"]:
                    store.pause(True, store.admission())
                pump = Pump(store, model=Simulator(store), sender=CompanyCapture(store))
                pumps[key] = pump
                if not boot:
                    pump.thread.start()
            except BaseException:
                store.close()
                raise
        else:
            store = pumps[key].store
            with store.journal.lock:
                if (
                    store.revision != company["expected_pause_revision"]
                    or bool(store.paused) != company["expected_paused"]
                ):
                    raise HTTPException(409)
                if settings.limit <= store.used:
                    with store._connect() as db:
                        store.suppress_waiting(db)
                if store.paused != company["paused"]:
                    store.pause(company["paused"], store.admission())
                store.settings = settings
                store.profile.name = company["name"]

    accounts = identity.Identity(
        provision_db(root, "control", identity.migrate), root, provision, usage
    )
    accounts.bootstrap()
    for company in accounts.companies():
        try:
            provision(company, boot=True)
        except (*FAILURES, ValueError, TypeError):
            continue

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
                    pump.store.close()

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.state.pumps = pumps
    app.include_router(accounts.router)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Revise os campos e os limites de tamanho."}, 422)

    @app.middleware("http")
    async def guard(request, call_next):
        h = request.headers
        if (
            any(
                len(h.getlist(k)) > 1
                for k in ("host", "authorization", "content-length", "content-type", "origin")
            )
            or "http://" + h.get("host", "") != ORIGIN
            or request.url.query
            or request.method not in ("GET", "POST")
            or h.get("origin", ORIGIN) != ORIGIN
        ):
            return Response(status_code=403)
        if request.method == "POST":
            if (
                h.get("origin") != ORIGIN
                or h.get("content-type", "").split(";")[0] != "application/json"
            ):
                return Response(status_code=403)
            size = h.get("content-length", "")
            limit = 512000 if request.url.path == "/api/config" else 8192
            if (
                "transfer-encoding" in h
                or not size.isdecimal()
                or len(size) > 6
                or int(size) > limit
            ):
                return Response(status_code=413)
        try:
            response = await call_next(request)
        except FAILURES:
            response = Response(status_code=503)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "frame-ancestors 'none'",
            }
        )
        return response

    @contextmanager
    def access(request, write=False):
        member = accounts.authorize(request, write)
        key = member["company"]
        pump = pumps.get(key)
        if not pump or pump.store.channel != "simulation-" + key:
            raise HTTPException(503)
        with pump.store.journal.lock, accounts._connect() as db:
            # Keep both membership and session stable until this command has committed.
            pinned = db.execute(
                "SELECT a.email,a.role,a.company FROM sessions s JOIN accounts a USING(email) "
                "WHERE token_hash=%s AND boot=%s AND expires>now() AND active FOR SHARE",
                (identity._token(request), accounts.boot),
            ).fetchone()
            if pinned != member:
                raise HTTPException(401)
            yield pump.store, member

    def present(store, member, data):
        writable = member["role"] == "operator"
        data["reviews"]["conexoes"].extend(
            [
                ["Consumo local", "R$ 0,00 · respostas simuladas, sem cobrança."],
                ["Modelo e áudio reais", "Sem credenciais vinculadas · conexão não testada."],
                ["Autorização externa", "Desativada · nenhum envio permitido."],
                ["Última confirmação externa", "Sem evidência de operação real."],
            ]
        )
        return dict(
            data,
            summary=writable and store.settings.summary,
            writable=writable,
            company=store.profile.name,
            configRevision=store.profile.revision,
            integrations=integrations(store),
        )

    @app.get("/api/state")
    def state(request: Request):
        with access(request) as (store, member):
            return present(store, member, store.view())

    @app.post("/api/action")
    def action(request: Request, command: Command):
        now = datetime.now(UTC)
        with access(request, True) as (store, member):
            if command.action == "customer" and (command.review or command.confirmed):
                raise HTTPException(409)
            try:
                return present(store, member, execute(store, command, now))
            except ValueError:
                raise HTTPException(409) from None

    @app.post("/api/automation")
    def automation(request: Request, command: Switch):
        with access(request, True) as (store, member):
            try:
                store.pause(command.paused, command.admission)
            except ValueError:
                raise HTTPException(409) from None
            return present(store, member, store.view())

    @app.get("/api/summary")
    def summary(request: Request):
        with access(request, True) as (store, _):
            if not store.settings.summary:
                raise HTTPException(403)
            authors = [m["author"] for c in store.view()["chats"] for m in c["messages"]]
            return dict(received=authors.count("Cliente"), captured=authors.count("Lívia"))

    @app.post("/api/integrations")
    def update_integrations(request: Request, form: IntegrationSettings):
        with access(request, True) as (store, member):
            integrations(store, form)
            return present(store, member, store.view())

    @app.get("/api/config")
    def config(request: Request):
        with access(request) as (store, _), store._connect() as db:
            return store.profile.read(db)

    @app.post("/api/config")
    def update(request: Request, form: Change):
        with access(request, True) as (store, member):
            return store.profile.change(member["email"], form)

    @app.get("/s1/style.css")
    def style():
        return FileResponse(ASSETS / "style.css")

    app.mount("/", StaticFiles(directory=ASSETS.parent / "pilot", html=True))
    return app
