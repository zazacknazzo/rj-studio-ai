"""Regressões da recepção na conta fictícia de browser53.py, sem rede externa."""

import pytest
from browser53 import Session, saved, slot
from browser53 import pytestmark as pytestmark
from playwright.sync_api import expect, sync_playwright
from test_agenda_pg import MANAGER, get, item, post
from test_agenda_team53 import fresh as isolated  # noqa: F401
from test_agenda_team53 import panel, register, setup


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_review_and_scope(engine, isolated):  # noqa: F811
    root = isolated("review")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        hair, nails, day = setup(c, users)
        record = post(c, "customer", name="Marina Alves", phone="+5511000003333")
        customer = record["result"]["id"]
        occupied = post(c, "visit", day=day, customer=customer, items=[item(hair, 840)])
        created = post(
            c,
            "visit",
            day=day,
            customer=customer,
            items=[item(hair, 885), item(nails, 930, "nail")],
        )
        target = f'[data-visit="{created["result"]["id"]}"]'
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            app = Session(browser, c, 390, MANAGER, users[MANAGER])
            page = app.p
            expect(page.locator(f'[data-visit="{occupied["result"]["id"]}"]')).to_be_in_viewport()
            page.tap(target)
            page.tap("#ag-edit")
            expect(page.locator("#ag-total")).to_contain_text("1h 15 min")
            page.tap('[form="ag-editor"]')
            expect(page.locator(".ag-error")).to_contain_text("Nenhuma alteração")
            assert not app.writes

            page.tap("#ag-edit")
            page.fill('[name="start0"]', "14:00")
            expect(page.locator('[name="start1"]')).to_have_value("14:45")
            page.uncheck("#ag-linked input")
            page.fill('[name="start1"]', "14:15")
            expect(page.locator('[form="ag-editor"]')).to_be_disabled()
            app.check("sobreposicao")
            page.tap(".ag-mismatch button")
            expect(page.locator('[name="start1"]')).to_have_value("14:45")
            page.tap('[form="ag-editor"]')
            expect(page.locator(".ag-change")).to_have_count(2)
            app.check("diferenca")
            page.tap(".ag-dialog .primary")
            keep = page.get_by_role("button", name="Manter horário atual", exact=False)
            expect(keep).to_be_visible()
            expect(page.locator(".ag-error div button")).not_to_have_count(0)
            assert "14:45" not in page.locator(".ag-error div").inner_text()
            app.check("alternativas")
            keep.tap()
            expect(page.locator("#ag-edit")).to_be_visible()
            assert get(c)["visits"] == created["visits"]
            page.tap("#ag-edit")
            page.fill('[name="note"]', "Preferência informada")
            page.tap('[form="ag-editor"]')
            expect(page.locator(".ag-change")).to_have_count(1)
            page.tap(".ag-dialog .primary")
            saved(page)
            assert get(c)["visits"][-1]["note"] == "Preferência informada"

            page.tap("#ag-search")
            page.fill("#ag-find", "Marina")
            page.tap("[data-client]")
            page.tap("#ag-book")
            expect(page.locator("#ag-openings")).to_contain_text("Marina Alves")
            expect(page.locator('[name="start"]')).to_have_value("08:00")
            page.select_option('[name="service"]', "nail")
            # The current grid starts at "Toda a equipe". A service must
            # narrow that list by skill, never pick the first column.
            expect(page.locator('#ag-openings [name="staff"]')).to_have_value("")
            expect(page.locator("#ag-choices .ag-row")).to_have_count(1)
            expect(page.locator("#ag-choices .ag-row")).to_contain_text("Lia")
            page.select_option('#ag-openings [name="staff"]', hair)
            expect(page.locator("#ag-choices")).to_contain_text("Ada não atende esse serviço")
            expect(page.locator("#ag-choices .ag-row")).to_have_count(0)
            expect(page.locator('[form="ag-openings"]')).to_be_disabled()
            app.check("escopo")
            page.tap("#ag-wider")
            expect(page.locator("#ag-choices .ag-row")).to_contain_text("Lia")
            expect(page.locator('[name="day"]')).to_have_value(day)
            page.tap("#ag-choices .ag-row")
            expect(page.locator("#ag-other")).to_contain_text("Marina Alves")
            page.keyboard.press("Escape")
            saved(page)

            page.tap(slot(hair, 480))
            page.tap("#ag-mode")
            page.select_option('[name="service0"]', "cut")
            page.tap("#ag-add")
            page.select_option('[name="service1"]', "nail")
            expect(page.locator('[name="pro1"]')).to_have_value(nails)
            page.fill("#ag-find", "Alice")
            page.tap("#ag-register")
            page.fill('[name="phone"]', "(11) 00000-3333")
            expect(page.locator(".ag-shared")).to_contain_text("Marina Alves")
            app.check("telefone")
            page.tap(".ag-shared .ag-link")
            expect(page.locator("#ag-other")).to_contain_text("Marina Alves")
            expect(page.locator('[name="service1"]')).to_have_value("nail")
            page.fill('[name="note"]', "Rascunho da recepção")
            page.tap("#ag-open")
            page.keyboard.press("Escape")
            page.tap(".lv-discard .primary")
            page.tap("#ag-back")
            expect(page.locator('[name="note"]')).to_have_value("Rascunho da recepção")
            page.keyboard.press("Escape")
            page.tap(".lv-discard .danger")
            saved(page)

            page.tap("#ag-block")
            page.fill('[name="start"]', "14:00")
            page.fill('[name="end"]', "15:00")
            page.fill('[name="reason"]', "Reunião")
            page.tap('[form="at-edit"]')
            page.get_by_role("button", name="Usar intervalo livre", exact=False).tap()
            expect(page.locator('[name="start"]')).to_have_value("15:30")
            expect(page.locator('[name="end"]')).to_have_value("16:30")
            expect(page.locator('[name="reason"]')).to_have_value("Reunião")
            assert not get(c)["blocks"]
            page.keyboard.press("Escape")
            page.tap(".lv-discard .danger")
            saved(page)
            page.tap(f'[data-p="{nails}"]')
            expect(page.locator(f'[data-p="{nails}"]')).to_have_attribute("aria-pressed", "true")
            expect(page.locator(target)).to_be_in_viewport()
            scroll = page.locator(".ag-scroll").evaluate("el => el.scrollTop")
            assert scroll > 0
            page.reload()
            expect(page.locator(f'[data-p="{nails}"]')).to_have_attribute("aria-pressed", "true")
            expect(page.locator(target)).to_be_in_viewport()
            assert abs(page.locator(".ag-scroll").evaluate("el => el.scrollTop") - scroll) <= 1
            app.close()
        finally:
            browser.close()
