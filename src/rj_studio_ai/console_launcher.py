"""Launch the existing local services and open the console without exposing keys."""

import argparse
import contextlib
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import httpx
import uvicorn
from dotenv import dotenv_values

from rj_studio_ai.container_runtime import ensure_container_engine


def main():
    parser = argparse.ArgumentParser(description="Console privado da Lívia")
    parser.add_argument("action", choices=["open", "serve"], nargs="?", default="open")
    parser.add_argument("--runtime-source", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--state", type=Path)
    parser.add_argument("--browser", default="default")
    args = parser.parse_args()
    directory = (args.state or args.repo / ".local/console").resolve()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    official_runtime = args.repo / ".local/ycloud-runtime-path"
    if official_runtime.is_file():
        os.environ["YCLOUD_RUNTIME_CONFIG"] = official_runtime.read_text().strip()
    if args.action == "serve":
        os.environ.update(
            LIVIA_RUNTIME_SOURCE=str(args.runtime_source.resolve()),
            LIVIA_REPO_ROOT=str(args.repo.resolve()),
            LIVIA_CONSOLE_STATE=str(directory),
        )
        uvicorn.run(
            "rj_studio_ai.console:create_console_app",
            factory=True,
            host="127.0.0.1",
            port=8765,
            access_log=False,
            log_level="error",
            proxy_headers=False,
        )
        return
    with httpx.Client(trust_env=False, timeout=3) as client:
        running = False
        with contextlib.suppress(httpx.HTTPError, ValueError):
            running = client.get("http://127.0.0.1:8765/health").json().get("console") == "ok"
        # A healthy panel may outlive the VM. Opening the app must also recover
        # that environment; it still never resumes workers or authorizes egress.
        if not os.environ.get("YCLOUD_RUNTIME_CONFIG"):
            try:
                ensure_container_engine()
            except (OSError, subprocess.SubprocessError):
                raise SystemExit(
                    "Não foi possível verificar o ambiente local do WhatsApp."
                ) from None
        if not running:
            log = directory / "console.log"
            fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "ab") as output:
                env = {**os.environ, "PYTHONPATH": str(args.repo / "src")}
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "rj_studio_ai.console_launcher",
                        "serve",
                        "--runtime-source",
                        str(args.runtime_source),
                        "--repo",
                        str(args.repo),
                        "--state",
                        str(directory),
                    ],
                    cwd=args.repo,
                    env=env,
                    stdout=output,
                    stderr=output,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                )
            for _ in range(40):
                try:
                    if client.get("http://127.0.0.1:8765/health").json().get("console") == "ok":
                        break
                except (httpx.HTTPError, ValueError):
                    time.sleep(0.25)
            else:
                raise SystemExit("O console não iniciou. Os registros privados foram preservados.")
        values = dotenv_values(args.runtime_source / ".env.b1")
        result = client.post(
            "http://127.0.0.1:8765/local/open",
            headers={"Authorization": "Bearer " + values["WAHA_OPERATOR_TOKEN"]},
        )
        if result.status_code != 200:
            raise SystemExit("Este console pertence a outro ambiente. Nenhuma sessão foi alterada.")
        url = "http://127.0.0.1:8765/#login=" + result.json()["code"]
        if args.browser == "chrome" and sys.platform == "darwin":
            subprocess.run(["open", "-a", "Google Chrome", url], capture_output=True, check=True)
        else:
            webbrowser.open(url)
    print("Console privado disponível em http://127.0.0.1:8765")


if __name__ == "__main__":
    main()
