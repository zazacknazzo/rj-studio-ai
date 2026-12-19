import os
import socket

import uvicorn

from .app import create_app
from .cluster import ROOT


def main():
    os.umask(0o077)
    if ROOT.is_symlink():
        raise PermissionError()
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        host = "0.0.0.0" if os.getenv("LIVIA_COMPOSE") == "1" else "127.0.0.1"
        sock.bind((host, 4185))
        channels = ROOT / "channels" if os.getenv("LIVIA_GATEWAY") == "restricted" else None
        app = create_app(ROOT / "pilot", channels=channels)
        uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False)).run(
            sockets=[sock]
        )


if __name__ == "__main__":
    main()
