"""Private HTTPS proxy upstream for the standalone staff agenda."""

import argparse
import os
from getpass import getpass
from pathlib import Path

import uvicorn

from .app import create_app
from .cluster import ROOT
from .identity import Mail
from .online_access import Config


def main(argv=None):
    parser = argparse.ArgumentParser(description="Agenda da equipe", allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--init", action="store_true", help="Preparar ou atualizar e sair.")
    group.add_argument("--recover-factor", action="store_true", help="Revogar fator offline.")
    args = parser.parse_args(argv)
    os.umask(0o077)
    if ROOT.is_symlink() or any(
        k.startswith(("OPENAI_", "YCLOUD_", "LIVIA_GATEWAY", "ANTHROPIC_", "TWILIO_"))
        for k in os.environ
    ):
        raise ValueError("Mantenha canais e provedores fora da Agenda.")
    config = Config.read(Path(os.environ["LIVIA_ONLINE_CONFIG"]))
    app = create_app(
        ROOT / "online",
        team=True,
        online=config,
        origin=config.origin,
        initialize=args.init,
    )
    if args.init or args.recover_factor:
        try:
            if args.recover_factor:
                try:
                    email = Mail(email=getpass("E-mail confirmado em canal independente: ")).email
                except ValueError:
                    raise ValueError("E-mail inválido.") from None
                if input("Revogar senha, fator e sessões? Digite REVOGAR: ") == "REVOGAR":
                    app.state.accounts.revoke_factor(email)
                    print("Acesso revogado. Solicite um código no próximo acesso.")
        finally:
            for pump in app.state.pumps.values():
                pump.store.close()
        return
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=4186,
        proxy_headers=False,
        access_log=False,
        server_header=False,
        limit_concurrency=64,
    )


if __name__ == "__main__":
    main()
