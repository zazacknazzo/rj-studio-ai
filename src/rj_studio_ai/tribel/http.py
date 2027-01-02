"""One origin for people. Provider webhooks have a separate listener and trust root."""

import logging
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from rj_studio_ai.livia_pg.google_login import Credential
from rj_studio_ai.livia_pg.identity import Mail

from . import cases, channels, guide, inbox, observe, platform, simulation, surface, team, workspace
from .auth import Login
from .contracts import Access, PlatformKey, Select, Signup, Verify, deny
from .directory import Directory

DEVICE = "__Host-tribel-admin"
MAX_BODY = 256 * 1024
POLICY = (
    "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
    "object-src 'none'; form-action 'self'; script-src 'self'; "
    "connect-src 'self'; frame-src 'self'; "
    "img-src 'self' data:; font-src 'self'; style-src 'self' 'unsafe-inline'; "
    "manifest-src 'self'; worker-src 'self'"
)
GOOGLE_POLICY = (
    "default-src 'none'; base-uri 'none'; frame-ancestors 'self'; "
    "script-src 'self' https://accounts.google.com/gsi/client; "
    "frame-src https://accounts.google.com/gsi/; "
    "connect-src 'self' https://accounts.google.com/gsi/; "
    "style-src 'self' https://accounts.google.com/gsi/style 'unsafe-inline'; "
    "img-src 'self' https://accounts.google.com data:; form-action 'none'"
)


def token(req):
    auth = req.headers.getlist("authorization")
    if len(auth) != 1 or not auth[0].startswith("Bearer ") or len(auth[0]) != 50:
        deny()
    return auth[0][7:]


def ip(req):
    return req.client.host if req.client else "local"


