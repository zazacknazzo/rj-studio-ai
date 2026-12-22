"""Isolated Mac copy of the approved product. No channels, webhook or outbound provider."""

import argparse
import json
import os
import secrets
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

from rj_studio_ai.livia_pg import app, cluster
from rj_studio_ai.livia_pg.interactive import InteractiveAccess

EMAIL = "operador@livia.local"
PORT = 4242
ROOT = cluster.ROOT / "private-c"
ACCOUNT = ROOT / "operator.txt"


def initialize():
    if ROOT.exists():
        raise RuntimeError("Cópia já existente. Não sobrescrever.")
    with TestClient(app.create_app(ROOT), base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}) as c:

        def post(path, **values):
            response = c.post("/api/" + path, json=values)
            response.raise_for_status()
            return response.json()

        def login(email, password):
            token = post("login", email=email, password=password)["token"]
            c.headers["Authorization"] = "Bearer " + token

        login(*(ROOT / "admin.txt").read_text().splitlines())
        post(
            "admin/company",
            name="RJ Studio · Cópia privada",
            limit=10000,
            paused=False,
            summary=True,
        )
        key = next(iter(c.app.state.pumps))
        password = secrets.token_urlsafe(24)
        post(
            "admin/user", email=EMAIL, company=key, password=password, role="operator", active=True
        )
        login(EMAIL, password)
        voice = json.loads(Path("knowledge/rj-studio-c.json").read_text())
        post(
            "config",
            action="publish",
            revision=1,
            document=dict(personality=voice, items=[], services=[]),
        )
        with ACCOUNT.open("x") as file:
            file.write(f"{EMAIL}\n{password}\n{key}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Somente com nova verba autorizada e LIVIA_TEST_API_KEY de teste",
    )
    parser.add_argument(
        "--limit-brl",
        type=int,
        choices=range(1, 11),
        default=1,
        help="Teto acumulado autorizado da cópia privada, em reais",
    )
    args = parser.parse_args()
    if args.limit_brl != 1 and not args.interactive:
        parser.error("--limit-brl exige --interactive")
    os.umask(0o077)
    if cluster.LOCAL["host"] != "127.0.0.1" or cluster.LOCAL["port"] != 56442:
        raise SystemExit("Exige PostgreSQL isolado em LIVIA_PG_PORT=56442")
    app.ORIGIN = f"http://127.0.0.1:{PORT}"
    if args.init:
        initialize()
    email, _, company = ACCOUNT.read_text().splitlines()
    access = None
    if args.interactive:
        if not os.environ.get("LIVIA_TEST_API_KEY"):
            raise SystemExit("Credencial de teste ausente")
        access = InteractiveAccess(
            company, email, lambda: os.environ["LIVIA_TEST_API_KEY"], limit_brl=args.limit_brl
        )
    uvicorn.run(
        app.create_app(ROOT, interactive=access),
        host="127.0.0.1",
        port=PORT,
        access_log=False,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
