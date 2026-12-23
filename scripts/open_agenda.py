"""Reopen the Mac demo in its own Chrome window. No URL or clipboard credential."""

import argparse
import os
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from livia_agenda import PORT, ROOT
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PG_CTL = ROOT.parent / "node_modules/@embedded-postgres/darwin-arm64/native/bin/pg_ctl"
URL = f"http://127.0.0.1:{PORT}"


def serving():
    listener = subprocess.run(
        ["/usr/sbin/lsof", "-nt", f"-iTCP:{PORT}", "-sTCP:LISTEN"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    if not listener:
        return False
    pid = (ROOT.parent / "server.pid").read_text().strip()
    if listener != [pid] or "scripts/livia_agenda.py" not in subprocess.check_output(
        ["/bin/ps", "-p", pid, "-o", "command="], text=True
    ):
        raise RuntimeError("Porta ocupada por outro processo.")
    return True


def ensure_server():
    if serving():
        return
    pg = [str(PG_CTL), "-D", str(ROOT.parent / "data")]
    if subprocess.run([*pg, "status"], capture_output=True).returncode:
        subprocess.run([*pg, "-l", str(ROOT.parent / "pg.log"), "-w", "start"], check=True)
    with (ROOT.parent / "server.log").open("a") as log:
        process = subprocess.Popen(
            [sys.executable, "scripts/livia_agenda.py"],
            cwd=REPO,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
            env=dict(os.environ, LIVIA_PG_PORT="56447", LIVIA_COMPOSE="0"),
        )
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError("Confira server.log na pasta privada da homologação.")
        if serving():
            return
        time.sleep(0.5)
    raise RuntimeError("A abertura demorou além do esperado.")


def open_window(role, verify):
    with sync_playwright() as api:
        browser = api.chromium.launch(
            channel="chrome",
            headless=verify,
            ignore_default_args=["--enable-automation"],
            args=[
                "--start-maximized",
                "--no-default-browser-check",
                "--disable-background-networking",
            ],
        )
        page = browser.new_page(no_viewport=True, locale="pt-BR")
        page.goto(URL)
        if not serving() or not page.url.startswith(URL + "/"):
            raise RuntimeError("Instalação local não reconhecida.")
        user, password = (ROOT / (role + ".txt")).read_text().splitlines()
        page.fill("#email", user)
        page.fill("#password", password)
        page.click("#auth .primary")
        page.wait_for_selector("#ag-date")
        sample = date.fromisoformat((ROOT / "day").read_text())
        today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
        if 0 < (sample - today).days <= 2:
            for _ in range((sample - today).days):
                page.click("#ag-next")
        elif sample < today:
            page.click("#ag-date")
            page.locator('dialog[open] input[type="date"]').fill(sample.isoformat())
            page.get_by_role("button", name="Ver agenda", exact=True).click()
        page.wait_for_selector(".ag-scroll .ag-event" if verify else ".ag-scroll")
        page.bring_to_front()
        print(f"Agenda aberta · {role}", flush=True)
        if not verify:
            while browser.is_connected() and not page.is_closed():
                try:
                    page.wait_for_event("close", timeout=0)
                except Exception:
                    if not page.is_closed():
                        raise
        browser.close()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--role", choices=["gerencia", "recepcao", "helena", "leitura"], default="gerencia"
    )
    args = parser.parse_args()
    ROOT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ensure_server()
    open_window(args.role, args.verify)
