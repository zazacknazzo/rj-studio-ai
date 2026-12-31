"""Real browser UI, isolated ASGI transport and disposable PostgreSQL. No channel."""

import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright
from test_agenda_pg import MANAGER, PRO, get, post
from test_agenda_team53 import DESK, grant, panel, register, setup
from test_agenda_team53 import fresh as isolated  # noqa: F401

pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_BROWSER53") != "1",
    reason="isolated PostgreSQL + Playwright Chromium and WebKit required",
)

CORA = dict(name="Cora Barros", phone="00000001111")
INES = dict(name="Inês Oliveira", phone="00000002222")


class Session:
    """Each context starts anonymously, including the HTTP transport."""

    def __init__(self, browser, c, width, email, secret):
        self.issues = []
        self.writes = []
        self.lose_response = False
        self.conflicts = 0
        origin = str(c.base_url).rstrip("/")
        self.client = TestClient(c.app, base_url=origin, follow_redirects=False)
        self.ctx = browser.new_context(
            locale="pt-BR",
            reduced_motion="reduce",
            has_touch=True,
            service_workers="block",
            viewport=dict(width=width, height=844 if width < 760 else 900),
        )

        def intercept(route):
            request = route.request
            url = request.url
            path = urlsplit(url).path
            if not url.startswith(origin + "/") or path in {"/api/action", "/api/inbox"}:
                self.issues.append("unexpected destination")
                route.abort()
                return
            result = self.client.request(
                request.method,
                url,
                content=request.post_data_buffer,
                headers={
                    k: v
                    for k, v in request.headers.items()
                    if k in {"origin", "content-type", "authorization"}
                },
            )
            if path == "/api/agenda" and request.method == "POST":
                command = request.post_data_json
                self.writes.append(command)
                if self.lose_response and command["op"] == "visit" and result.is_success:
                    self.lose_response = False
                    route.abort("connectionreset")
                    return
            if result.status_code == 409:
                self.conflicts += 1
            elif not result.is_success:
                self.issues.append((path, result.status_code))
            route.fulfill(
                status=result.status_code, headers=dict(result.headers), body=result.content
            )

        self.ctx.route("**/*", intercept)
        p = self.p = self.ctx.new_page()
        p.set_default_timeout(10000)
        p.on("pageerror", lambda e: self.issues.append(str(e)))
        p.goto(origin)
        p.fill("#email", email)
        p.fill("#password", secret)
        p.click("#auth .primary")
        expect(p.locator("#ag-date")).to_be_visible(timeout=20000)
        assert p.url == origin + "/#agenda"
        for _ in range(3):
            p.tap("#ag-next")

    def check(self, name):
        p = self.p
        assert not self.issues, self.issues
        assert p.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
            '.ag-top,.ag-tools,.ag-main,.ag-dialog[open],.ag-body,.ag-footer'
        )].every(el => el.scrollWidth <= el.clientWidth + 1)""")
        assert p.evaluate(
            "() => ![...document.querySelectorAll('.ag-top h1')].some(h => h.clientHeight >= 58)"
        )
        if folder := os.getenv("LIVIA_EVIDENCE53"):
            width = p.viewport_size["width"]
            engine = self.ctx.browser.browser_type.name
            p.screenshot(path=Path(folder) / f"{name}-{engine}-{width}.png")

    def close(self):
        self.ctx.close()
        self.client.close()
        assert not self.issues, self.issues


def slot(staff, start):
    return f'[data-staff="{staff}"] [data-slot="{start}"]'


def choose(p, staff, stamp, name, service):
    p.tap(slot(staff, stamp))
    p.fill("#ag-find", name)
    p.press("#ag-find", "ArrowDown")
    p.keyboard.press("Enter")
    p.check(f'#ag-options [value="{service}"]')


def saved(p):
    expect(p.locator(".ag-dialog")).not_to_be_visible()


def configure(p):
    p.tap("#ag-team")
    p.tap('[data-at="new"]')
    p.fill('[name="person"]', "Ari Souza")
    p.fill('[name="specialty"]', "Visagista")
    p.fill('[name="start"]', "09:00")
    p.fill('[name="end"]', "18:00")
    p.tap('[data-at="break"]')
    p.fill('[name="from"]', "12:30")
    p.fill('[name="to"]', "13:30")
    p.tap('[data-at="service"]')
    p.fill('[name="newName"]', "Design")
    p.fill('[name="duration"]:enabled', "15")
    p.fill('[name="price"]', "42")
    p.tap('[form="at-edit"]')
    saved(p)


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_front_desk_day(engine, isolated):  # noqa: F811
    root = isolated("day")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        hair, nails, day = setup(c, users)
        customer = post(c, "customer", **CORA)["result"]["id"]
        other = post(c, "customer", **INES)["result"]["id"]
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            manager = Session(browser, c, 1440, MANAGER, users[MANAGER])
            desk = Session(browser, c, 390, DESK, users[DESK])
            pro = Session(browser, c, 320, PRO, users[PRO])
            m, d, p = manager.p, desk.p, pro.p
            configure(m)
            created = get(c)["staff"][-1]
            assert created["start"] == 540 and created["end"] == 1080
            assert created["skills"][0]["minutes"] == 15
            assert created["breaks"] == [dict(start=750, end=810)]
            manager.check("gerencia")
            assert not d.locator("#ag-team").count()
            assert not p.locator("#ag-team, nav [href='#clientes']").count()
            assert not d.locator("nav [href='#conexoes']").count()
            d.tap("#ag-block")
            d.fill('[name="start"]', "09:00")
            d.fill('[name="end"]', "09:30")
            d.fill('[name="reason"]', "Reunião técnica")
            d.tap('[form="at-edit"]')
            saved(d)
            block = d.locator("[data-unblock]")
            expect(block).to_contain_text("Reunião técnica")
            block.tap()
            d.tap('[form="at-edit"]')
            saved(d)
            assert not get(c)["blocks"]

            # Keyboard, quick booking and a single operation for two professionals.
            m.focus(slot(hair, 780))
            m.keyboard.press("ArrowDown")
            expect(m.locator(slot(hair, 795))).to_be_focused()
            m.keyboard.press("ArrowRight")
            expect(m.locator(slot(nails, 795))).to_be_focused()
            d.tap(slot(hair, 780))
            d.fill("#ag-find", "Nair")
            d.tap("#ag-register")
            d.fill('[name="name"]', "Nair Maria de Albuquerque Vasconcelos")
            d.fill('[name="phone"]', "00000003333")
            d.tap("#ag-mode")
            d.select_option('[name="service0"]', "cut")
            d.select_option('[name="status"]', "pending")
            d.tap("#ag-add")
            d.select_option('[name="pro1"]', nails)
            d.select_option('[name="service1"]', "nail")
            expect(d.locator("#ag-total")).to_contain_text("14:15")
            expect(d.locator("#ag-total")).to_contain_text("135,00")
            desk.check("composta")
            d.tap('[form="ag-editor"]')
            saved(d)
            (visit,) = get(c)["visits"]
            assert (visit["start"], visit["end"], visit["history"][0]["actor"]) == (780, 855, DESK)
            expect(d.locator("#ag-daylist")).to_have_text("1 visita")
            d.tap("#ag-pending")
            d.tap("[data-booking]")
            d.select_option("#ag-status", "confirmed")
            d.tap("#ag-apply")
            saved(d)
            expect(d.locator("#ag-pending")).to_have_count(0)
            desk.check("recepcao")

            # Professional sees their part, no other column, CRM, or full-visit mutation.
            card = p.locator("[data-visit]")
            expect(card).to_have_count(1)
            card.tap()
            expect(p.locator(".ag-body")).to_contain_text("Visita compartilhada")
            expect(p.locator(".ag-body")).not_to_contain_text("Corte")
            assert not p.locator("#ag-edit,#ag-cancel").count()
            p.tap("#ag-profile")
            assert not p.locator("#ag-crm,#ag-update").count()
            pro.check("ficha-parcial")
            p.tap(".ag-heading button")
            p.tap("#ag-search")
            p.fill("#ag-find", "Inês")
            expect(p.locator("#ag-results")).to_contain_text("Nenhuma cliente")
            p.tap(".ag-heading button")

            # Two stale drafts. One response vanishes after commit, then a retry.
            choose(m, hair, 915, "Cora", "cut")
            choose(d, hair, 915, "Inês", "cut")
            d.fill('[name="note"]', "Manter este detalhe")
            manager.lose_response = True
            m.tap('[form="ag-editor"]')
            expect(m.locator(".ag-error button")).to_be_visible()
            manager.check("sem-resposta")
            m.tap(".ag-error button")
            saved(m)
            assert manager.writes[-2] == manager.writes[-1]
            d.tap('[form="ag-editor"]')
            expect(d.locator(".ag-error button").first).to_be_visible()
            expect(d.locator('[form="ag-editor"]')).to_be_disabled()
            expect(d.locator(".ag-error")).to_contain_text("Escolha outro horário")
            desk.check("disputa")
            assert desk.conflicts == 1
            assert len(get(c)["visits"]) == 2
            d.locator(".ag-error button").first.tap()
            expect(d.locator('[name="note"]')).to_have_value("Manter este detalhe")
            expect(d.locator("#ag-other")).to_contain_text("Inês")
            d.tap('[form="ag-editor"]')
            saved(d)
            saved_visits = get(c)["visits"]
            assert len(saved_visits) == 3
            assert [v["customer"] for v in saved_visits[1:]] == [customer, other]

            # Original survives a losing move. Explicit review precedes reschedule.
            target = f'[data-visit="{visit["id"]}"]'
            d.tap(target)
            d.tap("#ag-edit")
            d.fill('[name="start0"]', "15:15")
            d.fill('[name="start1"]', "16:00")
            d.tap('[form="ag-editor"]')
            d.tap(".ag-dialog .primary")
            expect(d.locator(".ag-error button").first).to_be_visible()
            assert get(c)["visits"][0]["start"] == 780
            d.locator(".ag-error button").first.tap()
            d.tap('[form="ag-editor"]')
            d.tap(".ag-dialog .primary")
            saved(d)
            updated = get(c)["visits"][0]
            assert updated["id"] == visit["id"] and updated["start"] != 780
            # Simultaneous edit of the same appointment. Compare versions, never
            # overwrite a colleague's untouched field with stale draft content.
            d.tap(target)
            d.tap("#ag-edit")
            d.fill('[name="note"]', "Preservar meu rascunho")
            post(c, "status", id=visit["id"], version=updated["version"], status="pending")
            d.tap('[form="ag-editor"]')
            d.tap(".ag-dialog .primary")
            d.get_by_role("button", name="Comparar com meu rascunho").tap()
            expect(d.locator(".ag-summary")).to_contain_text("Preservar meu rascunho")
            expect(d.locator(".ag-summary")).to_contain_text("A confirmar")
            desk.check("comparar")
            d.tap(".ag-dialog .primary")
            saved(d)
            latest = get(c)["visits"][0]
            assert latest["note"] == "Preservar meu rascunho" and latest["status"] == "pending"
            d.tap(target)
            d.tap("#ag-cancel")
            d.tap(".ag-dialog .danger")
            saved(d)
            final = get(c)["visits"][0]
            assert final["status"] == "cancelled" and len(final["history"]) == 6

            p.tap("#ag-block")
            grant(c, PRO, [], version=1)
            expect(p.locator(".ag-dialog")).not_to_be_visible()
            expect(p.locator(".ag-scroll")).to_contain_text("Nenhuma agenda atribuída")
            assert not p.locator("#ag-new,#ag-search,#ag-block").count()
            # Reception still has CRM access but lost all booking grants.
            grant(c, DESK, [], version=1)
            expect(d.locator("#ag-new")).to_have_count(0, timeout=12000)
            d.tap("nav .clientes")
            d.locator(".care-row").first.tap()
            expect(d.locator(".care-profile")).to_be_visible()
            expect(d.locator('[href*="#agenda/marcar/"]')).to_have_count(0)
            desk.check("ficha-sem-escrita")
            d.tap(".care-mobile a")
            d.tap('[data-action="profile"]')
            d.tap('[data-action="logout"]')
            expect(d.locator("#auth")).to_be_visible()
            for session in (manager, desk, pro):
                session.close()
        finally:
            browser.close()


def busy_day(c, staff, day):
    for idx, (name, title) in enumerate(
        [
            ("Mariana Campos", "Cabeleireira"),
            ("Ana Beatriz Silva", "Designer de unhas"),
            ("Iara Mendes", "Manicure"),
        ]
    ):
        member = post(
            c,
            "staff",
            name=name,
            title=title,
            days=list(range(1, 8)),
            start=480,
            end=1140,
            breaks=[dict(start=720 + idx * 15, end=780 + idx * 15)],
            skills=[dict(service="nail", minutes=15)] if idx else [dict(service="cut", minutes=60)],
        )["result"]["id"]
        staff.append(member)
    grant(c, DESK, staff, version=1)
    names = [
        "Beatriz Lima",
        "Ana Cristina Gomes de Moura Arruda",
        "Marcela Alves",
        "Alice Brioso",
        "Clara Batista",
        "Vera Monteiro",
        "Paula Nunes",
        "Mariana Sampaio",
        "Sofia Teodoro",
        "Laura Cardoso",
        "Beatriz Lima",
        "Letícia Morais",
        "Ione Santos",
        "Bruna Xavier",
        "Irene Gomes",
    ]
    times = [(495, 555, 630), (480, 540, 585), (480, 555, 645), (510, 555, 630), (495, 540, 615)]
    for idx, name in enumerate(names):
        col = idx // 3
        post(
            c,
            "visit",
            day=day,
            status=["pending", "confirmed", "booked"][(idx + col) % 3],
            customer=dict(name=name, phone=f"00000090{idx:03d}"),
            items=[
                dict(
                    staff=staff[col],
                    start=times[col][idx % 3],
                    service="cut" if col in [0, 2] else "nail",
                )
            ],
        )
    post(c, "block", day=day, staff=staff[-1], start=555, end=615, reason="Pausa")


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_breakpoints(engine, isolated):  # noqa: F811
    root = isolated("busy")
    with panel(root) as c, sync_playwright() as pw:
        _, _, users = register(c, root)
        hair, nails, day = setup(c, users)
        busy_day(c, [hair, nails], day)
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            for email, label in [(MANAGER, "gerente"), (DESK, "balcao"), (PRO, "profissional")]:
                session = Session(browser, c, 1440, email, users[email])
                p = session.p
                expect(p.locator(".ag-col")).to_have_count(1 if email == PRO else 5)
                for width in (1440, 1366, 820, 390, 320):
                    p.set_viewport_size(dict(width=width, height=900 if width > 400 else 844))
                    if width <= 390:
                        expect(p.locator(".ag-people")).to_be_visible()
                        p.tap(f'[data-p="{nails}"]')
                    expect(p.locator("#ag-pending")).to_be_visible()
                    session.check(label)
                    assert p.evaluate("""() =>
                     [...document.querySelectorAll('.ag-col')].every(col =>
                      [...col.querySelectorAll('.ag-event')].every((el,i,all) =>
                        !i || el.offsetTop >= all[i-1].offsetTop + all[i-1].offsetHeight - 1))""")
                p.tap("#ag-daylist")
                expect(p.locator("[data-booking]")).to_have_count(3)
                session.check(label + "-lista")
                p.keyboard.press("Escape")
                saved(p)
                p.tap("#ag-search")
                p.fill("#ag-find", "Paula" if email != PRO else "Clara")
                p.set_viewport_size(dict(width=320, height=480))
                expect(p.locator("#ag-results .ag-row")).to_have_count(1)
                session.check(label + "-busca")
                p.keyboard.press("Escape")
                session.close()
        finally:
            browser.close()


def test_enrollment_and_reset(tmp_path, isolated, free_tcp_port_factory):  # noqa: F811
    """Navigate both real HTTPS origins. Keep credentials and codes out of artifacts."""
    import secrets
    import time
    from threading import Thread

    import uvicorn
    from test_agenda_team53 import certificate

    from checks.livia.mailbox53 import mailbox
    from rj_studio_ai.livia_pg import app

    root = isolated("staff")
    cert, key = certificate(tmp_path)
    port, smtp, webmail = [free_tcp_port_factory() for _ in range(3)]
    host = "127.0.0.1"
    origin = f"https://{host}:{port}"
    password, mailbox_secret, new_secret = [secrets.token_urlsafe(20) for _ in range(3)]
    with (
        mailbox(
            {MANAGER: mailbox_secret}, smtp_port=smtp, port=webmail, certfile=cert, keyfile=key
        ) as inbox,
        sync_playwright() as pw,
    ):
        application = app.create_app(root, team=True, origin=origin, smtp_port=smtp, inbox=inbox)
        server = uvicorn.Server(
            uvicorn.Config(
                application,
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
        browser = pw.chromium.launch(channel="chrome")
        try:
            deadline = time.monotonic() + 25
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline
                time.sleep(0.04)
            # Trust this disposable certificate only inside a browser context
            # that cannot navigate or fetch outside the two loopback origins.
            context = browser.new_context(
                locale="pt-BR",
                viewport=dict(width=390, height=844),
                has_touch=True,
                ignore_https_errors=True,
                service_workers="block",
            )
            context.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith((origin + "/", inbox + "/"))
                    else route.abort()
                ),
            )
            p = context.new_page()
            p.set_default_timeout(18000)
            p.goto(origin)
            admin, initial = (root / "admin.txt").read_text().splitlines()
            p.fill("#email", admin)
            p.fill("#password", initial)
            p.tap("#auth .primary")
            p.tap('[data-action="company-new"]')
            p.fill('#company [name="name"]', "Salão Ipê")
            p.tap("#company .primary")
            expect(p.locator(".admin-row")).to_contain_text("Salão Ipê")
            p.tap('[href="#usuarios"]')
            p.tap('[data-action="user-new"]')
            p.fill('#user [name="email"]', MANAGER)
            p.select_option('#user [name="company"]', index=1)
            p.select_option('#user [name="role"]', "operator")
            p.fill('#user [name="password"]', password)
            p.tap("#user .primary")
            p.tap("[data-manager]")
            p.tap("#appoint-manager")
            expect(p.locator(".admin-row")).to_contain_text("Gerência da agenda")
            expect(p.locator("[data-manager]")).to_have_count(0)
            p.tap('[data-action="profile"]')
            p.tap('[data-action="logout"]')
            p.tap('[data-step="forgot"]')
            p.fill("#email", MANAGER)
            p.tap("#auth .primary")
            expect(p.locator("#code")).to_be_visible()
            if folder := os.getenv("LIVIA_EVIDENCE53"):
                p.screenshot(path=Path(folder) / "recuperar-chromium-390.png")
            with context.expect_page() as other:
                p.tap('#auth a[target="_blank"]')
            box = other.value
            box.wait_for_url(inbox + "/")
            assert not box.evaluate("window.opener !== null")
            box.fill('[name="email"]', MANAGER)
            box.fill('[name="password"]', mailbox_secret)
            with box.expect_response(lambda r: r.request.method == "POST") as submitted:
                box.tap("button")
            response = submitted.value
            assert response.ok, (response.status, response.request.headers.get("origin"))
            p.fill("#code", box.locator("code").inner_text())
            box.close()
            p.fill("#password", new_secret)
            p.tap("#auth .primary")
            expect(p.locator("#auth .hint")).to_contain_text("Senha alterada")
            p.fill("#password", new_secret)
            p.tap("#auth .primary")
            expect(p.locator("#ag-team")).to_be_visible()
            expect(p.locator(".ag-scroll")).to_contain_text("Cadastre profissionais")
            assert not (root / "mail").exists()
        finally:
            browser.close()
            server.should_exit = True
            thread.join(timeout=12)
            assert not thread.is_alive()
