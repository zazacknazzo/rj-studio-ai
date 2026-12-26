"""Open one isolated, persistent Mac lab. The launcher never sends a message."""

import argparse
import fcntl
import json
import os
import secrets
import subprocess
import sys
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from catalog52 import publication
from mailbox53 import mailbox
from rehearsal49 import OPERATOR, private_read

from rj_studio_ai.livia_pg import app, cluster
from rj_studio_ai.livia_pg.interactive import InteractiveAccess
from rj_studio_ai.waha_monthly_budget import MODEL, PRICE_VALID_UNTIL, configuration

BASE = Path(__file__).resolve().parents[2]
LOCAL = BASE / ".local"
ROOT = LOCAL / "equipe53"
PORT = 4353
DATABASE = 56655
URL = f"https://127.0.0.1:{PORT}"
DESK = "balcao@equipe.test"
PRO = "lia@equipe.test"
ROLES = {"agenda": DESK, "gerencia": OPERATOR, "profissional": PRO, "conversa": OPERATOR}


def certificate():
    import base64
    import hashlib
    import ipaddress

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    secret = LOCAL / "localhost.key"
    cert = LOCAL / "localhost.crt"
    if not cert.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        secret.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Lívia 53")])
        now = datetime.now(UTC)
        leaf = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(days=365))
            .add_extension(
                x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
                critical=False,
            )
            .sign(key, hashes.SHA256())
        )
        cert.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    public = (
        x509.load_pem_x509_certificate(cert.read_bytes())
        .public_key()
        .public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    )
    fingerprint = base64.b64encode(hashlib.sha256(public).digest()).decode()
    return str(cert), str(secret), fingerprint


def initialize():
    if ROOT.exists() or (LOCAL / "accounts").exists():
        raise SystemExit("A cópia já existe. Não recriar.")
    from fastapi.testclient import TestClient
    from test_agenda_chat import Reception
    from test_agenda_pg import post
    from test_memory_pg import field
    from test_pg_catalog import VOICE

    users = {
        email: dict(password=secrets.token_urlsafe(20), mail=secrets.token_urlsafe(20))
        for email in [OPERATOR, DESK, PRO]
    }
    (LOCAL / "accounts").write_text(json.dumps(users))
    with TestClient(
        app.create_app(ROOT, team=True), base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}
    ) as c:
        desk = Reception(c)
        desk.login(*(ROOT / "admin.txt").read_text().splitlines())
        desk.post(
            "admin/company", name="RJ Studio · Homologação", limit=200, paused=False, summary=True
        )
        (company,) = c.app.state.pumps
        (LOCAL / "company").write_text(company)
        for email, profile in users.items():
            desk.post(
                "admin/user",
                email=email,
                password=profile["password"],
                role="operator",
                company=company,
                active=True,
            )
        desk.post("admin/manager", company=company, email=OPERATOR)
        desk.login(OPERATOR, users[OPERATOR]["password"])
        services, team = publication("central")
        hours = dict(
            category="hours", topic="Funcionamento", statement="Todos os dias das 8h às 19h."
        )
        desk.post(
            "config",
            action="publish",
            revision=1,
            document=dict(personality=VOICE, items=[hours], services=services),
        )
        members = []
        for name, skills in [*team, ("Íris Santos", team[1][1]), ("Rita Luz", team[0][1])]:
            shift = post(
                c,
                "staff",
                name=name,
                start=480,
                end=1140,
                days=list(range(1, 8)),
                breaks=[dict(start=720, end=780)],
                skills=[dict(service=ref, minutes=duration) for ref, duration in skills],
            )
            members.append(shift["result"]["id"])
        for email, ids in ((DESK, members), (PRO, members[:1])):
            post(
                c,
                "grant",
                email=email,
                reception=email == DESK,
                rights=[dict(staff=k, read=True, write=True, block=True, fit=False) for k in ids],
            )
        field(desk, "Técnica", "choice", options=["Fita", "Microlink", "Queratina"])
        field(desk, "Quantidade", "number", unit="g")
        day = (
            date.fromisoformat(shift["today"]) + timedelta(days=int(shift["now"] >= 480))
        ).isoformat()
        for n, (name, staff, start, service) in enumerate(
            [
                ("Clara Jardim", 0, 540, "unha-m"),
                ("Mara Rocha", 1, 555, "tesoura"),
                ("Lara Mendes", 2, 630, "hidrata"),
                ("Dora Canto", 3, 510, "unha-p"),
                ("Sílvia Martins", 0, 840, "unha-p"),
                ("Tais Lopes", 2, 800, "tesoura"),
                ("Vera Souza", 3, 960, "unha-m"),
                ("Aline Sol", 1, 915, "escova:escova-2"),
            ]
        ):
            items = [dict(staff=members[staff], start=start, service=service)]
            if not n:
                items.append(dict(staff=members[staff], start=start + 30, service="unha-p"))
            post(
                c,
                "visit",
                day=day,
                customer=dict(name=name, phone=f"0099000{n:04}"),
                items=items,
                status="confirmed" if n % 3 else "pending",
            )
        post(
            c,
            "block",
            day=day,
            staff=members[2],
            start=960,
            end=1020,
            reason="Treinamento da equipe",
        )
    certificate()


