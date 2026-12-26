"""Disposable CI-only seed through the packaged application. No network mail."""

import os
import secrets
from datetime import date, timedelta
from pathlib import Path

import pyotp
from fastapi.testclient import TestClient

from rj_studio_ai.livia_pg import app, cluster, online_access

config = online_access.Config.read(Path(os.environ["LIVIA_ONLINE_CONFIG"]))
if config.origin != "https://agenda.example.test" or config.company != "Figueira":
    raise ValueError("Disposable site only")
mail = {}
online_access.Config.send = lambda self, email, code, **kw: mail.update({email: code})
service = app.create_app(cluster.ROOT / "online", team=True, online=config, origin=config.origin)
headers = {"Origin": config.origin, "X-Forwarded-Proto": "https"}
with TestClient(service, base_url=config.origin, headers=headers) as c:

    def post(path, **data):
        response = c.post("/api/" + path, json=data)
        response.raise_for_status()
        return response.json()

    def enter(email):
        form = dict(email=email, password=secrets.token_urlsafe(24))
        post("reset", **form, code=mail[email])
        otp = pyotp.TOTP(post("login", **form)["secret"])
        return "Bearer " + post("login", **form, otp=otp.now())["token"]

    post("forgot", email=config.admin)
    c.headers["Authorization"] = enter(config.admin)
    site = c.get("/api/admin").json()["companies"][0]["key"]
    account = dict(email="demo@agenda.test", company=site)
    post("admin/user", **account, role="operator", active=True)
    token = enter(account["email"])
    post("admin/manager", **account)
    c.headers["Authorization"] = token
    post("config", action="publish", revision=1, document=dict(services=[]))
    result = post(
        "agenda",
        op="staff",
        key="drill-staff-54",
        name="Ada",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service="cut", minutes=45)],
        newServices=[dict(id="cut", name="Corte", minutes=45, cents=9500)],
    )
    day = (date.fromisoformat(result["today"]) + timedelta(days=3)).isoformat()
    command = dict(
        op="visit",
        key="drill-visit-54",
        day=day,
        items=[dict(staff=result["result"]["id"], start=600, service="cut")],
        customer=dict(name="Fictícia", phone="11000000000"),
    )
    first = post("agenda", **command)
    assert post("agenda", **command)["result"] == first["result"]
    assert len(c.get("/api/agenda").json()["visits"]) == 1
