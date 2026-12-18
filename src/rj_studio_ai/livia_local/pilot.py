"""Loopback only. Bind before writing any private entry links."""

import os
import socket

import uvicorn

from . import ROOT
from .companies import ORIGIN, create_companies


def main():
    os.umask(0o077)
    directory = ROOT / ".local/s3"
    if directory.parent.is_symlink():
        raise ValueError("Diretório inválido")
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 4184))
        app = create_companies(directory)
        for account, ticket in app.state.accounts.tickets.items():
            key, role = account.split("-")
            label = "Operação" if role == "operator" else "Leitura"
            temporary = directory / "entry.tmp"
            temporary.unlink(missing_ok=True)
            temporary.write_text(
                '<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
                f'<a href="{ORIGIN}/#operador={ticket}">Entrar na Empresa {key} · {label}</a>'
            )
            temporary.replace(directory / f"{account}.html")
        config = uvicorn.Config(app, access_log=False, proxy_headers=False)
        uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    main()
