"""Authenticated, loopback-only Portuguese console for real WhatsApp operations."""

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from rj_studio_ai.console_runtime import ConsoleOperationError, ConsoleRuntime
from rj_studio_ai.knowledge_versions import (
    KnowledgeConflict,
    ReviewScores,
    canonical,
    stage_tally_services,
    tally_proposals,
    utcnow,
)

ASSETS = Path(__file__).with_name("console_assets")


class ReplyReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conversation_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    message_id: int = Field(ge=1)
    rating: Literal["good", "bad", "correction"]
    ideal: str = Field(default="", max_length=1600)
    note: str = Field(default="", max_length=800)
    scores: ReviewScores = Field(default_factory=ReviewScores)


def create_console_app(runtime=None):
    if runtime is None:
        repo = Path(os.environ.get("LIVIA_REPO_ROOT", Path(__file__).resolve().parents[2]))
        source = Path(os.environ.get("LIVIA_RUNTIME_SOURCE", repo))
        directory = Path(os.environ.get("LIVIA_CONSOLE_STATE", repo / ".local/console"))
        if os.environ.get("YCLOUD_RUNTIME_CONFIG"):
            from rj_studio_ai.ycloud_console import ProviderConsoleRuntime

            runtime = ProviderConsoleRuntime(repo, source, directory)
        else:
            runtime = ConsoleRuntime(repo, source, directory)
    sessions, bootstraps = {}, {}
    login_attempts = defaultdict(list)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            runtime.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.runtime = runtime
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"]
    )

    @app.exception_handler(ConsoleOperationError)
    @app.exception_handler(KnowledgeConflict)
    async def controlled_error(request, error):
        return JSONResponse({"error": str(error)}, status_code=409)

    @app.exception_handler(ValidationError)
    async def validation_error(request, error):
        # Pydantic errors can contain whole submitted fields; never return inputs.
        return JSONResponse({"error": "invalid_or_unapproved_knowledge_document"}, status_code=422)

    @app.middleware("http")
    async def security(request, call_next):
        headers = request.scope["headers"]
        protected = {
            b"host",
            b"origin",
            b"content-type",
            b"content-length",
            b"authorization",
            b"cookie",
            b"x-livia-csrf",
        }
        seen = set()
        for key, _ in headers:
            if key in protected and key in seen:
                return JSONResponse({"error": "duplicate_security_header"}, status_code=400)
            seen.add(key)
        if len(headers) > 100 or sum(len(k) + len(v) for k, v in headers) > 16384:
            return JSONResponse({"error": "headers_too_large"}, status_code=431)
        if request.client and request.client.host not in {"127.0.0.1", "::1", "testclient"}:
            return JSONResponse({"error": "local_access_required"}, status_code=403)
        path = request.url.path
        if path.startswith("/admin/"):
            if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
                return JSONResponse({"error": "same_origin_required"}, status_code=403)
            if request.method not in {"GET", "HEAD"}:
                origin = request.headers.get("origin")
                if origin != f"{request.url.scheme}://{request.headers.get('host')}":
                    return JSONResponse({"error": "same_origin_required"}, status_code=403)
                if request.headers.get("content-type", "").split(";", 1)[0] != "application/json":
                    return JSONResponse({"error": "json_required"}, status_code=415)
                body = bytearray()
                async for chunk in request.stream():
                    body.extend(chunk)
                    if len(body) > 600_000:
                        return JSONResponse({"error": "request_too_large"}, status_code=413)
                request._body = bytes(body)
            if path != "/admin/login":
                token = request.cookies.get("livia_console", "")
                session = sessions.get(hashlib.sha256(token.encode()).hexdigest())
                if session is None or session["until"] < monotonic():
                    return JSONResponse(
                        {"error": "administrative_session_required"}, status_code=401
                    )
                if request.method not in {"GET", "HEAD"} and not hmac.compare_digest(
                    request.headers.get("x-livia-csrf", ""), session["csrf"]
                ):
                    return JSONResponse({"error": "csrf_required"}, status_code=403)
                request.state.admin = session
        try:
            response = await call_next(request)
        except (sqlite3.Error, OSError):
            response = JSONResponse({"error": "private_storage_unavailable"}, status_code=503)
        response.headers.update(
            {
                "Cache-Control": "no-store, private, max-age=0",
                "Pragma": "no-cache",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; "
                "style-src 'self'; "
                "img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; "
                "base-uri 'none'; form-action 'self'; object-src 'none'",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            }
        )
        return response

    @app.get("/health")
    def health():
        return {"console": "ok"}

    @app.post("/local/open")
    def open_console(request: Request):
        if request.headers.get("origin") or not hmac.compare_digest(
            request.headers.get("authorization", ""),
            "Bearer " + runtime.values["WAHA_OPERATOR_TOKEN"],
        ):
            raise HTTPException(403, "local_launcher_authentication")
        now = monotonic()
        bootstraps.clear()
        code = secrets.token_urlsafe(32)
        bootstraps[hashlib.sha256(code.encode()).hexdigest()] = now + 120
        return {"code": code}

    @app.post("/admin/login")
    async def login(request: Request):
        host = request.client.host
        now = monotonic()
        login_attempts[host] = [t for t in login_attempts[host] if now - t < 60]
        if len(login_attempts[host]) >= 5:
            raise HTTPException(429, "login_rate_limited")
        login_attempts[host].append(now)
        data = await request.json()
        code = data.get("code", "")
        if not isinstance(code, str) or len(code) > 100:
            raise HTTPException(401, "login_code_invalid")
        until = bootstraps.pop(hashlib.sha256(code.encode()).hexdigest(), 0)
        if until < now:
            raise HTTPException(401, "login_code_expired")
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        sessions[hashlib.sha256(token.encode()).hexdigest()] = {
            "csrf": csrf,
            "until": now + 8 * 3600,
        }
        result = JSONResponse({"csrf": csrf})
        result.set_cookie(
            "livia_console", token, httponly=True, samesite="strict", max_age=8 * 3600, path="/"
        )
        return result

    @app.get("/admin/session")
    def session(request: Request):
        return {"csrf": request.state.admin["csrf"]}

    @app.post("/admin/logout")
    def logout(request: Request):
        token = request.cookies.get("livia_console", "")
        sessions.pop(hashlib.sha256(token.encode()).hexdigest(), None)
        r = JSONResponse({"logged_out": True})
        r.delete_cookie("livia_console")
        return r

    @app.get("/")
    def index():
        return FileResponse(ASSETS / "index.html", media_type="text/html")

    @app.get("/assets/{name}")
    def asset(name: str):
        if name not in {"console.css", "console.js"}:
            raise HTTPException(404)
        return FileResponse(ASSETS / name)

    @app.get("/admin/summary")
    def summary():
        return runtime.summary()

    @app.get("/admin/providers")
    def providers():
        if not hasattr(runtime, "providers"):
            return {"selected": "waha", "providers": []}
        return runtime.providers()

    @app.post("/admin/providers/select")
    async def select_provider(request: Request):
        if not hasattr(runtime, "select_provider"):
            raise HTTPException(409, "provider_management_unavailable")
        return runtime.select_provider((await request.json()).get("provider"))

    @app.get("/admin/qr")
    def qr():
        return Response(runtime.qr(), media_type="image/png")

    @app.post("/admin/action/{action}")
    async def action(action: str, request: Request):
        import anyio

        data = await request.json()
        if action in {
            "connect",
            "reconnect",
            "disconnect",
            "test",
            "pause",
            "emergency",
            "activate",
            "resume",
        }:
            revision = runtime.operation_revision
            if action in {"activate", "resume"} and (
                type(data.get("operation_revision")) is not int
                or data["operation_revision"] != revision
                or data.get("confirmed_scope") != runtime.scope
            ):
                raise ConsoleOperationError("activation_cancelled_by_operator")

            def run():
                if action in {"connect", "reconnect"}:

                    def fn():
                        return runtime.connect(reconnect=action == "reconnect")
                elif action == "disconnect":
                    fn = runtime.disconnect
                elif action == "test":
                    fn = runtime.verify
                elif action in {"pause", "emergency"}:

                    def fn():
                        return runtime.pause(emergency=action == "emergency")
                else:

                    def fn():
                        return runtime.activate(
                            authorize_window=data.get("authorize_window") is True,
                            acknowledge_joint_rollback=data.get("acknowledge_joint_rollback")
                            is True,
                            expected_operation_revision=revision,
                        )

                if action in {"emergency", "pause"}:
                    return fn()
                with runtime.lock:
                    return fn()

            return await anyio.to_thread.run_sync(run)
        raise HTTPException(404, "action_not_found")

    @app.post("/admin/configure")
    async def configure(request: Request):
        import anyio

        data = await request.json()
        if data.get("confirmed") is not True:
            raise HTTPException(409, "explicit_account_scope_confirmation_required")
        return await anyio.to_thread.run_sync(
            lambda: runtime.configure(
                data["phone"],
                data["participant"],
                data["mode"],
                acknowledge_joint_rollback=data.get("acknowledge_joint_rollback") is True,
            )
        )

    @app.post("/admin/persistent-policy")
    async def persistent_policy(request: Request):
        import anyio

        data = await request.json()
        if (
            data.get("confirmed") is not True
            or data.get("acknowledge_joint_rollback") is not True
            or data.get("persistent_operation_authorized") is not True
        ):
            raise HTTPException(409, "explicit_persistent_scope_authorization_required")

        def run():
            with runtime.lock:
                return runtime.authorize_persistent(
                    caps=data.get("caps"),
                    confirmed_scope=data.get("confirmed_scope"),
                    acknowledge_joint_rollback=True,
                    persistent_operation_authorized=True,
                    expected_operation_revision=data.get("operation_revision"),
                )

        return await anyio.to_thread.run_sync(run)

    @app.post("/admin/monthly-budget")
    async def monthly_budget(request: Request):
        import anyio

        data = await request.json()
        return await anyio.to_thread.run_sync(
            lambda: runtime.configure_monthly_budget(
                confirmed_scope=data.get("confirmed_scope"),
                operation_revision=data.get("operation_revision"),
            )
        )

    @app.get("/admin/conversations")
    def conversations():
        return runtime.conversations()

    @app.get("/admin/conversations/{conversation_id}")
    def messages(conversation_id: str):
        return {
            "messages": runtime.messages(conversation_id),
            "automation": runtime.backend("ops/conversations/" + conversation_id),
        }

    @app.post("/admin/conversations/{conversation_id}/{operation}")
    async def conversation_operation(conversation_id: str, operation: str, request: Request):
        if not re.fullmatch(r"[a-f0-9]{32}", conversation_id):
            raise HTTPException(404)
        data = await request.json()
        if operation == "release-handoff":
            if data.get("confirmed") is not True:
                raise HTTPException(409, "handoff_release_confirmation_required")
            return runtime.backend(
                f"ops/conversations/{conversation_id}/release-handoff",
                payload={
                    "revision": data.get("revision"),
                    "episode": data.get("episode"),
                    "confirmed": True,
                },
            )
        if operation not in {"pause", "resume"}:
            raise HTTPException(404)
        return runtime.backend(
            f"ops/conversations/{conversation_id}/{operation}",
            payload={"operation_id": uuid4().hex, "revision": data["revision"]},
        )

    @app.get("/admin/reconciliation")
    def reconciliation():
        return runtime.pending_reconciliations()

    @app.post("/admin/reconciliation/{delivery_id}")
    async def reconcile(delivery_id: int, request: Request):
        import anyio

        data = await request.json()
        if data.get("confirmed") is not True:
            raise HTTPException(409, "reconciliation_confirmation_required")
        if getattr(runtime, "selected_provider", None) == "ycloud":
            return await anyio.to_thread.run_sync(
                lambda: runtime.reconcile(
                    delivery_id,
                    provider_message_id=data.get("provider_message_id"),
                    control_revision=data.get("control_revision"),
                )
            )
        return await anyio.to_thread.run_sync(lambda: runtime.reconcile(delivery_id))

    def record_feedback(data):
        scope = runtime.scope
        if scope in {"unconfigured", "ycloud-unavailable"}:
            raise ConsoleOperationError("review_scope_unavailable")
        # Validate ownership against the selected Conversation and active scope.
        rows = runtime.messages(data["conversation_id"])
        if type(data.get("message_id")) is not int or not any(
            r["id"] == data["message_id"]
            and r["direction"] == "outbound"
            and r.get("source") != "human"
            for r in rows
        ):
            raise HTTPException(404, "reply_not_found")
        index, reply = next(
            (index, row) for index, row in enumerate(rows) if row["id"] == data["message_id"]
        )
        preceding = rows[:index]
        original = next((r for r in preceding if r["id"] == reply.get("reply_to")), None)
        # Freeze the evidence now: a later publication, retention purge or trace
        # update must not silently change what the operator reviewed. This stays
        # in the private intelligence database and is never approved Knowledge.
        evidence = {
            "schema_version": 1,
            "input": None if original is None else original["body"],
            "response": reply["body"],
            "reply_to": reply.get("reply_to"),
            "delivery": reply.get("delivery"),
            "trace": reply.get("trace"),
            "observed_history": [
                {key: row.get(key) for key in ("id", "direction", "body", "delivery", "source")}
                for row in preceding[-20:]
            ],
            "context_kind": "bounded_console_history_not_exact_model_prompt",
            "context_truncated": len(preceding) > 20 or len(rows) >= 200,
            "requires_sanitization_before_sharing": True,
        }
        try:
            runtime.versions.feedback(
                scope,
                data["message_id"],
                data["rating"],
                data.get("ideal", ""),
                data.get("note", ""),
                evidence=evidence,
                scores=data.get("scores"),
            )
        except (TypeError, ValueError):
            raise HTTPException(422, "invalid_reply_review") from None
        return {"saved": True, "knowledge_changed": False}

    @app.post("/admin/feedback")
    async def feedback(request: Request):
        try:
            data = ReplyReviewInput.model_validate(await request.json()).model_dump()
        except (TypeError, ValueError):
            raise HTTPException(422, "invalid_reply_review") from None
        # Provider cutover and account configuration use the same lock. A reply
        # must not be read from one provider and reviewed under another scope.
        with runtime.lock:
            return record_feedback(data)

    @app.get("/admin/regressions")
    def regressions():
        return JSONResponse(
            {
                "kind": "human_review_regression_candidates",
                "not_trusted_knowledge": True,
                "contains_private_conversation_content": True,
                "requires_sanitization_before_sharing": True,
                "not_an_automatic_eval_verdict": True,
                "cases": runtime.versions.regressions(runtime.scope),
            },
            headers={"Content-Disposition": 'attachment; filename="regressoes-livia.json"'},
        )

    @app.get("/admin/reviews")
    def reviews():
        return JSONResponse(
            {
                "kind": "human_reply_reviews",
                "contains_private_conversation_content": True,
                "requires_sanitization_before_sharing": True,
                "not_trusted_knowledge": True,
                "score_scale": {"minimum": 1, "maximum": 5, "unscored": None},
                "reviews": runtime.versions.reviews(runtime.scope),
            },
            headers={"Content-Disposition": 'attachment; filename="avaliacoes-livia.json"'},
        )

    @app.get("/admin/knowledge")
    def knowledge():
        return {"active": runtime.versions.get(), "versions": runtime.versions.list()}

    @app.get("/admin/knowledge/{version}")
    def knowledge_version(version: int, against: int | None = None):
        return {
            "snapshot": runtime.versions.get(version),
            "diff": runtime.versions.diff(version, against=against),
            "compared_with": runtime.versions.get(against)["id"],
        }

    @app.post("/admin/knowledge/save")
    async def save_knowledge(request: Request):
        data = await request.json()
        return runtime.versions.save(
            data["document"],
            base=data["base"],
            actor=data.get("actor", "operador-local"),
            note=data.get("note", ""),
        )

    @app.post("/admin/knowledge/publish")
    async def publish_knowledge(request: Request):
        data = await request.json()
        if data.get("confirmed") is not True:
            raise HTTPException(409, "explicit_publication_approval_required")
        # Stop work before switching the source. In-flight work retains its pinned
        # version and exact body binding; publication does not recall HTTP.
        runtime.pause()
        result = runtime.versions.publish(
            data["version"],
            revision=data["revision"],
            actor=data["actor"],
            approve_ids=data.get("approve_ids", []),
            rollback=data.get("rollback", False),
        )
        return {**result, "automation_paused": True}

    @app.get("/admin/imports")
    def imports():
        with runtime.versions.connect() as c:
            return [
                {**dict(r), "proposals": json.loads(r["proposals"])}
                for r in c.execute("SELECT * FROM imports ORDER BY created_at DESC LIMIT 30")
            ]

    @app.post("/admin/imports/tally")
    async def import_tally(request: Request):
        data = await request.json()
        map_path = (
            runtime.repo / "knowledge/tally_import_map.json" if hasattr(runtime, "repo") else None
        )
        mapping = json.loads(map_path.read_text()) if map_path and map_path.exists() else None
        proposals = tally_proposals(data, runtime.versions.get()["document"], mapping)
        digest = hashlib.sha256(canonical(data).encode()).hexdigest()
        with runtime.versions.connect() as c:
            c.execute(
                "INSERT OR IGNORE INTO imports VALUES(?,?,?,?)",
                (digest, utcnow(), "https://tally.so/r/8NQPEk", canonical(proposals)),
            )
        return {"digest": digest, "proposals": proposals, "published": False}

    @app.post("/admin/imports/{digest}/stage-services")
    def stage_services(digest: str):
        with runtime.versions.connect() as c:
            row = c.execute("SELECT proposals FROM imports WHERE digest=?", (digest,)).fetchone()
        if row is None:
            raise HTTPException(404, "import_not_found")
        return stage_tally_services(runtime.versions, json.loads(row[0]))

    return app
