"""Dedicated HTTPS staff surface over one already provisioned, supervised gateway.

No channel credentials, fallback database or activation controls on the public UI.
Only the container operator can use the authenticated, local channel controls.
"""

from pydantic import Field

from . import desk, gateway, identity
from .online_access import Config


class LinkedConfig(Config):
    co_manager: identity.Email | None = None
    company_key: str = Field(pattern=r"^[a-f0-9]{32}$")
    installation_id: str = Field(pattern=r"^[a-f0-9]{32}$")


def binding(config, live):
    if not isinstance(config, LinkedConfig) or not isinstance(live, desk.ChannelDesk):
        raise ValueError("Identifique a empresa e a instalação da equipe.")
    settings = live.store.settings
    if not (
        desk.workspace(live.company) is live
        and config.company_key == live.company_key
        and config.company == live.profile.name
        and config.installation_id == settings.installation_id
        and settings.v2_manager not in (config.admin, identity.ADMIN)
        and identity.Mail(email=settings.v2_manager).email == settings.v2_manager
        and (
            config.co_manager is None
            or (
                config.co_manager not in (settings.v2_manager, config.admin, identity.ADMIN)
                and identity.Mail(email=config.co_manager).email == config.co_manager
            )
        )
        and settings.v2_reply == "free"
        and gateway._valid(settings)
        and "catalog" in live.profile.snapshot()
        and not live.company.local_capture
        and not live.company.interactive
    ):
        raise ValueError("Confira a empresa, o catálogo e o canal supervisionado.")
    return binding_value(
        config,
        settings,
        live.store.journal.scope,
        live.store.pg.db.info.dbname,
        live.company._db.info.dbname,
    )


def binding_value(config, settings, scope, channel_name, profile_name):
    """Identity shared by the connected service and the cold transition reader."""
    return "\n".join(
        (
            "linked-owner-v1"
            if settings.linked_owner_only
            else ("linked-v2" if config.co_manager else "linked-v1"),
            config.company_key,
            config.installation_id,
            settings.v2_manager,
            *((config.co_manager,) if config.co_manager else ()),
            scope,
            channel_name,
            profile_name,
        )
    )


def staff(root, config, company, *, initialize=False):
    from .app import create_app

    live = desk.workspace(company)
    if live is None:
        raise ValueError("A recepção precisa da Agenda do canal.")
    return create_app(
        root, team=True, origin=config.origin, online=config, initialize=initialize, linked=live
    )


def runtime(profile_root, channels, access, config, *, initialize=False):
    """Build a single-tenant private server. The channel always boots paused.

    Only the operator-supplied profile and the prepared YCloud installation are
    accepted. Never bootstrap a fresh channel when its durable state is missing.
    """
    from contextlib import ExitStack, asynccontextmanager

    from starlette.applications import Starlette
    from starlette.responses import Response

    from rj_studio_ai.livia_local.company_store import Settings

    from .cluster import dsn_for
    from .store import PgStore
    from .studio import Published

    key = config.company_key
    for path in (profile_root, profile_root / key, channels, channels / key):
        if path.is_symlink() or not path.is_dir() or path.stat().st_mode & 0o077:
            raise PermissionError("A instalação precisa de diretórios privados.")
    settings = gateway._settings(channels / key)
    if (
        settings.v2_reply != "free"
        or settings.installation_id != config.installation_id
        or not gateway._valid(settings)
        or not (profile_root / ("witness-" + key)).is_file()
        or (profile_root / ("pending-" + key)).exists()
        or not settings.ycloud_state.is_dir()
    ):
        raise ValueError("Revise a instalação antes de conectar a equipe.")
    with ExitStack() as boot:
        company = PgStore(
            dsn_for(profile_root, key),
            profile_root / key,
            key,
            "simulation-" + key,
            Settings(tone="adaptavel", closing=18, limit=1),
        )
        boot.callback(company.close)
        company.profile = Published(company, config.company, False)
        company.local_capture = company.agenda_enabled = company.agenda_demo = False
        company.interactive = None
        company.running = True
        front = gateway.create_gateway(channels, {key: company}, provision=False)
        if front.state.channel_status != {key: "ready"}:
            raise ValueError("Canal indisponível. Não há agenda alternativa.")
        channel = company.external_channel = front.state.channels[key]
        for resource in (channel.state.lease, channel.state.journal, channel.state.store):
            boot.callback(resource.close)
        if not channel.state.journal.paused or channel.state.journal.continuity_enabled:
            raise ValueError("O canal precisa iniciar em pausa.")
        panel = staff(access, config, company, initialize=initialize)
        boot.callback(panel.state.close_access)
        resources = boot.pop_all()

    @asynccontextmanager
    async def lifespan(app):
        if initialize:
            raise RuntimeError("Inicialização sem servidor.")
        with resources:
            async with front.router.lifespan_context(front), panel.router.lifespan_context(panel):
                yield

    application = Starlette(lifespan=lifespan)

    async def public(scope, receive, send):
        from starlette.datastructures import Headers

        if scope["type"] != "http":
            return await panel(scope, receive, send)
        headers = Headers(scope=scope)
        if scope["path"] in {"/ready", "/ops/activate", "/ops/pause", "/ops/emergency"}:
            # Uvicorn has proxy_headers=False. The trusted peer is the actual
            # TCP socket inside this container, never a forwarded address.
            peer = scope.get("client")
            if not (
                peer
                and peer[0] == "127.0.0.1"
                and headers.getlist("host") == ["127.0.0.1:4186"]
                and not scope["query_string"]
                and not {
                    "origin",
                    "forwarded",
                    "x-forwarded-for",
                    "x-forwarded-proto",
                }.intersection(headers)
            ):
                return await Response(status_code=404)(scope, receive, send)
            # Reuse the provider's operator token, budget and reconciliation checks.
            return await channel(scope, receive, send)
        if scope["path"] == "/webhooks/ycloud":
            freeze = access / "FREEZE"
            hook = "hooks." + config.origin.removeprefix("https://")
            if headers.getlist("host") != [hook] or headers.getlist("x-forwarded-proto") != [
                "https"
            ]:
                return await Response(status_code=403)(scope, receive, send)
            if freeze.exists() or freeze.is_symlink():
                return await Response(status_code=503)(scope, receive, send)
            return await front(scope, receive, send)
        return await panel(scope, receive, send)

    application.mount("/", public)
    application.state.accounts = panel.state.accounts
    application.state.close = resources.close
    return application


