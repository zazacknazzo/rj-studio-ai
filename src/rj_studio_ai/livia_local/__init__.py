"""Standalone synthetic operator surface. Never mount on a provider app."""

import fcntl
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response

from rj_studio_ai.persistence import PersistenceUnavailable

from .pipeline import Command, Pump, execute
from .state import LocalStore

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "preview/livia"
ORIGIN = "http://127.0.0.1:4183"


def create_app(directory: Path):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or directory.stat().st_mode & 0o077:
        raise ValueError("Diretório local deve ser privado")
    lease = (directory / "operator.lock").open("a")
    try:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lease.close()
        raise
    store = LocalStore(directory)

    pump = Pump(store)

    @asynccontextmanager
    async def lifespan(app):
        with lease:
            pump.thread.start()
            try:
                yield
            finally:
                pump.stop.set()
                pump.thread.join()

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.state.model = pump.model
    app.state.ticket = secrets.token_urlsafe(32)
    expires = time.monotonic() + 8 * 3600

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if "http://" + request.headers.get("host", "") != ORIGIN:
            return Response(status_code=403)
        if request.method != "GET" and request.headers.get("origin") != ORIGIN:
            return Response(status_code=403)
        if request.url.path.startswith("/api/"):
            auth = request.headers.get("authorization", "").encode()
            if time.monotonic() >= expires or not secrets.compare_digest(
                auth, ("Bearer " + app.state.ticket).encode()
            ):
                return Response(status_code=401)
        try:
            response = await call_next(request)
        except (sqlite3.Error, PersistenceUnavailable):
            return Response(status_code=503)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "frame-ancestors 'none'",
            }
        )
        return response

    @app.get("/")
    def index():
        html = (ASSETS / "index.html").read_text()
        return HTMLResponse(
            html.replace("connect-src 'none'", "connect-src 'self'").replace(
                "<body>", '<body data-integrated="true">'
            )
        )

    @app.get("/{asset}")
    def static(asset: str):
        if asset not in {"app.js", "style.css", "integrated.js"}:
            return Response(status_code=404)
        return FileResponse(ASSETS / asset)

    @app.get("/api/state")
    def state():
        return store.view()

    @app.post("/api/action")
    def action(command: Command):
        source = datetime.now(UTC)
        try:
            return execute(store, command, source)
        except ValueError:
            raise HTTPException(409, "review_required") from None

    return app
