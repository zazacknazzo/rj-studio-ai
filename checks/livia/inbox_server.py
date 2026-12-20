"""Private launcher for synthetic data only."""

import os
import secrets
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.testclient import TestClient
from inbox_lab import attach, setup

from rj_studio_ai.livia_pg import app, cluster, inbox

if __name__ != "__main__" or os.getenv("LIVIA_PG_TEST") != "1":
    raise RuntimeError("Isolated lab only")
os.umask(0o077)
cluster.LOCAL.update(host="127.0.0.1", port=59531)
origin = app.ORIGIN = "http://127.0.0.1:59631"
folder = cluster.ROOT / "ux31-lab"
if folder.is_symlink():
    raise PermissionError()
folder.mkdir(exist_ok=True, mode=0o700)
if folder.stat().st_mode & 0o077:
    raise PermissionError()
root = folder / "accounts"
private = folder / "testonly"
if not private.exists():
    private.write_text(secrets.token_urlsafe(24))
pwd = private.read_text()
pilot = app.create_app(root)
real_read = inbox.read
approved = {"key": None}


def preview(company, member, query):
    def review(key):
        if company.profile.name != "Aurora" or approved.get("key", key) != key:
            return None
        approved["key"] = key
        return inbox.ReviewedSuggestion(
            key,
            "approved",
            "Confira se há horário disponível no sábado de manhã.",
            "Vou conferir a disponibilidade de sábado de manhã pra você. "
            "Tem algum horário que seria melhor?",
        )

    result = real_read(company, member, query, reviewer=review if query.conversation else None)
    # The example starts after simulated takeover. Opening a thread never assigns it.
    mine = query.conversation is not None and query.conversation == approved.get("example")
    if not query.conversation and member["role"] == "operator":
        for item in result.get("items", []):
            item["example_assigned"] = item["id"] == approved.get("example")
    return dict(result, lab=True, example_assigned=mine)


inbox.read = preview


@asynccontextmanager
async def lifespan(server):
    with TestClient(pilot, base_url=origin, headers={"Origin": origin}) as client:
        setup(client, root, pwd)
        with attach(pilot, folder / "channels") as channels:
            # Bind the reviewed example to the original turn before any browser action.
            store = channels["Aurora"].pg.gate.store
            first = real_read(
                store,
                dict(company=store.channel.removeprefix("simulation-"), role="operator"),
                inbox.Query(search="0101"),
            )
            if first["items"] and first["items"][0]["preview"] == (
                "E se fosse sábado de manhã, daria certo?"
            ):
                with channels["Aurora"]._connect() as db:
                    # This synthetic turn already has a delivery. Complete it before
                    # the pause trigger suppresses any remaining unprocessed turns.
                    db.execute(
                        "UPDATE message_processing SET state='completed' "
                        "WHERE state='retryable' AND inbound_message_id IN ("
                        "SELECT in_reply_to_message_id FROM messages "
                        "JOIN conversation_operation_ids USING(conversation_id) "
                        "WHERE opaque_id=? AND direction='outbound')",
                        (first["items"][0]["id"],),
                    )
                    db.execute(
                        "INSERT INTO conversation_automation_controls "
                        "SELECT conversation_id, 'test-sender', 1, 1, now()::text, NULL "
                        "FROM conversation_operation_ids WHERE opaque_id=? "
                        "ON CONFLICT DO NOTHING",
                        (first["items"][0]["id"],),
                    )
                approved.clear()
                approved["example"] = first["items"][0]["id"]
                preview(
                    store,
                    dict(company=store.channel.removeprefix("simulation-"), role="operator"),
                    inbox.Query(conversation=first["items"][0]["id"]),
                )
            server.state.client = client
            yield


outer = FastAPI(lifespan=lifespan, openapi_url=None)


@outer.middleware("http")
async def guard(req, call_next):
    if (
        req.headers.get("host") != "127.0.0.1:59631"
        or req.headers.get("origin", origin) != origin
        or req.url.query
    ):
        return Response(status_code=403)
    if req.url.path not in (
        "/",
        "/lab",
        "/lab.js",
        "/api/inbox",
        "/inbox.html",
        "/inbox.css",
        "/inbox.js",
        "/ui.js",
        "/livia.svg",
        "/health",
    ):
        return Response(status_code=404)
    r = await call_next(req)
    r.headers["Cache-Control"] = "no-store"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    return r


@outer.get("/health")
def health():
    return Response("homologacao-31")


@outer.get("/")
def index():
    return HTMLResponse(
        '<meta charset="utf-8"><p>Carregando a homologação local da Lívia…</p>'
        '<script src="/lab.js"></script>'
    )


@outer.get("/lab.js")
def js():
    return Response(
        """(async()=>{
    const mode=location.hash==='#reader'?'reader':'operator';
    const r=await fetch("/lab",{method:"POST",
        headers:{"Content-Type":"application/json"},body:JSON.stringify({mode})});
    if(!r.ok){
      document.querySelector("p").textContent="Aguarde um minuto e recarregue a página.";return}
    sessionStorage.removeItem("livia.drafts");
    sessionStorage.setItem('livia.pilot',(await r.json()).token);
    location.replace("/inbox.html#conversas");
    })()""",
        media_type="application/javascript",
    )


@outer.post("/lab")
async def lab(request: Request):
    if request.headers.get("origin") != origin:
        return Response(status_code=403)
    mode = (await request.json()).get("mode")
    if mode not in ("reader", "operator"):
        return Response(status_code=403)
    client = outer.state.client
    result = client.post("/api/login", json=dict(email=mode + "@aurora.test", password=pwd))
    if result.status_code != 200:
        return Response(status_code=403)
    return JSONResponse({"token": result.json()["token"]})


outer.mount("/", pilot)
uvicorn.run(outer, host="127.0.0.1", port=59631, access_log=False, proxy_headers=False)
