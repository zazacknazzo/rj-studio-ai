"""Browser challenge and active-session revocation with no external network."""

import os
import secrets
from urllib.parse import urlsplit

import pytest

pytest.importorskip("playwright")
pytest.importorskip("pyotp")
import pyotp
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
    expect(p.get_by_label("Código do convite")).to_be_visible()
    expect(p).to_have_url(ORIGIN + "/")
    p.tap('[data-step="login"]')
    p.fill("#email", email)
    expect(p.locator('[data-step="forgot"]')).to_have_text("Esqueci minha senha")
    expect(p.locator('[data-step="reset"]')).to_have_text("Ativar meu convite")
    if email == ADMIN:
        p.tap('[data-step="forgot"]')
        p.tap("#auth .primary")
        expect(p.get_by_label("Código de recuperação")).to_be_visible()
        p.goto("about:blank")
        p.goto(ORIGIN + "/#recuperar")
        expect(p.get_by_label("Código de recuperação")).to_be_visible()
        expect(p).to_have_url(ORIGIN + "/")
        p.fill("#email", email)
    else:
        p.tap('[data-step="reset"]')
        expect(p.get_by_label("Código do convite")).to_be_visible()
    expect(p.locator("#code")).to_be_visible()
    password = secrets.token_urlsafe(26)
    p.fill("#code", inbox[email][0])
    p.fill("#password", password)
    with p.expect_response(ORIGIN + "/api/reset") as reset:
        p.tap("#auth .primary")
    assert reset.value.ok
    expect(p.locator("#auth h1")).to_have_text("Configure seu autenticador")
    expect(p.locator(".factor-account")).to_have_text(email)
    assert not p.locator("#password, #code").count()
    assert p.evaluate("() => sessionStorage.length") == 0
    secret = p.locator(".factor-key code").inner_text()
    assert p.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
    p.fill('[name="otp"]', pyotp.TOTP(secret).now())
    p.tap("#auth .primary")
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
def test_install_and_google_selection(engine, width, isolated):  # noqa: F811
    cfg = configuration().model_copy(
        update={"google_client_id": "123-test.apps.googleusercontent.com"}
    )
    with served(isolated("google"), cfg, True) as c, sync_playwright() as pw:
        browser = getattr(pw, engine).launch(channel="chrome" if engine == "chromium" else None)
        errors = []
        requests = []

        def route(r):
            req = r.request
            if req.url.startswith("https://accounts.google.com/gsi/client?"):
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
            if path == "/api/google/verify":
                assert req.post_data_json["credential"] == "fixture"
                assert len(req.post_data_json["nonce"]) == 43
                return r.fulfill(
                    json=dict(proof="proof", profiles=["admin", "agenda"], email=ADMIN)
                )
            if path == "/api/google/confirm":
                requests.append(req.post_data_json)
                return r.fulfill(json=dict(challenge="otp"))
            result = c.request(
                req.method,
                req.url,
                content=req.post_data_buffer,
                headers={k: v for k, v in req.headers.items() if k in {"origin", "content-type"}},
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
            p.frame_locator("[data-google]").get_by_text("Google").click()
            p.locator('[data-profile="agenda"]').click()
            expect(p.locator('#auth [name="otp"]')).to_be_visible()
            assert requests == [dict(proof="proof", profile="agenda")]
            assert p.evaluate("() => sessionStorage.length===0")
            assert p.evaluate("() => document.documentElement.scrollWidth<=innerWidth")
            assert not errors
        finally:
            browser.close()
