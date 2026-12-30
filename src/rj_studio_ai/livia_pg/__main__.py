import argparse
import os
import socket

import uvicorn

from .app import create_app
from .cluster import ROOT


def panel_folder(root, channels, owner):
    from . import gateway, owner_session

    paths = list(channels.glob("*/channel.json")) if channels else []
    if owner:
        if len(paths) != 1:
            raise ValueError("Um único canal restrito é obrigatório.")
        s = gateway._settings(paths[0].parent)
        if not s.owner_persona or not owner_session.configured(s) or not gateway._valid(s):
            raise ValueError("Configuração da sessão privada inválida.")
        if (root / "owner/owner-panel").read_text().strip() != paths[0].parent.name:
            raise ValueError("Ambiente fictício ausente.")
        return root / "owner"
    if any(owner_session.personal(gateway._settings(p.parent)) for p in paths):
        raise ValueError("Utilize a instalação privada com --owner.")
    return root / "pilot"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lívia V2", allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--owner", action="store_true", help="WhatsApp privado e Agenda fictícia. Inicia em pausa."
    )
    modes.add_argument(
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
            folder = panel_folder(ROOT, channels, args.owner)
            app = create_app(folder, channels=channels)
        uvicorn.Server(uvicorn.Config(app, access_log=False, proxy_headers=False)).run(
            sockets=[sock]
        )


if __name__ == "__main__":
    main()
