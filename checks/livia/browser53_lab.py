"""Private UI on disposable PG and HTTPS. The entire model adapter is a test double."""

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import httpx
import mac53
import pytest
import uvicorn
from browser53 import pytestmark as pytestmark
from playwright.sync_api import expect, sync_playwright
from test_agenda52 import event, request, trace
from test_agenda_interruption53 import Pair
from test_agenda_team53 import fresh as isolated  # noqa: F401
from test_luna_review52 import reading

from rj_studio_ai.livia_pg import agenda, app, cluster, interactive
from rj_studio_ai.livia_pg.simulation import Simulator


class Synthetic:
    def __init__(self, api_key):
        assert api_key == "SIMULATED"

    def infer(self, wire, remaining_budget):
        # InteractiveAccess has already counted this attempted call.
        proxy = SimpleNamespace(
            response=Simulator.response, store=SimpleNamespace(reserve=lambda: None)
        )
        response = Simulator.exchange(proxy, SimpleNamespace(content=json.dumps(wire)))
        return response.json()["output"][0]["content"][0]["text"], None


@pytest.fixture
def lab(isolated, tmp_path, monkeypatch):  # noqa: F811
    assert cluster.LOCAL["host"] == "127.0.0.1"
    assert os.environ.get("LIVIA_PG_PORT") and cluster.LOCAL["port"] != mac53.DATABASE

    def offline(*args, **kwargs):
        pytest.fail("HTTP transport forbidden")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", offline)
    monkeypatch.setattr(interactive, "OpenAIReplyGenerator", Synthetic)
    monkeypatch.setattr(mac53, "BASE", tmp_path)
    monkeypatch.setattr(mac53, "LOCAL", tmp_path)
    monkeypatch.setattr(mac53, "ROOT", isolated("lab"))
    scripted = Pair(monkeypatch)
    mask = os.umask(0o077)
    try:
        yield scripted
    finally:
        os.umask(mask)


@pytest.mark.parametrize("hour", [2, 14])
def test_seed_by_shift(lab, monkeypatch, hour):
    from fastapi.testclient import TestClient
    from test_agenda_pg import get, login

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return super().now(tz).replace(hour=hour, minute=12)

    monkeypatch.setattr(agenda, "datetime", Clock)
    mac53.initialize()
    users = json.loads(mac53.private_read(mac53.LOCAL / "accounts"))
    with TestClient(
        app.create_app(mac53.ROOT, team=True), base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}
    ) as c:
        login(c, mac53.DESK, users[mac53.DESK]["password"])
        data = get(c)
        expected = Clock.now(ZoneInfo("America/Sao_Paulo")).date() + timedelta(days=hour >= 8)
        assert len(data["visits"]) == 8
        assert len(data["blocks"]) == 1
        (pump,) = c.app.state.pumps.values()
        assert all(
            pump.store._contact_number("+" + client["phone"].lstrip("+")) is None
            for client in data["customers"]
        )
        assert {v["day"] for v in data["visits"] + data["blocks"]} == {expected.isoformat()}
    with pytest.raises(SystemExit):
        mac53.initialize()


