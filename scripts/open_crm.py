"""Open the dedicated Finder copy. No credentials in the app, URL or clipboard."""

import argparse
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

import open_agenda
from livia_crm import PORT, ROOT
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parents[1]
PG_CTL = BASE / "native/bin/pg_ctl"
URL = f"http://127.0.0.1:{PORT}"


def listening(port):
    return subprocess.run(
        ["/usr/sbin/lsof", "-nt", f"-iTCP:{port}", "-sTCP:LISTEN"],
        text=True,
        capture_output=True,
        check=False,
    ).stdout.split()


def available():
    listener = listening(PORT)
    if not listener:
        return False
    pid = (ROOT.parent / "server.pid").read_text().strip()
    if listener != [pid] or "scripts/livia_crm.py" not in subprocess.check_output(
        ["/bin/ps", "-p", pid, "-o", "command="], text=True
    ):
        raise RuntimeError("Porta do painel em uso.")
    return True


def ensure():
    with (BASE / ".local/launch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if available():
            return
        ctl = [str(PG_CTL), "-D", str(BASE / "data")]
        if subprocess.run([*ctl, "status"], capture_output=True).returncode:
            if listening(56459):
                raise RuntimeError("Porta do banco em uso.")
            subprocess.run([*ctl, "-l", str(BASE / "pg.log"), "-w", "start"], check=True)
        with (BASE / "server.log").open("a") as log:
            process = subprocess.Popen(
                [sys.executable, "scripts/livia_crm.py"],
                cwd=BASE,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
                env=dict(os.environ, LIVIA_PG_PORT="56459", LIVIA_COMPOSE="0"),
            )
        for _ in range(240):
            if process.poll() is not None:
                raise RuntimeError("Verifique o log local do painel.")
            if available():
                return
            time.sleep(0.5)
        raise RuntimeError("Tempo de abertura excedido.")


def window(role, verify):
    with sync_playwright() as api:
        browser = api.chromium.launch(
            channel="chrome",
            headless=verify,
            ignore_default_args=["--enable-automation"],
            args=[
                "--no-default-browser-check",
                "--disable-background-networking",
                "--start-maximized",
            ],
        )
        page = browser.new_page(no_viewport=True, locale="pt-BR")
        page.goto(URL)
        if not available() or not page.url.startswith(URL + "/"):
            raise RuntimeError("Painel não reconhecido.")
        open_agenda.ROOT = ROOT
        open_agenda.URL = URL
        open_agenda.display_preferences(page)
        user, password = (ROOT / (role + ".txt")).read_text().splitlines()
        page.fill("#email", user)
        page.fill("#password", password)
        page.click("#auth .primary")
        desk = role in ("gerencia", "recepcao", "turno")
        page.wait_for_url(URL + ("/#pendencias" if desk else "/#agenda"), timeout=45000)
        page.wait_for_selector(".care-list" if desk else "#ag-date", timeout=45000)
        page.bring_to_front()
        print(f"Lívia V2 aberta · {role}", flush=True)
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
        "--role", choices=["gerencia", "leitura", "helena", "recepcao", "turno"], default="recepcao"
    )
    args = parser.parse_args()
    ensure()
    window(args.role, args.verify)