def failure(status=503, detail="Serviço indisponível. Tente de novo em instantes."):
    return JSONResponse(
        {"detail": detail},
        status_code=status,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


class BrowserPolicy:
    def __init__(self, app, origin):
        self.app = app
        self.origin = origin
        self.host = urlsplit(origin).netloc

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            return await self.app(scope, receive, send)
        req = Request(scope)
        post = req.method == "POST"
        if (
            req.headers.getlist("host") != [self.host]
            or scope["query_string"]
            or req.method not in {"GET", "POST", "HEAD"}
            or req.headers.getlist("origin")
            not in ([[self.origin]] if post else [[], [self.origin]])
            or (
                post and req.headers.get("content-type", "").partition(";")[0] != "application/json"
            )
            or req.headers.get("content-encoding")
        ):
            return await failure(403, "Origem ou formato inválido.")(scope, receive, send)
        raw = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            raw.extend(msg.get("body", b""))
            if len(raw) > MAX_BODY or (raw and not post):
                return await failure(413, "Pedido excede o limite.")(scope, receive, send)
            if not msg.get("more_body", False):
                break
        received = False

        async def body():
            nonlocal received
            if received:
                return await receive()
            received = True
            return {"type": "http.request", "body": bytes(raw), "more_body": False}

        started = False

        async def reply(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                google = scope["path"] == "/entrar/google"
                headers = [
                    (b"referrer-policy", b"no-referrer"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"SAMEORIGIN" if google else b"DENY"),
                    (b"cross-origin-opener-policy", b"same-origin-allow-popups"),
                    (b"content-security-policy", (GOOGLE_POLICY if google else POLICY).encode()),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                ]
                if not scope["path"].startswith("/assets/"):
                    headers.append((b"cache-control", b"no-store"))
                message["headers"].extend(headers)
            await send(message)

        try:
            return await self.app(scope, body, reply)
        except Exception as exc:
            # Neither raw database exceptions nor SMTP/credential payloads in ASGI logs.
            logging.getLogger("tribel").error("http.failure code=%s", type(exc).__name__)
            if not started:
                return await failure()(scope, receive, send)
            raise RuntimeError("Interrupção após os cabeçalhos.") from None


def create_app(store, settings, *, deliver=None, keys=None, provider=None, onboarding=None):
    if settings.first_access:
        from .guide_live import LiveGuide

        onboarding = LiveGuide(settings.first_access)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.add_middleware(BrowserPolicy, origin=settings.origin)
    login = Login(store, settings, deliver=deliver, keys=keys)
    directory = Directory(store, settings)

    @app.exception_handler(RequestValidationError)
    async def invalid(req, exc):
        return failure(422, "Confira os campos e tente novamente.")

    @app.exception_handler(HTTPException)
    async def rejected(req, exc):
        if isinstance(exc.detail, str):
            return failure(exc.status_code, exc.detail)
        if (
            exc.status_code == 409
            and isinstance(exc.detail, dict)
            and set(exc.detail) == {"message", "alternatives"}
        ):
            return JSONResponse({"detail": exc.detail}, status_code=409)
        return failure(exc.status_code, "Não foi possível concluir a operação.")

    @app.get("/api/ready")
    def ready():
        with store.control() as db:
            db.execute("SELECT 1")
            return {"ready": True}

    @app.get("/api/login")
    def options():
        result = {"google": bool(settings.google_client_id), "email": bool(login.deliver)}
        if getattr(app.state, "local_guide_lab", False) and settings.origin.startswith(
            "http://127.0.0.1:"
        ):
            result.update(lab=True, email=False)
        return result

    @app.post("/api/login/email")
    def email(req: Request, form: Mail):
        return login.begin(form.email, ip(req))

    @app.post("/api/login/code")
    def code(req: Request, form: Verify):
        return login.finish(form, ip(req))

    @app.post("/api/login/nonce")
    def google_nonce(req: Request):
        return login.google_nonce(ip(req))

    @app.post("/api/login/google")
    def google(req: Request, form: Credential):
        return login.google(form, ip(req))

    @app.post("/api/logout")
    def logout(req: Request):
        return directory.logout(token(req))

    @app.get("/api/tribel/access")
    def platform_access(req: Request):
        with directory.session(token(req), "tribel"):
            return {"available": True}

    @app.get("/api/account")
    def account(req: Request):
        info = directory.home(token(req), req.cookies.get(DEVICE))
        if settings.first_access:
            info["verticals"] = [v for v in info["verticals"] if v["code"] == "beleza"]
        if onboarding and guide.eligible(info):
            info["guideLive"] = bool(settings.first_access)
            info["guide"] = True
        return info

    @app.post("/api/account/signup")
    def signup(req: Request, form: Signup):
        if settings.first_access and (
            form.vertical != "beleza" or guide.eligible(directory.home(token(req)))
        ):
            raise HTTPException(403, "Conclua o primeiro acesso pela conversa.")
        return directory.signup(token(req), form)

    @app.post("/api/account/enter")
    def select(req: Request, form: Select):
        return directory.select(token(req), form)

    @app.post("/api/account/tribel")
    def admin(req: Request, form: PlatformKey, response: Response):
        result, issued = directory.admin(token(req), form, ip(req), req.cookies.get(DEVICE))
        if issued:
            response.set_cookie(
                DEVICE, issued, max_age=30 * 86400, secure=True, httponly=True, samesite="strict"
            )
        return result

    @app.post("/api/tribel/forget")
    def forget(req: Request, response: Response):
        result = directory.forget(token(req))
        response.delete_cookie(DEVICE, secure=True, httponly=True, samesite="strict")
        return result

    @app.post("/api/leave")
    def leave(req: Request):
        return directory.leave(token(req))

    @app.get("/api/team")
    def roster(req: Request):
        return directory.team(token(req))

    @app.post("/api/team")
    def grant(req: Request, form: Access):
        return directory.grant(token(req), form)

    @app.get("/api/context")
    def context(req: Request):
        with directory.access(token(req)) as (_, member):
            result = dict(
                company=member.name,
                role=member.role,
                modules=sorted(member.modules),
                vertical=member.vertical,
                segment=member.vertical_name,
            )
            if onboarding and onboarding.active(member):
                result["guideLive"] = bool(settings.first_access)
                result["guide"] = True
            if member.preview:
                result.update(preview=True)
            if member.role != "agenda":
                result.update(plan=member.plan_name, state=member.state)
            return result

    if onboarding:
        guide.install(app, directory, token, onboarding)
    surface.install(app)
    workspace.install(app, directory, token)
    cases.install(app, directory, token)
    platform.install(app, directory, token, onboarding if settings.first_access else None)
    observe.install(app, directory, token)
    channels.install(app, directory, token, provider)
    inbox.install(app, directory, token)
    simulation.install(app, directory, token)
    team.install(app, directory, token)
    return app
