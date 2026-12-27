"""Read-only browser acceptance on the freshly seeded, private Mac installation."""

import argparse
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def exercise(browser, width, output):
    height = {1440: 900, 1366: 768, 820: 1024, 390: 844, 320: 680}[width]
    page = browser.new_page(
        locale="pt-BR",
        viewport={"width": width, "height": height},
        has_touch=True,
        reduced_motion="reduce",
    )
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("response", lambda r: errors.append(str(r.status)) if r.status >= 400 else None)
    page.goto(launcher.URL)
    assert launcher.available() and page.url == launcher.URL + "/"
    user, password = (launcher.ROOT / "recepcao.txt").read_text().splitlines()
    page.fill("#email", user)
    page.fill("#password", password)
    with page.expect_response(launcher.URL + "/api/login") as login:
        page.click("#auth .primary")
    assert login.value.status == 200, login.value.status
    page.wait_for_selector(".care-list")
    expect(page).to_have_url(launcher.URL + "/#pendencias")
    expect(page.locator(".demo b")).to_have_text("Recepção")
    expect(page.locator('a[href="#conexoes"]')).to_have_count(0)
    if output:
        page.screenshot(path=output / f"fila-{width}.jpg", quality=82)
    assert page.locator(".care-items time[data-wait]").count()
    row = page.locator(".care-row").filter(has_text="Bianca Ribeiro").first
    row.tap()
    field = page.locator("#care-text")
    expect(field).not_to_have_value("")
    expect(page.locator(".care-send")).to_be_disabled()
    expected = field.input_value()
    field.press("Enter")
    expect(field).to_have_value(expected)
    field.evaluate("(el) => el.setSelectionRange(el.value.length, el.value.length)")
    field.press_sequentially("!")
    expect(field).to_have_value(expected + "!")
    field.fill("Rascunho de teste")
    expect(field).to_have_value("Rascunho de teste")
    page.locator('.care-tools a[href^="#clientes"]').tap()
    page.wait_for_selector(".care-facts")
    if width < 760:
        page.locator('.care-mobile a[href^="#pendencias/"]').tap()
    else:
        page.go_back()
    expect(field).to_have_value("Rascunho de teste")
    page.goto(launcher.URL + "/#conversas")
    page.locator(".care-row").filter(has_text="Carolina Martins").first.tap()
    expect(page.locator(".care-task").first).to_contain_text("Avaliar foto")
    expect(page.locator(".care-caption")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    if output:
        page.screenshot(path=output / f"foto-{width}.jpg", quality=82)
    page.locator(".care-task").first.tap()
    page.locator("dialog[open] [data-evaluate]").tap()
    expect(page.locator('dialog[open] textarea[name="note"]')).to_be_focused()
    page.keyboard.press("Escape")
    assert not errors, errors
    page.close()
    print(f"{width} px OK", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", choices=["chrome", "webkit"], default="chrome")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--webkit-path", type=Path)
    args = parser.parse_args()
    library = subprocess.check_output(
        ["osascript", "-e", "POSIX path of (path to library folder from user domain)"], text=True
    ).strip()
    base = Path(library) / "Application Support/Livia-Operacao-49"
    sys.path[:0] = [str(base / "scripts"), str(base / "src")]
    import open_crm as launcher

    assert launcher.available() and (launcher.ROOT / "complete").is_file()
    with sync_playwright() as api:
        browser = (
            api.chromium.launch(channel="chrome")
            if args.browser == "chrome"
            else api.webkit.launch(executable_path=args.webkit_path)
        )
        try:
            for width in (390, 1440, 1366, 820, 320):
                exercise(browser, width, args.output)
        finally:
            browser.close()
