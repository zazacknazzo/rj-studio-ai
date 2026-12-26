import argparse
import os
import socket

import uvicorn

from .app import create_app
from .cluster import ROOT


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lívia V2", allow_abbrev=False)
    parser.add_argument(
        "--team",
        action="store_true",
        help="Agenda manual em http://127.0.0.1:4186, sem IA, WhatsApp ou captura.",
    )
    args = parser.parse_args(argv)
    os.umask(0o077)
    if ROOT.is_symlink():
        raise PermissionError()
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if args.team:
            # Separate origin, control database and company credentials from the pilot.
            sock.bind(("127.0.0.1", 4186))
            app = create_app(
                ROOT / "team", team=True, capture=False, origin="http://127.0.0.1:4186"
            )
        else:
            host = "0.0.0.0" if os.getenv("LIVIA_COMPOSE") == "1" else "127.0.0.1"
            sock.bind((host, 4185))
            channels = ROOT / "channels" if os.getenv("LIVIA_GATEWAY") == "restricted" else None
            app = create_app(ROOT / "pilot", channels=channels)
        uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False)).run(
            sockets=[sock]
        )


if __name__ == "__main__":
    main()
