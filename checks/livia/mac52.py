"""Open one isolated, persistent Mac lab. The launcher never sends a message."""

import argparse
import fcntl
import json
import os
import secrets
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from catalog52 import configure
from rehearsal49 import OPERATOR, open_panel, private_read

from rj_studio_ai.livia_pg import app, cluster
from rj_studio_ai.livia_pg.interactive import InteractiveAccess
from rj_studio_ai.waha_monthly_budget import MODEL, PRICE_VALID_UNTIL, configuration

BASE = Path(__file__).resolve().parents[2]
LOCAL = BASE / ".local"
ROOT = LOCAL / "personal52"
PORT = 4253
DATABASE = 56558
URL = f"http://127.0.0.1:{PORT}"


def initialize():
    if ROOT.exists():
        raise SystemExit("A cópia já existe. Não recriar.")
    secret = secrets.token_urlsafe(30)
    with open_panel(ROOT) as c:
        company = configure(ROOT, c, secret)
    (LOCAL / "operator").write_text(secret)
    (LOCAL / "company").write_text(company)


def access(sha):
    file = LOCAL / "personal-authorization"
    if not file.exists():
        return
    policy = json.loads(private_read(file))
    expiry = datetime.fromisoformat(policy["expires_at"])
    if (
        policy["scope"] != "manual-only"
        or policy["mission"] != 52
        or not policy["reference"]
        or policy["sha"] != sha
        or policy["model"] != MODEL
        or expiry > datetime.fromtimestamp(PRICE_VALID_UNTIL / 1000, UTC)
    ):
        raise SystemExit("Confira a autorização privada.")
    if datetime.now(UTC) >= expiry:
        return
    configuration(int(datetime.now(UTC).timestamp() * 1000))

    def key():
        if datetime.now(UTC) >= expiry:
            raise ValueError("Prazo encerrado.")
        return private_read(Path(private_read(LOCAL / "test-key-path")))

    return InteractiveAccess(
        private_read(LOCAL / "company"), OPERATOR, key, limit_brl=policy["limit_brl"]
    )


def run():
    import uvicorn

    sha = private_read(BASE / "revision")
    app.ORIGIN = URL
    cap = access(sha)
    demo = app.create_app(ROOT, agenda_demo=True, interactive=cap)
    (pump,) = demo.state.pumps.values()
    if pump.store.channel != "simulation-" + private_read(LOCAL / "company"):
        raise SystemExit("Empresa do laboratório divergente.")
    pump.store.lab_revision = sha
    (LOCAL / "server.pid").write_text(str(os.getpid()))
    uvicorn.run(demo, host="127.0.0.1", port=PORT, access_log=False, proxy_headers=False)


def pids(port):
    return subprocess.run(
        ["/usr/sbin/lsof", "-nt", f"-iTCP:{port}", "-sTCP:LISTEN"],
        check=False,
        capture_output=True,
        text=True,
    ).stdout.split()


def available():
    found = pids(PORT)
    if not found:
        return False
    pid = private_read(LOCAL / "server.pid")
    if (
        found != [pid]
        or "mac52.py --serve"
        not in subprocess.check_output(["/bin/ps", "-p", pid, "-o", "command="], text=True)
        or "n" + str(BASE)
        not in subprocess.check_output(
            ["/usr/sbin/lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], text=True
        ).splitlines()
    ):
        raise RuntimeError("A porta já está em uso.")
    return True


def ensure():
    with (LOCAL / "launch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if available():
            return
        cmd = [str(BASE / "native/bin/pg_ctl"), "-D", str(BASE / "data")]
        if subprocess.run([*cmd, "status"], capture_output=True).returncode:
            if pids(DATABASE):
                raise RuntimeError("Porta do banco ocupada.")
            subprocess.run([*cmd, "-l", str(BASE / "pg.log"), "-w", "start"], check=True)
        if pids(DATABASE) != [(BASE / "data/postmaster.pid").read_text().splitlines()[0]]:
            raise RuntimeError("Confira o banco isolado.")
        with (BASE / "server.log").open("a") as log:
            proc = subprocess.Popen(
                [sys.executable, "checks/livia/mac52.py", "--serve"],
                cwd=BASE,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError("Confira o log do painel.")
            if available():
                return
            time.sleep(0.5)
        raise RuntimeError("Painel indisponível.")


def window(verify):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as browser_api:
        browser = browser_api.chromium.launch(
            channel="chrome",
            headless=verify,
            ignore_default_args=["--enable-automation"],
            args=[
                "--no-default-browser-check",
                "--disable-background-networking",
                "--start-maximized",
            ],
        )
        page = browser.new_page(no_viewport=not verify, locale="pt-BR")
        page.goto(URL)
        if not available() or page.url != URL + "/":
            raise RuntimeError("Origem incorreta.")
        page.fill("#email", OPERATOR)
        page.fill("#password", private_read(LOCAL / "operator"))
        page.click("#auth .primary")
        page.wait_for_selector("#auth", state="detached")
        if verify:
            page.on("dialog", lambda dialog: dialog.dismiss())
        page.goto(URL + "/laboratorio.html")
        if verify:
            page.wait_for_selector("#history option", state="attached")
        else:
            # Wait until the owner has answered the startup confirmation.
            page.wait_for_selector("#history option", state="attached", timeout=0)
        if private_read(BASE / "revision")[:9] not in page.locator("#mode").inner_text():
            raise RuntimeError("Revisão incorreta.")
        page.bring_to_front()
        print("Lívia 52 aberta", flush=True)
        if not verify:
            try:
                page.wait_for_event("close", timeout=0)
            except Exception:
                if not page.is_closed():
                    raise
        browser.close()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for option in ["initialize", "serve", "verify"]:
        group.add_argument("--" + option, action="store_true")
    args = parser.parse_args()
    if (
        cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] != DATABASE
        or cluster.ROOT != LOCAL
        or os.environ.get("LIVIA_INTERPRETATION") != "contextual"
    ):
        parser.error("Use apenas a instalação isolada.")
    if args.initialize:
        initialize()
    elif args.serve:
        run()
    else:
        ensure()
        window(args.verify)
