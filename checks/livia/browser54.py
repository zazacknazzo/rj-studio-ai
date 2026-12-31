"""Browser challenge and active-session revocation with no external network."""

import os
from urllib.parse import urlsplit
from uuid import uuid4

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import expect, sync_playwright
from test_agenda_online54 import ADMIN, MANAGER, ORIGIN, configuration, served
from test_agenda_online54 import fresh as isolated  # noqa: F401
from test_agenda_online54 import mailbox as delivered  # noqa: F401

pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_BROWSER54") != "1",
    reason="isolated PostgreSQL + Playwright Chromium and WebKit required",
)


def access(browser, c, width, email, inbox, issues):
    context = browser.new_context(
        locale="pt-BR",
        reduced_motion="reduce",
        has_touch=True,
        service_workers="block",
        viewport=dict(width=width, height=844),
    )

    def intercept(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ORIGIN + "/") or path in {"/api/action", "/api/inbox"}:
            issues.append("unexpected destination")
            route.abort()
            return
        result = c.request(
            request.method,
            request.url,
            content=request.post_data_buffer,
            headers={
                k: v
                for k, v in request.headers.items()
                if k in {"origin", "content-type", "authorization", "if-none-match"}
            },
        )
        if result.status_code >= 500:
            issues.append((path, result.status_code))
        route.fulfill(status=result.status_code, headers=dict(result.headers), body=result.content)

    context.route("**/*", intercept)
    p = context.new_page()
    p.set_default_timeout(18000)
    p.on("pageerror", lambda e: issues.append(str(e)))
    p.goto(ORIGIN + "/#convite")
    expect(p.get_by_label("Código de acesso")).to_be_visible()
    expect(p).to_have_url(ORIGIN + "/")
    p.tap('[data-step="login"]')
    expect(p.locator("#auth .primary")).to_have_text("Receber código")
    expect(p.locator("#auth")).not_to_contain_text("senha")
    p.fill("#email", email)
    if email == ADMIN:
        p.tap("#auth .primary")
        expect(p.locator("#code")).to_be_visible()
        old = inbox[email][0]
        p.tap("[data-resend]")
        expect(p.locator("[data-resend]")).to_be_enabled()
        p.fill("#code", old)
        p.tap("#auth .primary")
        expect(p.locator("#auth .error")).to_contain_text("Confira o e-mail")
        p.goto("about:blank")
        p.goto(ORIGIN + "/#codigo")
        expect(p.get_by_label("Código de acesso")).to_be_visible()
        expect(p).to_have_url(ORIGIN + "/")
        p.fill("#email", email)
    else:
        p.tap('[data-step="code"]')
    expect(p.locator("#email")).to_have_value(email)
    assert not p.locator("#password, [name=otp], .factor-key").count()
    assert p.evaluate("() => sessionStorage.length") == 0
    assert p.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
    p.fill("#code", inbox[email][0])
    with p.expect_response(ORIGIN + "/api/login") as login:
        p.tap("#auth .primary")
    assert login.value.ok
    expect(p.locator('[data-action="profile"]')).to_be_visible()
    assert not p.locator(".factor-key").count()
    return p