def _probe(settings):
    import json
    from http.client import HTTPConnection

    connection = HTTPConnection("127.0.0.1", 4186, timeout=6)
    try:
        auth = {"Authorization": "Bearer " + settings.waha_operator_token}
        connection.request("GET", "/ready", headers=auth)
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Estado indisponível.")
        return json.loads(response.read())
    finally:
        connection.close()


def _dispatchable(settings, *, remaining=55):
    """Only observe. A concurrent paid call may hold the exclusive grant."""
    import time

    from . import pilot

    general = pilot.general(settings)
    deadline = time.monotonic() + remaining
    while True:
        report = _probe(settings)
        if report["audience"] != ("customer_initiated" if general else "allowlist"):
            raise ValueError("Público divergente.")
        if (
            report["paused"] is not False
            or report["operational_failure"]
            or report["uncertain_deliveries"]
            or report.get("generation_queue_blocked") is not False
            or not report["openai_configured"]
            or not report["continuous_policy_ready"]
            or (report.get("monthly_ai_budget") or {}).get("available") is not True
        ):
            return False
        if report["egress"] is True:
            return True
        if not (
            report.get("generation_in_progress")
            and report.get("unresolved_model_call")
            and time.monotonic() < deadline
        ):
            return False
        time.sleep(1)


def check_channel(root, config):
    """Report local dispatch separately. No provider calls, redirects or proxy."""
    from . import pilot

    settings = gateway._settings(root / "channels" / config.company_key)
    if not gateway._valid(settings) or settings.installation_id != config.installation_id:
        raise ValueError("Canal divergente.")
    if not _dispatchable(settings):
        raise SystemExit("Atendimento pausado ou bloqueado. Confira o canal antes de retomar.")
    print(
        "Público configurado para entrada geral."
        if pilot.general(settings)
        else "Público limitado à lista."
    )
    print("Atendimento habilitado localmente. A entrega externa exige verificação própria.")


def main(argv=None):
    import argparse
    import os
    from pathlib import Path

    import uvicorn

    from .cluster import ROOT

    parser = argparse.ArgumentParser(allow_abbrev=False)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--init-access", action="store_true")
    actions.add_argument("--serve", action="store_true")
    actions.add_argument("--recover-factor", action="store_true")
    actions.add_argument("--channel-status", action="store_true")
    args = parser.parse_args(argv)
    os.umask(0o077)
    root = ROOT / "linked"
    if root.is_symlink() or not root.is_dir() or root.stat().st_mode & 0o077:
        raise PermissionError("Diretório da instalação indisponível.")
    config = LinkedConfig.read(Path(os.environ["LIVIA_ONLINE_CONFIG"]))
    if config.origin != "https://" + os.environ["AGENDA_DOMAIN"]:
        raise ValueError("Origem da equipe divergente.")
    if args.channel_status:
        try:
            return check_channel(root, config)
        except Exception:
            raise SystemExit("Não foi possível conferir o canal local.") from None
    application = runtime(
        root / "profile", root / "channels", root / "access", config, initialize=args.init_access
    )
    try:
        if args.recover_factor:
            from .online import recover_factor

            recover_factor(application.state.accounts)
        if args.serve:
            uvicorn.run(
                application,
                host="0.0.0.0",
                port=4186,
                proxy_headers=False,
                access_log=False,
                server_header=False,
                limit_concurrency=64,
            )
    finally:
        application.state.close()


if __name__ == "__main__":
    main()
