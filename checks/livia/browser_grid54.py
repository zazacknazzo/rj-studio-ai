"""Grade real com dados sintéticos em memória. Não usa banco ou sessão do piloto.

python -m pytest checks/livia/browser_grid54.py   (requer Playwright e Chrome)
"""

import mimetypes
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "preview/pilot"
ORIGIN = "https://grade.example.test/"

staff = [
    dict(
        id="pro" + str(i),
        name=name,
        title="Cabelo",
        days=list(range(1, 8)),
        start=540,
        end=1110,
        breaks=[dict(start=720, end=780)],
        skills=[dict(service="cut", minutes=45)],
        write=i != 3,
        block=i != 3,
        fit=False,
    )
    for i, name in enumerate(["Gi Moreira", "Alice Moura", "Dani Reis", "Luísa Castro"])
]
day = "2027-04-14"
clients = [
    dict(id=str(i), name=name)
    for i, name in enumerate(["Bianca Alves", "Helena Nunes", "Clara Martins", "Carolina Melo"])
]
visits = [
    dict(
        id="v" + str(i),
        items=[dict(staff="pro" + str(i), start=t, end=t + dur, name=svc, service="cut")],
        start=t,
        end=t + dur,
        day=day,
        status=stat,
        customer=str(i),
    )
    for i, (t, dur, svc, stat) in enumerate(
        [
            (615, 75, "Hidratação", "active"),
            (570, 60, "Manicure e pedicure", "done"),
            (600, 90, "Esmaltação em gel", "confirmed"),
            (810, 60, "Coloração", "pending"),
        ]
    )
]
agenda = dict(
    staff=staff,
    visits=visits,
    customers=clients,
    now=640,
    today=day,
    revision=1,
    manager=True,
    blocks=[],
    services=[dict(id="cut", name="Corte")],
)


def intercept(route):
    req = route.request
    assert req.url.startswith(ORIGIN) and req.method == "GET", req.url
    path = urlsplit(req.url).path[1:] or "index.html"
    if path == "api/agenda":
        return route.fulfill(json=agenda)
    if path == "app.js":
        return route.fulfill(
            content_type="text/javascript",
            body=(
                'import {calendar} from "./agenda.js";'
                'document.body.className="agenda-enabled"; calendar(()=>[]).open()'
            ),
        )
    file = (ROOT / path).resolve()
    if path == "s1/style.css":
        file = ROOT.parent / "livia/style.css"
    else:
        assert file.is_relative_to(ROOT)
    route.fulfill(
        content_type=mimetypes.guess_type(file)[0] or "application/octet-stream",
        body=file.read_bytes(),
    )


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        instance = pw.chromium.launch(channel="chrome")
        try:
            yield instance
        finally:
            instance.close()


@pytest.mark.parametrize("width", [320, 390, 820, 1440])
def test_grid(browser, width):
    page = browser.new_page(
        viewport={"width": width, "height": 844},
        has_touch=width < 760,
        service_workers="block",
        reduced_motion="reduce",
    )
    errors = []
    page.on("pageerror", errors.append)
    page.route("**/*", intercept)
    try:
        page.goto(ORIGIN)
        expect(page.locator(".ag-col")).to_have_count(4)
        page.evaluate("document.fonts.ready")
        assert page.evaluate("document.querySelector('.ag-top').scrollWidth <= innerWidth")
        assert page.locator("#ag-filter").evaluate("""el => {
            const s = getComputedStyle(el);
            const ctx = document.createElement("canvas").getContext("2d");
            ctx.font = [s.fontWeight, s.fontSize, s.fontFamily].join(" ");
            return ctx.measureText(el.selectedOptions[0].text).width <=
                el.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
        }""")
        expect(page.locator(".ag-clock")).to_have_text("10:40")
        expect(page.locator(".ag-now")).to_have_count(4)
        assert page.locator(".ag-now").first.evaluate("""line => {
            const r=line.getBoundingClientRect();
            const hit=document.elementFromPoint(r.x+r.width/2,r.y+1);
            return hit?.closest('[data-visit]')?.dataset.visit === "v0";
        }""")
        grid = page.locator(".ag-scroll")
        grid.evaluate("el=>el.scrollTo(0,0)")
        header = page.locator(".ag-head").first
        ruler = page.locator(".ag-ruler")
        top = header.bounding_box()["y"]
        left = ruler.bounding_box()["x"]
        expect(ruler.get_by_text("09:00")).to_be_in_viewport()
        grid.evaluate("el=>el.scrollTo(el.scrollWidth,el.scrollHeight)")
        expect(ruler.get_by_text("18:30")).to_be_in_viewport()
        assert header.bounding_box()["y"] == pytest.approx(top, abs=1)
        assert ruler.bounding_box()["x"] == pytest.approx(left, abs=1)

        for mode, count in [("compact", 0), ("week", 7), ("list", 1), ("day", 0)]:
            page.click("#ag-view")
            page.click(f"dialog [data-mode={mode}]")
            expect(page.locator(".ag-listday")).to_have_count(count)
            if mode == "compact":
                expect(page.locator(".ag-compact")).to_have_count(1)
                expect(ruler.get_by_text("18:30")).to_be_in_viewport()

        page.click("#ag-next")
        page.click("[data-p=pro1]")
        expect(page.locator(".ag-col")).to_have_count(1)
        page.select_option("#ag-filter", "")
        expect(page.locator(".ag-col")).to_have_count(4)
        expect(page.locator('[data-staff="pro3"] [data-slot]')).to_have_count(0)
        page.click('[data-staff="pro1"] [data-slot="540"]')
        expect(page.locator("dialog[open] #ag-title")).to_be_visible()
        assert not errors
    finally:
        page.close()
