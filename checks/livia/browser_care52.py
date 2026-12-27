"""Reception in the browser. Uses browser53's private ASGI transport and test PG."""

import pytest
from browser53 import CORA, INES, Session
from browser53 import pytestmark as pytestmark
from playwright.sync_api import expect, sync_playwright
from test_agenda_pg import post
from test_agenda_team53 import DESK, panel, register, setup
from test_agenda_team53 import fresh as isolated  # noqa: F401


def check_chat(desk, a, b):
    """Inject two fictitious inboxes on reads only. Never submit an outbound action."""
    page = desk.p
    suggestion = "Consigo às 14h com a Eva."
    review = "1" * 64

    def state(route):
        r = desk.client.get("/api/state", headers=route.request.headers)
        data = r.json()
        chats = []
        for person in data["queue"]["crm"]["customers"]:
            cid = person["id"]
            assert cid in (a, b)
            name = person["name"]
            chat = ("1" if cid == a else "2") * 32
            person["conversation"] = chat
            chats.append(
                dict(
                    id=chat,
                    name=name,
                    customer=cid,
                    action="release",
                    control="human",
                    can_reply=True,
                    reply_mode="ready",
                    review=review,
                    messages=[dict(id="in", author="Cliente", text="Tem vaga?", at=1798400000000)],
                    suggestion=dict(text=suggestion, revision="offer"),
                )
            )
        data.update(team=False, connectedCare=True, chats=chats)
        route.fulfill(json=data)

    page.route("**/api/state", state)
    page.reload()
    field = page.locator("#care-text")
    search = page.locator("#care-search")
    page.locator(".care-row").filter(has_text=CORA["name"]).tap()
    expect(field).to_have_value(suggestion)
    field.tap()
    field.evaluate("el => el.setSelectionRange(el.value.length, el.value.length)")
    field.press_sequentially("!")
    expect(field).to_have_value(suggestion + "!")
    start = suggestion.index("Eva")
    field.evaluate("(el, i) => el.setSelectionRange(i, i + 3)", start)
    page.keyboard.insert_text("Lia")
    edited = suggestion.replace("Eva", "Lia") + "!"
    expect(field).to_have_value(edited)
    search.fill("Inês")
    expect(page.locator(".care-detail button, #care-text")).to_have_count(0)
    page.locator(".care-row").tap()
    expect(field).to_have_value(suggestion)
    page.tap('[data-care="dismiss"]')
    expect(field).to_have_value("")
    field.fill("Da Inês")
    page.tap("nav .agenda")
    expect(page.locator("#ag-date")).to_be_visible()
    page.go_back()
    expect(field).to_have_value("Da Inês")
    expect(search).to_have_value("Inês")
    search.fill("Cora")
    expect(field).to_have_count(0)
    page.locator(".care-row").tap()
    expect(field).to_have_value(edited)
    review = "2" * 64
    page.reload()
    expect(field).to_have_value(edited)
    expect(page.locator(".care-send")).to_be_disabled()
    expect(page.locator('[data-care="review"]')).to_be_visible()
    assert not page.evaluate("JSON.stringify(localStorage).includes('Da Inês')")
    desk.check("rascunho")
    page.set_viewport_size(dict(width=320, height=640))
    expect(page.locator(".care-detail")).to_be_visible()
    desk.check("rascunho")
    page.set_viewport_size(dict(width=1366, height=768))
    page.unroute("**/api/state", state)
    page.reload()
    expect(page.locator(".care-off")).to_be_visible()
    assert not page.evaluate("JSON.stringify(sessionStorage).includes('Da Inês')")


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_desk_safety_and_context(engine, isolated):  # noqa: F811
    root = isolated("care")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        _, _, tomorrow = setup(c, users)
        a = post(c, "customer", **CORA)["result"]["id"]
        b = post(c, "customer", **INES)["result"]["id"]
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            desk = Session(browser, c, 1366, DESK, users[DESK])
            p = desk.p
            p.tap("nav .clientes")
            p.tap(f'[data-cell="{a}"]')
            search = p.locator("#care-search")
            search.fill("Inês")
            expect(p.locator(".care-detail button, .care-detail a")).to_have_count(0)
            expect(p.locator(f'[data-cell="{b}"]')).to_be_visible()
            search.fill("Desconhecida")
            expect(p.locator(".care-items")).to_contain_text("Nenhum resultado")
            p.tap('[data-care="clear"]')
            expect(search).to_have_value("")
            expect(p.locator(".care-detail button, .care-detail a")).to_have_count(0)
            p.tap(f'[data-cell="{b}"]')
            p.tap('[data-care="newProfile"]')
            p.fill('[name="phone"]', "+55 (00) 00000-1111")
            expect(p.locator(".ag-shared")).to_contain_text(CORA["name"])
            desk.check("telefone")
            p.tap(".ag-shared .ag-link")
            expect(p.locator(".care-id")).to_contain_text(CORA["name"])
            p.tap(f'[data-cell="{b}"]')
            p.tap('[data-key="Visitas"]')
            p.reload()
            expect(p.locator('[data-key="Visitas"]')).to_have_attribute("aria-pressed", "true")
            p.tap('[data-key="Resumo"]')
            p.set_viewport_size(dict(width=320, height=640))
            expect(p.locator(".care-profile")).to_be_visible()
            desk.check("ficha")
            p.tap('[data-care="create"]')
            p.fill('[name="reason"]', "Conferir orçamento")
            p.fill('[name="due"]', tomorrow)
            p.check('[name="urgent"]')
            p.tap('#care-task-form [value="save"]')
            expect(p.locator("#care-task-form")).to_have_count(0)
            p.tap(".care-mobile a")
            p.tap("nav .pendencias")
            expect(p.locator(".care-total")).to_have_text("0")
            expect(p.locator('[data-key="later"]')).to_contain_text("1 urgente")
            desk.check("hoje")
            p.tap('[data-key="later"]')
            p.tap(".care-row")
            expect(p.locator(".care-task")).to_contain_text("Urgente")
            desk.check("urgente")
            p.set_viewport_size(dict(width=1366, height=768))
            desk.check("urgente")
            p.tap(".care-task")
            p.tap("[data-today]")
            due = p.locator('#care-task-form [name="due"]')
            value = due.input_value()
            p.evaluate("window.dispatchEvent(new Event('offline'))")
            save = p.locator('#care-task-form [value="save"]')
            expect(save).to_be_disabled()
            expect(due).to_have_value(value)
            p.evaluate("window.dispatchEvent(new Event('online'))")
            expect(save).to_be_enabled()
            expect(due).to_have_value(value)
            save.tap()
            expect(p.locator('[data-key="today"]')).to_have_attribute("aria-pressed", "true")
            expect(p.locator(".care-total")).to_have_text("1")
            search.fill("Ausente")
            expect(p.locator(".care-detail button, .care-detail a")).to_have_count(0)
            p.tap('[data-care="clear"]')
            p.tap(".care-row")
            p.tap('[data-care="finish"]')
            p.tap("[data-finish]")
            expect(p.locator(".care-total")).to_have_text("0")
            p.tap('[data-key="history"]')
            p.tap(".care-row")
            p.tap(".care-task")
            expect(p.locator(".care-timeline")).to_contain_text("Antecipada para")
            expect(p.locator(".care-timeline p")).to_have_count(3)
            p.keyboard.press("Escape")
            p.tap("nav .conversas")
            expect(p.locator(".care-off")).to_contain_text("WhatsApp desligado")
            check_chat(desk, a, b)
            desk.close()
        finally:
            browser.close()