def access(sha):
    file = LOCAL / "personal-authorization"
    if not file.exists():
        return
    policy = json.loads(private_read(file))
    expiry = datetime.fromisoformat(policy["expires_at"])
    if (
        policy["scope"] != "manual-only"
        or policy["mission"] != 53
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
        private_read(LOCAL / "company"),
        OPERATOR,
        key,
        limit_brl=policy["limit_brl"],
        expires_at=expiry,
    )


def run():
    import uvicorn

    sha = private_read(BASE / "revision")
    cert, key, _ = certificate()
    users = json.loads(private_read(LOCAL / "accounts"))
    cap = access(sha) if not args.manual else None
    with mailbox({k: v["mail"] for k, v in users.items()}, certfile=cert, keyfile=key) as inbox:
        panel = app.create_app(
            ROOT,
            team=True,
            capture=bool(cap),
            interactive=cap,
            origin=URL,
            smtp_port=4553,
            inbox=inbox,
        )
        (pump,) = panel.state.pumps.values()
        if pump.store.channel != "simulation-" + private_read(LOCAL / "company"):
            raise RuntimeError("Confira a empresa de homologação.")
        pump.store.lab_revision = sha
        (LOCAL / "server.pid").write_text(str(os.getpid()))
        (LOCAL / "mode").write_text("capture" if cap else "manual")
        uvicorn.run(
            panel,
            host="127.0.0.1",
            port=PORT,
            access_log=False,
            proxy_headers=False,
            ssl_keyfile=key,
            ssl_certfile=cert,
        )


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
        or "mac53.py --serve"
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
            if args.manual and private_read(LOCAL / "mode") != "manual":
                raise RuntimeError("O painel de captura está aberto.")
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
                [sys.executable, "checks/livia/mac53.py", "--serve"]
                + (["--manual"] if args.manual else []),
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
                "--ignore-certificate-errors-spki-list=" + certificate()[2],
                "--no-default-browser-check",
                "--disable-background-networking",
                "--start-maximized",
            ],
        )
        page = browser.new_page(no_viewport=not verify, locale="pt-BR")
        page.goto(URL)
        if not available() or page.url != URL + "/":
            raise RuntimeError("Origem incorreta.")
        email = ROLES[args.role]
        page.fill("#email", email)
        # If a tester changed this account, let them sign in or recover access.
        # Never record a replacement password, or keep trying the initial one.
        manual = LOCAL / ("login-" + email)
        if not manual.exists():
            page.fill("#password", json.loads(private_read(LOCAL / "accounts"))[email]["password"])
            with page.expect_response(lambda r: r.url == URL + "/api/login") as response:
                page.click("#auth .primary")
            if response.value.status in (401, 403):
                manual.touch(mode=0o600)
        page.wait_for_selector("#auth", state="detached", timeout=30000 if verify else 0)
        if verify:
            page.on("dialog", lambda dialog: dialog.dismiss())
        if args.role == "conversa":
            if private_read(LOCAL / "mode") != "capture":
                raise RuntimeError("O ensaio está em modo manual ou fora da validade do perfil.")
            page.goto(URL + "/laboratorio.html")
            page.wait_for_selector("#history option", state="attached")
            if private_read(BASE / "revision")[:9] not in page.locator("#mode").inner_text():
                raise RuntimeError("Revisão incorreta.")
            if verify:
                if page.locator("#view").count():
                    page.click("#view")
                assert "disponíveis" in page.locator("#usage").inner_text()
        else:
            page.wait_for_selector("#ag-date")
            page.wait_for_selector(".ag-scroll")
        if verify:
            page.screenshot(path=str(LOCAL / (args.role + ".png")))
        page.bring_to_front()
        print("Lívia 53 aberta", flush=True)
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
    parser.add_argument("--role", choices=ROLES, default="agenda")
    parser.add_argument("--manual", action="store_true")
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
