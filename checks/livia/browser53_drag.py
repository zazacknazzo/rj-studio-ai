"""Complemento de browser53.py. Execute com o mesmo ambiente de docs/evidence/53/ux.md.

LIVIA_BROWSER53=1 .venv/bin/python -m pytest -ra checks/livia/browser53_drag.py
"""

import pytest
from browser53 import CORA, Session, choose, saved, slot
from browser53 import pytestmark as pytestmark
from playwright.sync_api import expect, sync_playwright
from test_agenda_pg import MANAGER, get, post
from test_agenda_team53 import fresh as isolated  # noqa: F401
from test_agenda_team53 import panel, register, setup


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_drag_and_double_click(engine, isolated):  # noqa: F811
    root = isolated("double")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        hair, _, day = setup(c, users)
        post(c, "customer", **CORA)
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            manager = Session(browser, c, 1440, MANAGER, users[MANAGER])
            page = manager.p
            choose(page, hair, 540, "Cora", "cut")
            page.dblclick('[form="ag-editor"]')
            saved(page)
            (visit,) = get(c)["visits"]
            assert len(manager.writes) == 1 and visit["start"] == 540

            page.locator("[data-visit]").drag_to(page.locator(slot(hair, 600)))
            expect(page.locator(".ag-dialog .primary")).to_be_visible()
            assert get(c)["visits"][0]["start"] == 540
            page.tap(".ag-dialog .primary")
            saved(page)
            (updated,) = get(c)["visits"]
            assert updated["id"] == visit["id"] and updated["start"] == 600
            assert len(updated["history"]) == 2 and len(manager.writes) == 2

            page.tap("#ag-new")
            expect(page.locator("#ag-choices .ag-row").first).to_be_visible()
            page.select_option('#ag-openings [name="service"]', "cut")
            expect(page.locator("#ag-choices .ag-row")).to_have_count(1)
            page.locator("#ag-choices .ag-row").first.tap()
            expect(page.locator('[name="start0"]')).to_have_value("08:00")
            page.keyboard.press("Escape")
            saved(page)
            assert get(c)["visits"] == [updated]
            page.tap(".ag-switch button:last-child")
            expect(page.locator(".ag-listday")).to_have_count(7)
            page.tap(f'[data-day="{day}"]')
            expect(page.locator(f'[data-visit="{visit["id"]}"]')).to_have_count(1)
            manager.close()
        finally:
            browser.close()
