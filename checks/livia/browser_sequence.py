"""Only a disposable local team. Each reservation stays one atomic operation."""

import pytest
from browser53 import CORA, Session, saved, slot
from browser53 import pytestmark as pytestmark
from playwright.sync_api import expect, sync_playwright
from test_agenda_pg import MANAGER, get, post
from test_agenda_team53 import fresh as isolated  # noqa: F401
from test_agenda_team53 import panel, register, setup


def configure(c, hair):
    original = next(p for p in get(c)["staff"] if p["id"] == hair)
    fields = {k: original[k] for k in ("id", "name", "version", "start", "end", "days", "breaks")}
    return post(
        c,
        "staff",
        **fields,
        skills=[
            dict(service="cut", minutes=40),
            dict(service="color", minutes=100),
            dict(service="care", minutes=60, waitStart=10, waitEnd=45),
        ],
        newServices=[
            dict(id="color", name="Aplicação de coloração", minutes=100, cents=10000),
            dict(id="care", name="Tratamento", minutes=60, cents=6000),
        ],
    )


@pytest.mark.parametrize("engine,width", [("chromium", 1440), ("webkit", 390), ("chromium", 320)])
def test_compose_and_reopen(engine, width, isolated):  # noqa: F811
    root = isolated("compose")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        hair, nails, _ = setup(c, users)
        configure(c, hair)
        post(c, "customer", **CORA)
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            app = Session(browser, c, width, MANAGER, users[MANAGER])
            p = app.p
            p.tap(slot(hair, 540))
            p.fill("#ag-find", "Cora")
            p.tap("[data-client]")
            p.check('#ag-options [value="cut"]')
            p.fill('.ag-picker [type="search"]', "coloracao")
            expect(p.locator("#ag-options label:visible")).to_have_count(1)
            p.check('#ag-options [value="color"]')
            expect(p.locator('[name="finish"]')).to_have_value("11:20")
            expect(p.locator("#ag-total")).to_contain_text("2h 20 min")
            expect(p.locator("#ag-total")).to_contain_text("195,00")
            expect(p.locator(f'[name="pro0"] option[value="{nails}"]')).to_be_disabled()
            p.tap("[data-up]")
            expect(p.locator("#ag-order b").first).to_have_text("Aplicação de coloração")
            p.tap("[data-up]")
            p.tap('[data-remove="0"]')
            expect(p.locator('[name="finish"]')).to_have_value("10:40")
            p.fill('.ag-picker [type="search"]', "")
            p.check('#ag-options [value="cut"]')
            p.tap("[data-up]")
            p.fill('[name="start0"]', "22:00")
            expect(p.locator('[form="ag-editor"]')).to_be_disabled()
            expect(p.locator("#ag-conflict")).to_contain_text("mesmo dia")
            p.fill('[name="start0"]', "09:00")
            p.tap('[data-shift="5"]')
            expect(p.locator('[name="finish"]')).to_have_value("11:25")
            p.fill('[name="finish"]', "11:20")
            expect(p.locator('[name="start0"]')).to_have_value("09:00")
            p.locator('[name="start0"]').scroll_into_view_if_needed()
            app.check("sequencia")
            p.tap("#ag-open")
            expect(p.locator("#ag-choices .ag-row").first).to_be_visible()
            p.tap("#ag-back")
            expect(p.locator("#ag-options :checked")).to_have_count(2)
            p.tap('[form="ag-editor"]')
            saved(p)
            (visit,) = get(c)["visits"]
            assert [w["op"] for w in app.writes].count("visit") == 1
            assert [(s["service"], s["start"], s["end"]) for s in visit["items"]] == [
                ("cut", 540, 580),
                ("color", 580, 680),
            ]
            card = p.locator("[data-visit]")
            expect(card).to_have_count(1)
            expect(card).to_contain_text("Corte + Aplicação de coloração")
            expect(p.locator(slot(hair, 680))).to_have_count(1)
            expect(p.locator(slot(hair, 600))).to_have_count(0)
            app.check("bloco")
            card.tap()
            p.tap("#ag-edit")
            expect(p.locator("#ag-options :checked")).to_have_count(2)
            p.tap('[data-shift="-5"]')
            p.tap('[form="ag-editor"]')
            expect(p.locator(".ag-change")).to_have_count(2)
            p.tap(".ag-dialog .primary")
            saved(p)
            (changed,) = get(c)["visits"]
            assert changed["start"] == 535 and changed["end"] == 675
            if width == 1440:
                card.drag_to(p.locator(slot(hair, 780)))
                p.tap(".ag-dialog .primary")
                saved(p)
                (moved,) = get(c)["visits"]
                assert [i["start"] for i in moved["items"]] == [780, 820]
            app.close()
        finally:
            browser.close()


def test_do_not_fill_processing_or_deliberate_gaps(isolated):  # noqa: F811
    root = isolated("intervals")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        hair, _, day = setup(c, users)
        configure(c, hair)
        client = post(c, "customer", **CORA)["result"]["id"]
        post(
            c,
            "visit",
            customer=client,
            day=day,
            items=[
                dict(staff=hair, service="care", start=540),
                dict(staff=hair, service="cut", start=615),
            ],
        )
        browser = pw.chromium.launch(channel="chrome")
        try:
            app = Session(browser, c, 1440, MANAGER, users[MANAGER])
            p = app.p
            expect(p.locator("[data-visit]")).to_have_count(3)
            expect(p.locator(slot(hair, 550))).to_have_count(1)
            expect(p.locator(slot(hair, 600))).to_have_count(1)
            p.locator("[data-visit]").last.tap()
            p.tap("#ag-edit")
            expect(p.locator("#ag-options")).to_have_count(0)
            expect(p.locator('[name="start1"]')).to_have_value("10:15")
            expect(p.locator("#ag-mode")).to_be_hidden()
            assert not app.writes
            app.close()
        finally:
            browser.close()
