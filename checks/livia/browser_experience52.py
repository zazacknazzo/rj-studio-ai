"""Context preservation, recovery and unsaved changes in a disposable panel."""

import os

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright
from test_agenda_pg import post
from test_agenda_team53 import DESK, panel, register, setup
from test_agenda_team53 import fresh as isolated  # noqa: F401

from checks.livia.browser53 import CORA, Session

pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_BROWSER53") != "1",
    reason="isolated PostgreSQL + Playwright Chromium and WebKit required",
)


def fits(p):
    assert p.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
        'dialog[open],.care-form,.care-profile'
    )].every(el => el.scrollWidth <= el.clientWidth + 1)"""), p.viewport_size
    assert p.evaluate("""() => [...document.querySelectorAll("dialog[open]")].every(el => {
        const b = el.getBoundingClientRect();
        return b.top >= -1 && b.bottom <= innerHeight + 1;
    })"""), p.viewport_size


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_retry_resize_and_abandon(engine, isolated):  # noqa: F811
    root = isolated("experience")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        setup(c, users)
        post(c, "customer", **CORA)
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            desk = Session(browser, c, 1366, DESK, users[DESK])
            p = desk.p
            network = p.locator(".lv-network")
            expect(network).to_be_hidden()
            p.evaluate("dispatchEvent(new Event('offline'))")
            expect(network).to_be_visible()
            expect(network).to_contain_text("Sem conexão")
            network.locator("button").click()
            expect(network).to_be_hidden()
            desk.check("reconectado")
            p.click('nav [href="#clientes"]')
            p.locator(".care-row").filter(has_text=CORA["name"]).first.click()
            p.click('[data-care="profile"]')
            p.keyboard.press("Escape")
            expect(p.locator("dialog[open]")).to_have_count(0)
            p.click('[data-care="profile"]')
            note = p.locator('dialog [name="note"]')
            note.fill("Proteger mesmo com a tela pequena")
            expect(p.locator("dialog[data-unsaved]")).to_have_count(1)
            # Laptop viewport at 100%, 125%, 150% and 200%, phone and wide monitor.
            for width, height in [
                (1366, 768),
                (1093, 614),
                (911, 512),
                (683, 384),
                (320, 568),
                (390, 844),
                (2560, 1080),
            ]:
                p.set_viewport_size(dict(width=width, height=height))
                note.scroll_into_view_if_needed()
                fits(p)
            p.keyboard.press("Escape")
            expect(p.locator(".lv-discard")).to_be_visible()
            p.click(".lv-discard .primary")
            expect(note).to_have_value("Proteger mesmo com a tela pequena")
            p.set_viewport_size(dict(width=320, height=568))
            p.click('dialog [aria-label="Fechar"]')
            expect(p.locator(".lv-discard")).to_be_visible()
            fits(p)
            p.click(".lv-discard .danger")
            expect(p.locator("dialog[open]")).to_have_count(0)
            p.click('[data-care="profile"]')
            expect(note).to_have_value("")
            note.fill("Salvar depois")
            p.evaluate("dispatchEvent(new Event('offline'))")
            expect(p.locator('.care-warning [data-care="retry"]')).to_have_count(1)
            expect(p.locator("dialog .lv-interruption")).to_be_visible()
            expect(note).to_have_value("Salvar depois")
            p.evaluate("dispatchEvent(new Event('online'))")
            expect(p.locator('.care-warning [data-care="retry"]')).to_have_count(0)
            expect(note).to_have_value("Salvar depois")
            p.evaluate("location.hash = 'agenda'")
            expect(p.locator(".lv-discard")).to_be_visible()
            p.click(".lv-discard .primary")
            expect(note).to_have_value("Salvar depois")
            assert "#clientes/" in p.url
            p.evaluate("location.hash = 'agenda'")
            p.click(".lv-discard .danger")
            expect(p.locator("#ag-date")).to_be_visible()
            # A revoked grant must end even a dirty edit without repopulating
            # the workspace on pagehide or triggering a discard dialog.
            p.set_viewport_size(dict(width=1366, height=768))
            p.click('nav [href="#clientes"]')
            p.locator(".care-row").filter(has_text=CORA["name"]).first.click()
            p.click('[data-care="profile"]')
            note.fill("Acesso encerrado")
            expect(p.locator("dialog[data-unsaved]")).to_have_count(1)
            assert p.evaluate("!!sessionStorage.getItem('livia.care.d52')")
            p.route("**/api/state", lambda route: route.fulfill(json={"pendingAccess": True}))
            p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(p.locator("main")).to_contain_text("Primeiro acesso concluído", timeout=15000)
            assert not p.evaluate("""Object.keys(sessionStorage).some(k =>
                k.startsWith("livia.care.") || k === "livia.agenda.d52")""")
            assert desk.writes == []
            desk.close()
        finally:
            browser.close()