@pytest.fixture
def live_lab(lab, free_tcp_port_factory):
    mac53.initialize()
    users = json.loads(mac53.private_read(mac53.LOCAL / "accounts"))
    company = mac53.private_read(mac53.LOCAL / "company")
    assert mac53.access("SIMULAÇÃO") is None
    fake = interactive.InteractiveAccess(company, mac53.OPERATOR, lambda: "SIMULATED", limit_brl=2)
    cert, key, fingerprint = mac53.certificate()
    host = "127.0.0.1"
    port, smtp, mail = [free_tcp_port_factory() for _ in range(3)]
    origin = f"https://{host}:{port}"
    with (
        mac53.mailbox(
            {k: v["mail"] for k, v in users.items()},
            smtp_port=smtp,
            port=mail,
            certfile=cert,
            keyfile=key,
        ) as inbox,
        sync_playwright() as pw,
    ):
        panel = app.create_app(
            mac53.ROOT,
            team=True,
            capture=True,
            interactive=fake,
            origin=origin,
            smtp_port=smtp,
            inbox=inbox,
        )
        pump = panel.state.pumps[company]
        pump.store.lab_revision = "SIMULAÇÃO"
        server = uvicorn.Server(
            uvicorn.Config(
                panel,
                host=host,
                port=port,
                ssl_certfile=cert,
                ssl_keyfile=key,
                access_log=False,
                proxy_headers=False,
                log_level="error",
                ws="none",
            )
        )
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        bad = []
        try:
            start = time.monotonic()
            while not server.started:
                assert thread.is_alive() and time.monotonic() - start < 12
                time.sleep(0.03)
            browser = pw.chromium.launch(
                channel="chrome",
                args=[
                    "--ignore-certificate-errors-spki-list=" + fingerprint,
                    "--disable-background-networking",
                ],
            )
            ctx = browser.new_context(
                locale="pt-BR", service_workers="block", viewport=dict(width=1440, height=900)
            )
            ctx.route(
                "**/*",
                lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort(),
            )
            page = ctx.new_page()
            page.on("pageerror", lambda exc: bad.append(str(exc)))
            page.on("response", lambda r: bad.append(r.status) if not r.ok else None)
            page.set_default_timeout(18000)
            page.goto(origin)
            page.fill("#email", mac53.OPERATOR)
            page.fill("#password", users[mac53.OPERATOR]["password"])
            page.click("#auth .primary")
            expect(page.locator("#ag-date")).to_be_visible()
            page.goto(origin + "/laboratorio.html")
            yield page, pump, origin
            assert not bad
            browser.close()
        finally:
            lab.release.set()
            server.should_exit = True
            thread.join(timeout=12)
            assert not thread.is_alive()


def snap(page, name):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if folder := os.getenv("LIVIA_EVIDENCE53"):
        page.screenshot(path=Path(folder) / f"lab-{name}.png")


def test_complement_and_booking(live_lab, lab):
    page, pump, origin = live_lab
    first = "Quero marcar manicure e pedicure para amanhã."
    correction = "Pera, só pedicure. Não marca agora."
    responses = page.locator("#chat .bubble:not(.mine)")
    page.click("#view")
    page.fill("#msg", first)
    page.click("#send")
    expect(page.locator("#activate")).to_be_visible()
    assert not lab.calls
    lab.stop = 1
    with page.expect_response(origin + "/api/action") as received:
        page.click("#activate")
    assert received.value.ok
    expect(page.locator("#send")).to_be_enabled()
    assert lab.first.wait(12)
    expect(page.locator("#notice")).to_contain_text("complementar")
    expect(page.locator("#new")).to_be_disabled()
    snap(page, "espera")
    with page.expect_response(origin + "/api/action") as received:
        page.fill("#msg", correction)
        page.press("#msg", "Enter")
    assert received.value.ok
    lab.plan = reading("Tudo bem, sem reserva por enquanto.", agenda=None)
    lab.release.set()
    expect(page.locator("#chat .mine")).to_have_count(2)
    expect(responses).to_have_count(1)
    expect(page.locator("#chat")).to_contain_text("Turno superado")
    expect(responses).to_contain_text("sem reserva por enquanto")
    expect(page.locator("#new")).to_be_enabled()
    expect(page.locator("#authority")).to_be_disabled()
    expect(page.locator("#effects")).to_contain_text("Nenhum pedido ou visita")
    page.locator("#chat .mine").first.click()
    expect(page.locator("#trace")).to_contain_text("Mensagem 1")
    turns = next(messages for stage, _, messages in reversed(lab.calls) if stage == "reading52")
    assert [x["content"] for x in turns[-2:]] == [first, correction]
    snap(page, "corrigida")
    page.set_viewport_size(dict(width=390, height=844))
    snap(page, "celular")
    page.click("#new")
    expect(page.locator("#authority")).to_be_enabled()
    page.select_option("#authority", "external")
    expect(page.locator("#chat")).to_contain_text("Salon Soft")
    page.select_option("#history", index=1)
    expect(page.locator("#chat .mine")).to_have_count(2)
    expect(page.locator("#authority")).to_have_value("internal")

    # Use a separate day from the seed. Derive the actual offered ID from the local journal.
    date = datetime.now(ZoneInfo("America/Sao_Paulo")).date() + timedelta(days=2)
    lab.plan = reading(
        agenda=request("slots", day=date.isoformat(), start="17:00", services=["unha-p"])
    )
    lab.reply = "Tenho o horário das 17h."
    page.fill("#msg", "Para depois de amanhã às 17h tem?")
    page.press("#msg", "Enter")
    expect(responses).to_have_count(2)
    expect(responses.last).to_contain_text(lab.reply)
    (choice,) = trace(pump)[-1][1]["shown"]
    yes = "Pode marcar a pedicure. Sou Viviane Ramos."
    lab.plan = reading(
        agenda=request("book", services=[], consent=yes, offer=choice),
        events=[event("introduction", yes, value="Viviane Ramos")],
    )
    lab.reply = "Ficou marcada a pedicure às 17h."
    page.fill("#msg", yes)
    page.click("#send")
    expect(responses).to_have_count(3)
    expect(responses.last).to_contain_text(lab.reply)
    proof = trace(pump)[-1][0]["evidence"]["agenda_proof"]
    assert proof["kind"] == "receipt" and proof["completed"] == "book"
    visit = proof["saved"]["id"]
    expect(page.locator("#effects")).to_contain_text("17h00 Pedicure")
    page.set_viewport_size(dict(width=1440, height=900))
    snap(page, "efeitos")
    page.click('header a[href="/#agenda"]')
    page.click("#ag-next")
    page.click("#ag-next")
    expect(page.locator("#ag-daylist")).to_have_text("1 visita")
    page.click("#ag-daylist")
    expect(page.locator("[data-booking]")).to_contain_text("Viviane Ramos")
    expect(page.locator("[data-booking]")).to_contain_text("Pedicure")
    expect(page.locator("[data-booking]")).to_have_attribute("data-booking", visit)
    page.click("[data-booking]")
    page.click("#ag-profile")
    page.click("#ag-crm")
    next_visit = page.locator("[data-visits] a")
    expect(next_visit).to_have_attribute("href", "#agenda/visita/" + visit)
    expect(next_visit).to_contain_text("Pedicure")
    expect(next_visit).to_contain_text("17:00")


