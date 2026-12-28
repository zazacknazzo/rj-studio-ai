"""The connected conversation and internal calendar must open the same appointment."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("playwright")
from playwright.sync_api import expect
from test_connected_browser49 import panel_browser
from test_luna_desk49 import api, configure
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as base

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="disposable PG, captured provider and local Worker only",
)


def ask(lab, text):
    uid = uuid4().hex
    for _ in range(2):
        assert post(lab, A, uid, text) == 204
    before = len(lab.sent)
    drain(lab, 1)
    assert len(lab.sent) == before + 1
    reply = lab.sent[-1]
    assert reply["to"] == A
    answer = reply["text"]["body"]
    assert (
        post(
            lab,
            A,
            f"out-{len(lab.sent)}",
            answer,
            "message.updated",
            externalId=reply["externalId"],
        )
        == 204
    )
    return answer


@pytest.mark.parametrize("salon", ["internal"], indirect=True)
@pytest.mark.parametrize("width", [1440, 390])
def test_open_existing_booking_from_connected_chat(salon, width):
    lab = salon
    calls = configure(lab)
    api(
        lab,
        "agenda",
        op="staff",
        key=uuid4().hex,
        name="Cecília Maia",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service="svc-a", minutes=30)],
    )
    assert "13h00" in ask(lab, "Dá para fazer corte amanhã às 13h?")
    assert "nome" in ask(lab, "Pode reservar o primeiro")
    assert "Reservei" in ask(lab, "Meu nome é Marina Queiroz")
    state = api(lab)
    assert state["connectedCare"] and not state["externalAgenda"]
    (customer,) = state["queue"]["crm"]["customers"]
    (chat,) = state["chats"]
    (visit,) = api(lab, "agenda")["visits"]
    assert customer["conversation"] == chat["id"]
    assert visit["customer"] == customer["id"] and visit["origin"] == "WhatsApp"
    assert customer["nextVisit"]["id"] == visit["id"] and visit["start"] == 780

    with panel_browser(lab.ui, lab.panel.base_url, width) as (page, origin, errors, sent):
        booked = page.locator(".care-chat .care-booked")
        new = page.locator('.care-chat a[href^="#agenda/marcar/"]')
        visit_panel = page.locator(".ag-dialog .ag-visit")
        field = page.locator("#care-text")
        draft = "Marina, vou conferir uma informação para você."

        def proof(step):
            assert not errors, errors
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if folder := os.getenv("BROWSER54_BOOKING_EVIDENCE"):
                expect(page.locator("#notice")).to_be_empty()
                page.screenshot(path=Path(folder) / f"{step}-{width}.png")

        def check_link(time):
            expect(booked).to_have_attribute("href", "#agenda/visita/" + visit["id"])
            expect(booked).to_contain_text(time, timeout=12000)
            expect(booked).to_be_in_viewport()
            expect(new).to_have_count(0)

        def open_visit(time):
            booked.tap()
            expect(visit_panel).to_be_visible()
            card = page.locator(f'.ag-scroll [data-visit="{visit["id"]}"]')
            expect(card).to_be_in_viewport()
            expect(card.locator(".ag-range")).to_contain_text(time)
            expect(visit_panel.locator("#ag-profile")).to_contain_text("Marina Queiroz")
            expect(visit_panel.locator(".ag-stop time")).to_have_text(time)
            expect(visit_panel.locator(".ag-stop-service")).to_contain_text("Cecília Maia")
            expect(visit_panel.locator("[data-chat]")).to_have_attribute(
                "href", "#conversas/" + chat["id"]
            )
            expect(page.locator("#ag-editor")).to_have_count(0)

        page.goto(origin)
        page.fill("#email", "ana@aurora.test")
        page.fill("#password", lab.password)
        page.click("#auth .primary")
        page.locator('nav a[href="#conversas"]').tap()
        page.locator(".care-list .care-row").tap()
        check_link("13:00")
        proof("01-conversa")
        open_visit("13:00")
        proof("02-visita")
        page.go_back()
        check_link("13:00")

        # The synchronous Playwright client owns this thread's asyncio loop.
        # Let the channel processor run its own loop, as in the real panel.
        with ThreadPoolExecutor(max_workers=1) as worker:
            request = worker.submit(ask, lab, "Quero remarcar para amanhã às 15h")
            assert "15h00" in request.result()
            assert "Reservei" in worker.submit(ask, lab, "Pode remarcar o primeiro").result()
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        check_link("15:00")
        (moved,) = api(lab, "agenda")["visits"]
        assert moved["id"] == visit["id"] and moved["start"] == 900
        page.locator('[data-care="take"]').tap()
        expect(page.locator('[data-care="release"]')).to_be_enabled()
        field.fill(draft)
        field.blur()
        proof("03-remarcada")
        open_visit("15:00")
        visit_panel.locator("[data-chat]").tap()
        check_link("15:00")
        expect(field).to_have_value(draft)
        open_visit("15:00")
        page.tap("#ag-cancel")
        page.tap(".ag-dialog .danger")
        expect(page.locator(".ag-dialog")).not_to_be_visible()
        page.go_back()
        expect(new).to_have_attribute("href", "#agenda/marcar/" + customer["id"], timeout=12000)
        expect(booked).to_have_count(0)
        expect(field).to_have_value(draft)
        expect(page.locator(".care-warning")).to_contain_text("às 15:00 foi cancelada")
        expect(page.locator(".care-send")).to_be_disabled()
        proof("04-cancelada")

    (cancelled,) = api(lab, "agenda")["visits"]
    assert cancelled["id"] == visit["id"] and cancelled["status"] == "cancelled"
    (final,) = api(lab)["queue"]["crm"]["customers"]
    assert final["id"] == customer["id"] and "nextVisit" not in final
    assert [body["action"] for _, body in sent] == ["take"]
    assert not errors and len(lab.sent) == 5 and len(calls) == 10
