"""A real loopback server is needed for 304, which WebKit cannot emulate with route.fulfill."""

import os
import socket
import threading

import pytest
import uvicorn
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright
from test_agenda_pg import MANAGER, appointment, login, post
from test_agenda_team53 import DESK, grant, panel, register, setup
from test_agenda_team53 import fresh as disposable

from rj_studio_ai.livia_pg import app

fresh = disposable
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_BROWSER54") != "1",
    reason="temporary PostgreSQL and Chrome/WebKit only",
)


@pytest.mark.parametrize("engine", ["chromium", "webkit"])
def test_conditional_poll_and_loss_of_access(fresh, engine):
    root = fresh("poll")
    with panel(root) as c:
        _, _, users = register(c, root)
        hair, nails, day = setup(c, users)
        post(c, "visit", day=day, **appointment(hair, 960))
    with socket.socket(socket.AF_INET) as sock:
        sock.bind(("127.0.0.1", 0))
        origin = f"http://127.0.0.1:{sock.getsockname()[1]}"
        sock.listen(25)
        application = app.create_app(root, team=True, origin=origin)
        actual = []

        @application.middleware("http")
        async def monitor(request, next_handler):
            result = await next_handler(request)
            if request.url.path == "/api/agenda" and request.method == "GET":
                actual.append(result.status_code)
            return result

        admin = TestClient(application, base_url=origin, headers={"Origin": origin})
        config = uvicorn.Config(application, log_level="error", access_log=False, host="127.0.0.1")
        server = uvicorn.Server(config)
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            login(admin, MANAGER, users[MANAGER])
            with sync_playwright() as pw:
                browser = getattr(pw, engine).launch(
                    channel="chrome" if engine == "chromium" else None
                )
                ctx = browser.new_context(
                    locale="pt-BR",
                    reduced_motion="reduce",
                    has_touch=True,
                    service_workers="block",
                    viewport=dict(width=390, height=844),
                )
                errors = []
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(origin)
                page.fill("#email", DESK)
                page.fill("#password", users[DESK])
                page.click("#auth .primary")
                page.wait_for_selector("#ag-date", timeout=15000)
                for _ in range(3):
                    page.tap("#ag-next")
                page.wait_for_selector("[data-visit]", timeout=5000)
                for _ in range(12):
                    page.wait_for_timeout(1000)
                    if 304 in actual:
                        break
                assert actual[0] == 200 and 304 in actual
                offline = page.locator("body").get_by_text("Sem conexão", exact=False)
                assert not offline.count()
                assert page.locator("[data-visit]").count() > 0
                grant(admin, DESK, [nails], version=1)
                page.wait_for_selector("[data-visit]", state="detached", timeout=10000)
                assert 200 in actual[actual.index(304) + 1 :]
                assert page.locator("#ag-date").is_visible()
                assert not errors and not offline.count()
                print(engine, actual)
                ctx.close()
                browser.close()
        finally:
            admin.close()
            server.should_exit = True
            worker.join(10)
            assert not worker.is_alive()
