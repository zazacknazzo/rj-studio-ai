"""Private launcher for synthetic data only."""

import os
import secrets
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.testclient import TestClient
from inbox_lab import attach, setup
from inbox_rehearsal import Rehearsal

from rj_studio_ai.livia_pg import app, cluster

if __name__ != "__main__" or os.getenv("LIVIA_PG_TEST") != "1":
    raise RuntimeError("Isolated lab only")
os.umask(0o077)
cluster.LOCAL.update(host="127.0.0.1", port=59533)
origin = app.ORIGIN = "http://127.0.0.1:59633"
folder = cluster.ROOT / "ux31-cp3"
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
lab = Rehearsal()
pilot = app.create_app(root, rehearsal=lab)


@asynccontextmanager
async def lifespan(server):
    with TestClient(pilot, base_url=origin, headers={"Origin": origin}) as client:
        setup(client, root, pwd)
        with attach(pilot, folder / "channels") as channels:
            lab.prepare(channels["Aurora"])
            server.state.client = client
            yield


outer = FastAPI(lifespan=lifespan, openapi_url=None)


@outer.middleware("http")
async def guard(req, call_next):
    if (
        req.headers.get("host") != "127.0.0.1:59633"
        or req.headers.get("origin", origin) != origin
        or req.url.query
    ):
        return Response(status_code=403)
    if req.url.path not in (
        "/",
        "/lab",
        "/lab.js",
        "/api/inbox",
        "/api/inbox/control",
        "/api/inbox/receipt",
        "/inbox.html",
        "/inbox.css",
        "/design.css",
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
    return Response("homologacao-cp3")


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
    if(!["","#bia","#reader"].includes(location.hash)){
      document.querySelector("p").innerHTML='Sessão encerrada. Abra a homologação como '+
        '<a href="/">Ana</a>, <a href="/#bia">Bia</a> ou <a href="/#reader">leitor</a>.';
      window.onhashchange=()=>location.reload();
      return;
    }
    const mode=location.hash==='#reader'?'reader':location.hash==='#bia'?'bia':'operator';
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
async def laboratory_login(request: Request):
    if request.headers.get("origin") != origin:
        return Response(status_code=403)
    mode = (await request.json()).get("mode")
    if mode not in ("reader", "operator", "bia"):
        return Response(status_code=403)
    client = outer.state.client
    result = client.post("/api/login", json=dict(email=mode + "@aurora.test", password=pwd))
    if result.status_code != 200:
        return Response(status_code=403)
    return JSONResponse({"token": result.json()["token"]})


outer.mount("/", pilot)
uvicorn.run(outer, host="127.0.0.1", port=59633, access_log=False, proxy_headers=False)
