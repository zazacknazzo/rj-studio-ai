"""Browser exercises with a disposable installation and a mailbox in memory."""

import os
import socket
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from types import SimpleNamespace

import pytest
import uvicorn
from tribel_lab import ADMIN, Web

from rj_studio_ai.tribel.http import create_app

browser_only = pytest.mark.skipif(
    os.getenv("LIVIA_BROWSER54") != "1", reason="Playwright and loopback"
)


@contextmanager
def browser(
    store, engine="chromium", width=1366, *, web=None, height=None, worker=True, onboarding=None
):
    pw = pytest.importorskip("playwright.sync_api")
    web = web or Web(store)
    with socket.socket() as handle, pw.sync_playwright() as api:
        handle.bind(("127.0.0.1", 0))
        host, port = handle.getsockname()
        origin = f"http://{host}:{port}"
        settings = web.settings.model_copy(update={"origin": origin})
        app = create_app(
            store,
            settings,
            deliver=web.codes.__setitem__,
            keys=web.keys,
            provider=web.provider,
            onboarding=onboarding,
        )
        config = uvicorn.Config(
            app,
            host=host,
            port=port,
            access_log=False,
            proxy_headers=False,
            ws="none",
            log_level="error",
            loop="asyncio",
        )
        service = uvicorn.Server(config)
        thread = Thread(target=service.run, kwargs={"sockets": [handle]}, daemon=True)
        thread.start()
        try:
            begin = time.monotonic()
            while not service.started and thread.is_alive() and time.monotonic() - begin < 10:
                time.sleep(0.01)
            assert service.started
            driver = getattr(api, engine).launch()
            ctx = driver.new_context(
                locale="pt-BR",
                viewport={"width": width, "height": height or (860 if width > 780 else 844)},
                has_touch=width <= 760,
                reduced_motion="reduce",
                service_workers="allow" if worker else "block",
            )
            page = ctx.new_page()
            page.set_default_timeout(8500)
            errors = []

            def allow(route):
                if route.request.url.startswith(origin + "/"):
                    return route.continue_()
                errors.append("external")
                route.abort()

            ctx.route("**/*", allow)
            page.on("pageerror", lambda e: errors.append(str(e)[:180]))

            def capture(name):
                page.evaluate("document.fonts.ready")
                folder = os.getenv("TRIBEL_FIXTURE_SCREENSHOTS")
                if folder:
                    # Let live announcements finish before saving optional evidence.
                    pw.expect(page.locator("#notice")).to_be_empty(timeout=7000)
                    page.screenshot(path=str(Path(folder) / f"{name}-{engine}-{width}.png"))
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                assert not errors, errors[:2]

            def enter(email=ADMIN):
                page.locator("#email").fill(email)
                page.get_by_role("button", name="Receber código").click()
                page.locator("#code").wait_for()
                page.locator("#code").fill(web.codes[email])
                page.locator("#auth button[type=submit]").click()

            def resume_admin(token):
                # Use the administrator's already verified local session. This
                # fixture must not request another OTP during its cooldown.
                page.goto(origin)
                page.evaluate(
                    """token=>sessionStorage.setItem('tribel.tab.v7',JSON.stringify({
                       token,scope:"tribel",expires:new Date(Date.now()+600000).toISOString()
                     }))""",
                    token,
                )
                page.reload()
                page.locator("#risks").wait_for()
                return page

            def navigate(route):
                # Login may still be filling the rail. Decide the menu only once it is ready.
                page.locator("#rail:not([hidden]) .nav-link").first.wait_for(state="attached")
                selector = f'a[href="#{route}"]'
                prefix = ".mobile-nav " if width <= 759 else ".nav-list "
                if not page.locator(prefix + selector).count():
                    menu = "[data-menu]" if width <= 759 else "[data-account]"
                    page.locator(menu).click()
                    page.locator("#modal " + selector).click()
                else:
                    page.locator(prefix + selector).click()

            def create(
                vertical, name="Estúdio Aurora", email="gestao@aurora.test", *, registration=None
            ):
                from rj_studio_ai.tribel import provision

                page.goto(origin)
                enter(email)
                page.locator(f'input[value="{vertical}"]').check()
                page.locator("#create input[name=name]").fill(name)
                if registration:
                    capture(registration)
                page.locator("#create button[type=submit]").click()
                page.locator("[data-check]").wait_for()
                assert provision.provision_one(store)
                page.locator(".hero").wait_for()

            try:
                yield SimpleNamespace(
                    navigate=navigate,
                    create=create,
                    page=page,
                    ctx=ctx,
                    web=web,
                    origin=origin,
                    enter=enter,
                    resume_admin=resume_admin,
                    capture=capture,
                    errors=errors,
                    expect=pw.expect,
                )
                assert not errors, errors[:3]
            finally:
                ctx.close()
                driver.close()
        finally:
            service.should_exit = True
            thread.join(9)
            assert not thread.is_alive()