@pytest.mark.parametrize("engine,width", [("chromium", 390), ("webkit", 320)])
def test_invitation_to_suspension(engine, width, isolated, delivered):  # noqa: F811
    with served(isolated("site"), configuration(), True) as c, sync_playwright() as pw:
        issues = []
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        try:
            a = access(browser, c, 1366, ADMIN, delivered, issues)
            a.tap('[data-action="user-new"]')
            assert not a.locator("#user [name=password]").count()
            a.fill('#user [name="email"]', MANAGER)
            a.select_option('#user [name="role"]', "operator")
            a.tap("#user .primary")
            expect(a.locator("#dialog-title")).to_have_text("Convite enviado")
            a.tap("dialog .primary")
            assert not a.locator("[data-manager]").count()
            p = access(browser, c, width, MANAGER, delivered, issues)
            expect(p.locator("main h1")).to_have_text("Primeiro acesso concluído")
            a.tap('[data-action="refresh"]')
            a.tap("[data-manager]")
            a.tap("#appoint-manager")
            expect(a.locator(".admin-row p")).to_contain_text("Gerência")
            p.tap('[data-action="normal"]')
            expect(p.locator("#ag-date")).to_be_visible(timeout=24000)
            p.tap("main [data-start-guide]")
            expect(p.locator("#dialog-title")).to_have_text("Configurar a agenda")
            p.check('.start-guide [value="catalog"]')
            p.tap(".start-example summary")
            expect(p.locator(".start-example small")).to_contain_text("Nada é salvo ou enviado")
            p.tap(".start-guide .primary")
            p.reload()
            expect(p.locator("#ag-date")).to_be_visible(timeout=24000)
            p.tap('[data-action="profile"]')
            p.tap("dialog [data-start-guide]")
            expect(p.locator('.start-guide [value="catalog"]')).to_be_checked()
            expect(p.locator(".start-progress span")).to_have_text("1 de 4")
            assert p.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
            assert p.locator("dialog[open]").evaluate("d => d.scrollWidth === d.clientWidth")
            p.tap(".start-guide .primary")
            a.tap("[data-edit]")
            a.uncheck('#user [name="active"]')
            a.tap("#user .primary")
            a.tap(".account-review .primary")
            expect(a.locator(".admin-row .tag")).to_have_text("Revogado")
            expect(p.locator("#auth h1")).to_have_text("Acesso da equipe", timeout=15000)
            assert not p.locator("#ag-date").count()
            assert not p.evaluate(
                "Object.keys(sessionStorage).some(k=>k.startsWith('livia.guide.'))"
            )
            assert not issues, issues
        finally:
            browser.close()


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 375)])
def test_install_and_google_selection(engine, width, isolated, monkeypatch, delivered):  # noqa: F811
    from rj_studio_ai.livia_pg import google_login

    def provider(keys, client, form):
        assert form.credential == "fixture"
        return ADMIN, "signed-subject"

    monkeypatch.setattr(google_login, "validate", provider)
    cfg = configuration().model_copy(
        update={"google_client_id": "123-test.apps.googleusercontent.com"}
    )
    with served(isolated("google"), cfg, True) as c, sync_playwright() as pw:
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        api = c.app.state.accounts
        with api._connect() as db:
            db.execute(
                "INSERT INTO accounts(email,role,active,revision,password_hash,company) "
                "SELECT %s,'operator',true,%s,%s,key FROM companies",
                (ADMIN.replace("@", "+agenda@"), uuid4().hex, api._dummy),
            )
        errors = []
        requests = []
        available = True

        def route(r):
            req = r.request
            if req.url.startswith("https://accounts.google.com/gsi/client?"):
                if not available:
                    return r.abort()
                return r.fulfill(
                    content_type="text/javascript",
                    body="""
                window.google={accounts:{id:{
                    initialize(o){this.options=o},
                    renderButton(target){
                        const b=document.createElement('button')
                        b.textContent="Google"
                        b.onclick=()=>this.options.callback({credential:'fixture'})
                        target.append(b)
                    }
                }}}
                """,
                )
            if not req.url.startswith(ORIGIN + "/"):
                errors.append("unexpected destination")
                return r.abort()
            path = urlsplit(req.url).path
            if path == "/api/google/confirm":
                requests.append(req.post_data_json)
            result = c.request(
                req.method,
                req.url,
                content=req.post_data_buffer,
                headers={
                    k: v
                    for k, v in req.headers.items()
                    if k in {"origin", "content-type", "authorization", "if-none-match"}
                },
            )
            return r.fulfill(
                status=result.status_code, headers=dict(result.headers), body=result.content
            )

        try:
            p = browser.new_page(viewport=dict(width=width, height=820), reduced_motion="reduce")
            p.route("**/*", route)
            p.on("pageerror", lambda err: errors.append(str(err)))
            p.goto(ORIGIN + "/#instalar")
            expect(p.locator("[data-install-guide]")).to_be_visible()
            p.locator('dialog[open] [data-action="close"]').click()
            expect(p).to_have_url(ORIGIN + "/")
            expect(p.locator("#auth .primary")).to_have_text("Receber código")
            assert not p.locator("#password, #code, [name=otp], .factor-key").count()
            p.frame_locator("[data-google]").get_by_text("Google").click()
            p.locator('[data-profile="agenda"]').click()
            expect(p.locator("main h1")).to_have_text("Primeiro acesso concluído")
            assert len(requests) == 1 and requests[0]["profile"] == "agenda"
            assert set(requests[0]) == {"profile", "proof"}
            assert p.evaluate("() => !!sessionStorage.getItem('livia.pilot')")
            assert requests[0]["proof"] not in p.evaluate("() => JSON.stringify(sessionStorage)")
            assert not p.locator("#password, #code, [name=otp], .factor-key").count()
            assert p.evaluate("() => document.documentElement.scrollWidth<=innerWidth")
            assert not delivered

            # One eligible profile should go directly to the administration.
            with api._connect() as db:
                db.execute("UPDATE accounts SET active=false WHERE role='operator'")
            p.evaluate("() => sessionStorage.clear()")
            p.goto(ORIGIN + "/")
            p.frame_locator("[data-google]").get_by_text("Google").click()
            expect(p.locator('[data-action="user-new"]')).to_be_visible()
            assert len(requests) == 2 and requests[1]["profile"] == "admin"
            assert not delivered

            # Simulate an unavailable Google script, then complete the email path.
            available = False
            p.evaluate("() => sessionStorage.clear()")
            p.goto(ORIGIN + "/")
            expect(p.locator(".google-area")).to_contain_text("Entre por e-mail")
            p.fill("#email", ADMIN)
            p.click("#auth .primary")
            expect(p.locator("#code")).to_be_visible()
            p.fill("#code", delivered[ADMIN][0])
            p.click("#auth .primary")
            expect(p.locator('[data-action="user-new"]')).to_be_visible()
            assert not errors
        finally:
            browser.close()