def test_manual_reply_and_unconfirmed_delivery(live_lab, lab, monkeypatch):
    page, pump, _ = live_lab
    page.click("#activate")
    lab.plan = reading("Posso conferir com a equipe.", agenda=None)
    page.fill("#msg", "Me conta mais sobre os atendimentos.")
    page.click("#send")
    expect(page.locator("#chat")).to_contain_text(lab.plan["message"])
    expect(page.locator("#new")).to_be_enabled()
    before = len(lab.calls)
    page.fill("#msg", "Ainda estou escrevendo.")
    page.evaluate("""async () => {
        const {request} = await import('/ui.js');
        for (const action of ['take','manual']) {
            const chat = (await request('state')).chats[0];
            await request("action",{action, id:chat.id, review:chat.review,
                operation:crypto.randomUUID().replaceAll('-',''),
                text:action==='take'?null:'Aqui é a Lia, já vou te ajudar.'});
        }
    }""")
    page.click("#refresh")
    expect(page.locator("#chat .team")).to_contain_text("Aqui é a Lia")
    expect(page.locator("#effects")).to_contain_text("Recepção assumiu")
    expect(page.locator("#msg")).to_have_value("Ainda estou escrevendo.")
    assert before == len(lab.calls)
    snap(page, "manual")
    from rj_studio_ai.livia_local.company_store import CompanyCapture
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    def interrupt(self, message, *, timeout_seconds):
        raise OutboundOutcomeUnknown("ambiguous_capture")

    monkeypatch.setattr(CompanyCapture, "send", interrupt)
    page.click("#new")
    lab.calls.clear()
    lab.plan = reading("Consigo te ajudar.", agenda=None)
    page.fill("#msg", "Tenho uma dúvida.")
    page.click("#send")
    expect(page.locator("#chat")).to_contain_text("Entrega incerta", timeout=15000)
    expect(page.locator("#chat")).not_to_contain_text(lab.plan["message"])
    expect(page.locator("#trace")).to_contain_text("Entrega incerta")
    expect(page.locator("#chat .team")).to_have_count(0)
    expect(page.locator("#effects")).not_to_contain_text("Recepção assumiu")
    with pump.store._connect() as db:
        assert db.execute(
            "SELECT count(*) FROM outbound_deliveries WHERE state='unknown'"
        ).fetchone() == (1,)
    snap(page, "incerteza")
