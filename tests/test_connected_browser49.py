"""Chromium connected to the panel ASGI app, disposable PostgreSQL and local Worker."""

import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytest.importorskip("playwright")
import test_luna_channel as channel
from inbox_lab import login
from playwright.sync_api import expect, sync_playwright
from test_luna_assistance import enable
from test_luna_desk49 import api
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as base

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="local PG and workerd only",
)


@pytest.mark.parametrize("salon", ["external"], indirect=True)
@pytest.mark.parametrize("width", [1440, 390])
def test_connected_browser_reception(salon, width, monkeypatch):
    lab = salon
    approved = "Claro!\nVocê prefere de manhã ou à tarde? 🌷"
    monkeypatch.setattr(channel, "approved", approved)
    calls = channel.adapter(lab, "ok")
    enable(lab)
    account = "bia@aurora.test"
    api(lab, "agenda", op="grant", key=uuid4().hex, email=account, reception=True, rights=[])
    followup = "Queria combinar o período"
    for uid, text in (("ask", "Quero falar com uma pessoa"), ("more", followup)):
        assert post(lab, A, uid, text) == 204
        drain(lab, 1)
    assert not calls and not lab.sent
    login(lab.panel, account, lab.password)
    state = api(lab)
    assert state["reception"] and state["externalAgenda"] and state["connectedCare"]
    assert state["queue"]["count"] == 1
    (chat,) = state["chats"]
    assert chat["suggestible"] and not chat["can_reply"]

    # Keep the actual browser session independent. Intercept every request so even a
    # regression redirecting to another origin cannot contact a provider or local app.
    origin = str(lab.panel.base_url).rstrip("/")
    client = TestClient(lab.ui, base_url=origin, follow_redirects=False)
    errors, sent = [], []

    def intercept(route):
        req = route.request
        if not req.url.startswith(origin + "/") or urlsplit(req.url).path == "/inbox.html":
            errors.append("unexpected destination")
            route.abort()
            return
        headers = {
            k: v
            for k, v in req.headers.items()
            if k in {"content-type", "authorization", "origin", "accept"}
        }
        res = client.request(req.method, req.url, headers=headers, content=req.post_data_buffer)
        path = urlsplit(req.url).path
        if res.status_code >= 300:
            errors.append((path, res.status_code))
        if path.startswith("/api/real/inbox/"):
            sent.append((path.rsplit("/", 1)[-1], req.post_data_json))
        route.fulfill(status=res.status_code, headers=dict(res.headers), body=res.content)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            args=[
                "--disable-background-networking",
                "--disable-component-update",
                "--host-resolver-rules=MAP * ~NOTFOUND",
            ],
        )
        context = browser.new_context(
            locale="pt-BR",
            viewport={"width": width, "height": 844 if width == 390 else 900},
            has_touch=True,
            reduced_motion="reduce",
            service_workers="block",
        )
        context.route("**/*", intercept)
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.set_default_timeout(12000)

        def proof(step):
            assert not errors, errors
            assert page.url.startswith(origin + "/#pendencias")
            assert not page.locator('[data-care="simulate"], [data-care="newChat"]').count()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if folder := os.getenv("BROWSER49_EVIDENCE"):
                expect(page.locator("#notice")).to_be_empty()
                page.screenshot(path=Path(folder) / f"recepcao-{step}-{width}.png")

        try:
            page.goto(origin)
            page.fill("#email", account)
            page.fill("#password", lab.password)
            page.click("#auth .primary")
            page.locator(".care-list .care-row").tap()
            field = page.locator("#care-text")
            send = page.locator(".care-send")
            expect(page.locator(".care-history")).to_contain_text(followup)
            expect(field).to_have_value(approved, timeout=20000)
            expect(send).to_be_disabled()
            assert len(calls) == 2 and not lab.sent
            proof("sugestao")
            page.locator('[data-care="take"]').tap()
            expect(send).to_be_enabled()
            expect(field).to_have_value(approved)
            assert not lab.sent
            proof("assumida")
            send.tap()
            expect(page.locator(".care-msg.mine span")).to_have_text(approved)
            expect(field).to_have_value("")
            proof("respondida")
            page.locator('[data-care="resolve"]').tap()
            expect(page.locator('[data-care="release"]')).to_be_enabled()
            assert api(lab)["chats"][0]["manual"]
            proof("resolvida")
            page.locator('[data-care="release"]').tap()
            page.locator("#care-release").tap()
            expect(page.locator('[data-care="release"]')).to_have_count(0)
            proof("devolvida")
        finally:
            browser.close()
            client.close()

    drain(lab, 1)
    assert not errors
    assert [data.get("action", route) for route, data in sent] == [
        "suggest",
        "take",
        "reply",
        "resolve",
        "return",
    ]
    assert all(req["conversation"] == chat["id"] for _, req in sent)
    assert sent[2][1]["suggestion_revision"] and sent[2][1]["text"] == approved
    final = api(lab)
    (chat,) = final["chats"]
    assert not chat["manual"] and not chat["suggestion"]
    assert final["queue"]["count"] == 0 and not api(lab, "agenda")["visits"]
    assert len(lab.sent) == 1 and lab.sent[0]["to"] == A and lab.sent[0]["text"]["body"] == approved
    assert len(calls) == lab.state.store.witness.command("status")["models"] == 2
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT c.customer_address,h.body FROM human_message_context h "
            "JOIN conversations c ON c.id=h.conversation_id WHERE h.provider='ycloud'"
        ).fetchall() == [(A, approved)]
        assert db.execute(
            "SELECT count(*) FROM message_processing WHERE state IN ('processing','retryable')"
        ).fetchone() == (0,)