@pytest.mark.parametrize("engine,width", [("chromium", 768), ("webkit", 320)])
def test_online_retry_and_pasted_code(engine, width, isolated):  # noqa: F811
    with served(isolated("retry"), configuration(), True) as c, sync_playwright() as pw:
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        errors, posts = [], []
        contexts = 0

        def intercept(route):
            nonlocal contexts
            req = route.request
            path = urlsplit(req.url).path
            if req.url.startswith(ORIGIN + "/"):
                if req.method == "GET" and path == "/api/context":
                    contexts += 1
                    if contexts == 1:
                        return route.fulfill(status=503, json={})
                if req.method == "GET" and (path == "/api/context" or not path.startswith("/api/")):
                    result = c.get(req.url)
                    return route.fulfill(
                        status=result.status_code,
                        headers=dict(result.headers),
                        body=result.content,
                    )
                if req.method == "POST" and path in {"/api/login/code", "/api/login"}:
                    posts.append((path, req.post_data_json))
                    if path == "/api/login/code":
                        return route.fulfill(json={"ok": True})
                    return route.fulfill(status=401, json={})
            errors.append("unexpected request")
            return route.abort()

        try:
            p = browser.new_page(
                viewport=dict(width=width, height=844),
                reduced_motion="reduce",
                locale="pt-BR",
                service_workers="block",
            )
            p.on("pageerror", lambda error: errors.append(str(error)))
            p.route("**/*", intercept)
            p.goto(ORIGIN + "/#instalar")
            retry = p.get_by_role("button", name="Tentar novamente")
            expect(retry).to_be_visible()
            expect(p.locator("#password, #email, #code")).to_have_count(0)
            retry.click()
            expect(p.locator("[data-install-guide]")).to_be_visible()
            assert contexts == 2
            p.keyboard.press("Escape")
            expect(p.locator("dialog[open]")).to_have_count(0)
            expect(p).to_have_url(ORIGIN + "/")
            expect(p.locator("#password, [data-google]")).to_have_count(0)

            email = "ana+agenda@agenda.test"
            p.fill("#email", email)
            p.press("#email", "Enter")
            code = p.locator("#code")
            expect(code).to_be_focused()
            expect(code).to_have_attribute("autocomplete", "one-time-code")
            expect(code).to_have_attribute("inputmode", "numeric")
            code.evaluate("""field => {
                const data = new DataTransfer();
                data.setData("text/plain", "0123-4567");
                const paste = new Event("paste", {bubbles: true, cancelable: true});
                Object.defineProperty(paste, "clipboardData", {value: data});
                field.dispatchEvent(paste);
            }""")
            expect(code).to_have_value("01234567")
            sent = ("/api/login/code", {"email": email})
            assert posts == [sent]
            p.click("#auth .primary")
            expect(p.locator("#auth .error")).to_contain_text("Confira o e-mail")
            expect(code).to_be_editable()
            code.fill("01234568")
            p.locator('[data-step="login"]').press("Enter")
            expect(p.locator("#email")).to_have_value(email)
            expect(code).to_have_count(0)
            assert posts == [sent, ("/api/login", {"email": email, "code": "01234567"})]
            assert p.evaluate("() => sessionStorage.length === 0")
            assert not errors, errors
        finally:
            browser.close()
