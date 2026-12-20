"""Integrated local acceptance environment. No gateway, outbound transport or paid model."""

import os
import secrets
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from inbox_lab import attach, login, setup
from inbox_rehearsal import Rehearsal

from rj_studio_ai.livia_pg import app, cluster

if __name__ != "__main__" or os.getenv("LIVIA_PG_TEST") != "1":
    raise RuntimeError("Use only with a disposable local PostgreSQL cluster.")
os.umask(0o077)
cluster.LOCAL.update(host="127.0.0.1", port=59433)
mode = sys.argv[1] if len(sys.argv) > 1 else "review"
port = {"review": 59653, "acceptance": 59654, "demo": 59656}[mode]
origin = app.ORIGIN = "http://127.0.0.1:" + str(port)
folder = cluster.ROOT / mode
if folder.is_symlink():
    raise PermissionError()
folder.mkdir(exist_ok=True, mode=0o700)
if folder.stat().st_mode & 0o077:
    raise PermissionError()
root = folder / "accounts"
f = folder / "testonly"
if not f.exists():
    f.write_text(secrets.token_urlsafe(20))
pwd = f.read_text()
lab = Rehearsal()
lab.panel = True
pilot = app.create_app(root, rehearsal=lab)


@asynccontextmanager
async def life(server):
    with TestClient(pilot, base_url=origin, headers={"Origin": origin}) as client:
        setup(client, root, pwd)
        if not (folder / "seeded").exists():
            seed(client)
            (folder / "seeded").touch(mode=0o600)
        with attach(pilot, folder / "channels") as channels:
            if "Aurora" in channels:
                lab.prepare(channels["Aurora"])
            yield


def seed(client):
    login(client, "operator@aurora.test", pwd)
    d = client.get("/api/config").json()
    if d["revision"] == 1:
        doc = d["draft"]
        doc["items"] = [
            dict(category=c, topic=t, statement=s)
            for c, t, s in [
                ("hours", "Horário de atendimento", "De terça a sábado, das 9h às 18h."),
                (
                    "service",
                    "Consultoria de estilo",
                    "Atendimento individual com duração de uma hora.",
                ),
                (
                    "price",
                    "Consultoria de estilo",
                    "R$ 120 por pessoa. Inclui uma avaliação inicial.",
                ),
                ("policy", "Cancelamento", "Avise com pelo menos 24 horas de antecedência."),
                ("other", "Formas de pagamento", "Aceitamos Pix e cartão de débito."),
            ]
        ]
        doc["personality"]["strategy"] = (
            "Pergunte o que a pessoa procura antes de sugerir um serviço."
        )
        assert (
            client.post(
                "/api/config", json=dict(action="publish", revision=1, document=doc)
            ).status_code
            == 200
        )


outer = FastAPI(lifespan=life, openapi_url=None)


@outer.get("/health-ux33")
def health():
    return {"stage": mode, "fixture": "ux33"}


outer.mount("/", pilot)
uvicorn.run(outer, host="127.0.0.1", port=port, access_log=False, proxy_headers=False)
