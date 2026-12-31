"""Local composition for the pilot. The browser cannot select any database or gateway."""

import fcntl
import logging
import sqlite3
from contextlib import asynccontextmanager, contextmanager, nullcontext
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from rj_studio_ai.livia_local import ASSETS
from rj_studio_ai.livia_local.companies import Switch
from rj_studio_ai.livia_local.company_store import CompanyCapture, Settings
from rj_studio_ai.livia_local.pipeline import Pump, execute
from rj_studio_ai.persistence import PersistenceUnavailable

from . import agenda, desk, identity, manual, readiness, suggestions
from . import inbox as inbox_api
from .cluster import credentials, dsn_for, provision_db
from .operation import intervene, overview, reviewed_intervention, serve_gateway
from .simulation import Simulator
from .store import PgStore
from .studio import (
    Budget,
    Change,
    IntegrationSettings,
    Published,
    budget,
    integrations,
)
from .turn import (
    StudioCommand,
    choose_draft,
    install_diagnostics,
    migrate_private,
    simulation_responder,
)

ORIGIN = "http://127.0.0.1:4185"
FAILURES = (psycopg.Error, PersistenceUnavailable, OSError, sqlite3.Error)
STAFF_INBOX = frozenset(
    {
        "/api/real/inbox/action",
        "/api/real/inbox/reply",
        "/api/real/inbox/receipt",
        "/api/real/inbox/suggest",
    }
)


def create_app(
    root: Path,
    *,
    channels=None,
    rehearsal=None,
    interactive=None,
    agenda_demo=False,
    team=False,
    capture=False,
    origin=None,
    smtp_port=None,
    inbox=None,
    online=None,
    initialize=False,
    linked=None,
):
    """An isolated team book or the explicitly bound live desk. Never serve both."""
    if linked is not None:
        from .linked_online import binding

        if online is None or not team or capture or interactive or channels is not None:
            raise ValueError("A mesa integrada exige uma instalação online exclusiva.")
        seal = binding(online, linked)
    connected = channels is not None or linked is not None
    if team and (agenda_demo or channels is not None or rehearsal or (interactive and not capture)):
        raise ValueError("Use somente a agenda interna e a captura isolada.")
    if not team and (capture or smtp_port is not None or inbox is not None):
        raise ValueError("Opções exclusivas da instalação da equipe.")
    origin = identity.validate_origin(ORIGIN if origin is None else origin)
    if online is not None:
        if (
            not team
            or capture
            or smtp_port is not None
            or inbox is not None
            or origin != online.origin
            or not origin.startswith("https:")
        ):
            raise ValueError("A instalação online exige equipe sem captura e HTTPS exclusivo.")
    elif initialize:
        raise ValueError("Inicialização exclusiva da Agenda online.")
    elif team and origin.startswith("https:") and not smtp_port:
        raise ValueError("Configure a caixa local de recuperação.")
    if inbox:
        identity.validate_origin(inbox)
    manual_only = team and not capture
    local_agenda = (team and linked is None) or agenda_demo
    captured_agenda = capture or agenda_demo
    if agenda_demo and (channels is not None or rehearsal):
        raise ValueError("Agenda exige captura isolada")

    def migrate_company(db):
        migrate_private(db)
        if local_agenda:
            from . import agenda_chat, crm, memory, tasks

            agenda.migrate(db)
            if online is not None:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS manager_history(
                        id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
                        actor text NOT NULL, previous text, replacement text NOT NULL
                    )
                """)
            agenda_chat.migrate(db)
            crm.migrate(db)
            memory.migrate(db)
            tasks.migrate(db)

    if interactive and (channels is not None or rehearsal):
        raise ValueError("interactive_requires_isolation")
    if rehearsal and channels is not None:
        raise ValueError("Laboratório incompatível com gateway")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise PermissionError()
    lease = (root / "operator.lock").open("a")
    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    online_file = root / "online-v1"
    first = False
    if (
        online is not None
        and initialize
        and not any(p.name != "operator.lock" for p in root.iterdir())
    ):
        online_file.touch(mode=0o600, exist_ok=False)
        first = True
    if online_file.is_symlink() or (online is not None) != online_file.is_file():
        lease.close()
        raise ValueError("Use uma instalação separada para a Agenda online.")
    if online is not None and not first:
        if any((root / k).exists() for k in ("admin.txt", "mail")) or any(root.glob("pending-*")):
            lease.close()
            raise ValueError("Revise o diretório privado da Agenda.")
        credentials(root, "control")

    def database(key, migration):
        if online is not None and not initialize:
            return dsn_for(root, key)
        return provision_db(root, key, migration)

    # A team root cannot be accidentally reopened through the old unscoped simulator.
    team_file = root / "team-v1"
    if team_file.is_symlink() or (team_file.exists() and not team):
        lease.close()
        raise ValueError("Instalação exclusiva da equipe.")
    if team and not team_file.exists():
        if (root / "db-control").exists():
            lease.close()
            raise ValueError("Use uma instalação independente para a equipe.")
        team_file.touch(mode=0o600, exist_ok=False)
    pumps = {}

    def usage(key):
        if key not in pumps:
            return None
        store = pumps[key].store
        with store.journal.lock:
            if not manual_only and not store.running:
                return None
            return dict(used=store.used, paused=bool(store.paused), revision=store.revision)

    @contextmanager
    def provision(company, *, create=False, boot=False):
        key = company["key"]
        settings = Settings(
            tone="adaptavel", closing=18, limit=company["limit"], summary=company["summary"]
        )
        marker = root / ("pending-" + key)
        if marker.exists() or marker.is_symlink():
            raise PersistenceUnavailable("Alteração pendente de reconciliação")
        if boot or create:
            if boot:
                credentials(root, key)
            else:
                marker.touch(mode=0o600, exist_ok=False)
            dsn = database(key, migrate_company)
            store = PgStore(dsn, root / key, key, "simulation-" + key, settings)
            try:
                store.agenda_enabled = local_agenda
                store.agenda_demo = agenda_demo
                store.local_capture = captured_agenda
                store.manual_only = manual_only
                store.profile = Published(store, company["name"], create)
                if create and company["paused"]:
                    store.pause(True, store.admission())
                store.interactive = (
                    interactive if interactive and key == interactive.company else None
                )
                # No worker, simulated model, provider keys or dispatch queue reader in manual mode.
                pump = (
                    SimpleNamespace(store=store)
                    if manual_only
                    else Pump(
                        store,
                        model=Simulator(store),
                        responder_type=simulation_responder(store),
                        sender=CompanyCapture(store),
                        generator=store.interactive.generator(store) if store.interactive else None,
                    )
                )
                yield
                if create:
                    marker.unlink()
                pumps[key] = pump
                if not boot and not manual_only:
                    pump.thread.start()
            except BaseException:
                store.close()
                raise
        else:
            store = pumps[key].store
            with store.journal.lock:
                if (
                    store.revision != company["expected_pause_revision"]
                    or bool(store.paused) != company["expected_paused"]
                ):
                    raise HTTPException(409)
                # Keep the worker fenced until control commits. If confirmation is lost
                # the marker also blocks a restart with inconsistent company settings.
                marker.touch(mode=0o600, exist_ok=False)
                try:
                    if settings.limit <= store.used:
                        with store._connect() as db:
                            store.suppress_waiting(db)
                    if store.paused != company["paused"]:
                        store.pause(company["paused"], store.admission())
                    yield
                    store.settings = settings
                    store.profile.name = company["name"]
                    marker.unlink()
                except BaseException:
                    store.running = False
                    if not manual_only:
                        pumps[key].stop.set()
                    raise

    def manager(key):
        if linked is not None:
            return linked.store.settings.v2_manager if key == linked.company_key else None
        if key in pumps:
            with pumps[key].store._connect() as db:
                row = db.execute("SELECT manager FROM agenda_control").fetchone()
                return row[0] if row else None

    if online is not None:
        from .online_access import OnlineIdentity, migrate

        accounts = OnlineIdentity(
            database("control", migrate),
            root,
            provision,
            usage,
            manager=manager,
            config=online,
            first=first,
            desk_binding=seal if linked is not None else None,
        )
    else:
        accounts = identity.Identity(
            database("control", identity.migrate),
            root,
            provision,
            usage,
            manager=manager if team else None,
            smtp_port=smtp_port,
        )
    accounts.bootstrap()
    companies = accounts.companies()
    if first:
        accounts.provision_site(channel_key=linked.company_key if linked is not None else None)
    elif online is not None and (
        len(companies) != 1
        or companies[0]["name"] != online.company
        or not companies[0]["paused"]
        or companies[0]["summary"]
    ):
        raise ValueError("Confirme a empresa e a instalação da Agenda.")
    if linked is not None:
        if not first and companies[0]["key"] != linked.company_key:
            raise ValueError("Empresa do canal divergente.")
        with linked.company.journal.lock:
            gate = linked.store.pg.gate
            freeze = root / "FREEZE"
            if gate.team_freeze is not None and gate.team_freeze != freeze:
                raise ValueError("Use uma única instalação de equipe por canal.")
            # Only attach privileges after OnlineIdentity verifies the installation seal.
            linked.team_managers = tuple(
                email for email in (manager(linked.company_key), online.co_manager) if email
            )
            gate.team_freeze = freeze
        pumps[linked.company_key] = SimpleNamespace(store=linked.company)
        companies = []
    for business in companies:
        try:
            with provision(business, boot=True):
                pass
        except (*FAILURES, ValueError, TypeError):
            if online is not None:
                raise
            continue

    @asynccontextmanager
    async def lifespan(app):
        with lease:
            for pump in pumps.values():
                if not manual_only:
                    pump.thread.start()
            try:
                async with serve_gateway(channels, pumps):
                    yield
            finally:
                for pump in pumps.values():
                    if not manual_only:
                        pump.stop.set()
                for pump in pumps.values():
                    if not manual_only:
                        pump.thread.join()
                    if linked is None:
                        pump.store.close()

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.state.pumps = pumps
    if linked is not None:
        app.state.close_access = lease.close
    app.include_router(accounts.router)
    if online is not None:
        app.state.accounts = accounts
        if online.google_client_id:
            from .google_login import install

            install(app, accounts)

        @app.get("/health")
        def health():
            # Check both writable sessions, including the existing store witness.
            # No saved change, user data, diagnostic fields or new writer.
            (key,) = pumps
            store = pumps[key].store
            if linked is not None:
                if desk.workspace(store) is not linked:
                    return Response(status_code=503)
                with linked._connect() as db:
                    if not db.execute("SELECT 1 FROM agenda_control").fetchone():
                        return Response(status_code=503)
            if (
                (linked is None and not store.manual_only)
                or store.local_capture
                or not online_file.is_file()
                or any(root.glob("pending-*"))
                or not store.is_writable()
            ):
                return Response(status_code=503)
            with accounts._connect() as db:
                db.execute("SET LOCAL statement_timeout='2s'")
                valid = db.execute(
                    "UPDATE online_team SET seal=seal WHERE singleton=1 "
                    "AND EXISTS(SELECT 1 FROM companies WHERE key=%s AND paused)",
                    (key,),
                ).rowcount
                db.rollback()
            return Response(status_code=200 if valid else 503)

    def frozen():
        path = root / "FREEZE"
        return online is not None and (path.exists() or path.is_symlink())

    if team:

        @app.post("/api/admin/manager")
        def appoint(request: Request, form: identity.Manager):
            with accounts._connect() as db:
                accounts._admin(request, db)
                if linked is not None:
                    raise HTTPException(403, "A gerência está vinculada ao canal.")
                if frozen():
                    raise HTTPException(423, "Alterações em pausa.")
                if (
                    online is not None
                    and not db.execute(
                        "SELECT 1 FROM accounts WHERE email=%s AND last_step IS NOT NULL FOR SHARE",
                        (form.email,),
                    ).fetchone()
                ):
                    raise HTTPException(403, "Aguarde a pessoa concluir o primeiro acesso.")
                if (
                    form.company not in pumps
                    or not db.execute(
                        "SELECT 1 FROM accounts WHERE company=%s AND email=%s "
                        "AND active AND role='operator' FOR SHARE",
                        (form.company, form.email),
                    ).fetchone()
                ):
                    raise HTTPException(403, "Escolha uma conta ativa de operação desta empresa.")
                store = pumps[form.company].store
                with store.journal.lock, store._connect() as book:
                    previous = manager(form.company)
                    if previous != form.previous or (previous and online is None):
                        raise HTTPException(409, "Confira a gerência atual antes de continuar.")
                    if previous:
                        if not db.execute(
                            "SELECT 1 FROM accounts WHERE company=%s AND email=%s "
                            "AND NOT active FOR SHARE",
                            (form.company, previous),
                        ).fetchone():
                            raise HTTPException(409, "Suspenda a gerência anterior antes da troca.")
                        book.execute(
                            "UPDATE agenda_control SET manager=?,revision=revision+1 "
                            "WHERE manager=?",
                            (form.email, previous),
                        )
                    else:
                        agenda.manager(store, form.email)
                    if online is not None:
                        book.execute(
                            "INSERT INTO manager_history(actor,previous,replacement) VALUES(?,?,?)",
                            (online.admin, previous, form.email),
                        )
                return identity.OK

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Revise os campos e os limites de tamanho."}, 422)

    @app.middleware("http")
    async def guard(request, call_next):
        h = request.headers
        scheme = request.url.scheme
        if online is not None:
            # The sole ingress is the private TLS proxy. Never accept Forwarded
            # host, alternate schemes or a chain supplied by an external client.
            if h.getlist("x-forwarded-proto") != ["https"]:
                return Response(status_code=403)
            scheme = "https"
            path = request.url.path
            if (
                "//" in path
                or "/." in path
                or path.startswith(("/laboratorio", "/inbox", "/api/diagnosis"))
                or (
                    path.startswith("/api/real/")
                    and not (linked is not None and path in STAFF_INBOX)
                )
            ):
                return Response(status_code=404)
        if (
            any(
                len(h.getlist(k)) > 1
                for k in ("host", "authorization", "content-length", "content-type", "origin")
            )
            or scheme + "://" + h.get("host", "") != origin
            or request.url.query
            or request.method not in ("GET", "POST")
            or h.get("origin", origin) != origin
        ):
            return Response(status_code=403)
        if request.method == "POST":
            if (
                h.get("origin") != origin
                or h.get("content-type", "").split(";")[0] != "application/json"
            ):
                return Response(status_code=403)
            size = h.get("content-length", "")
            limit = (
                512000 if request.url.path in ("/api/config", "/api/agenda", "/api/crm") else 8192
            )
            if (
                "transfer-encoding" in h
                or not size.isdecimal()
                or len(size) > 6
                or int(size) > limit
            ):
                return Response(status_code=413)
        try:
            response = await call_next(request)
        except FAILURES:
            response = Response(status_code=503)
        if online is not None and response.status_code >= 500:
            logging.getLogger("uvicorn.error").error(
                "agenda_write_failed" if request.method == "POST" else "agenda_read_failed"
            )
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "frame-ancestors 'none'",
            }
        )
        if online is not None:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
            response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
            if online.google_client_id and request.url.path in {"/", "/index.html", "/google.html"}:
                response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
                if request.url.path == "/google.html":
                    response.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
                    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @contextmanager
    def access(request, write=False):
        member = accounts.authorize(request, write)
        key = member["company"]
        pump = pumps.get(key)
        if (
            not pump
            or (root / ("pending-" + key)).exists()
            or pump.store.channel != "simulation-" + key
        ):
            raise HTTPException(503)
        live = desk.workspace(pump.store) if connected else None
        if linked is not None and live is not linked:
            raise HTTPException(503, "Mesa operacional indisponível.")
        required = pump.store.pause_file.with_name("v2-required")
        if not live and (
            getattr(pump.store, "requires_desk", False)
            or required.exists()
            or required.is_symlink()
        ):
            raise HTTPException(503, "Mesa operacional indisponível.")
        with (
            live.journal.lock if live else nullcontext(),
            pump.store.journal.lock,
            accounts._connect() as db,
        ):
            read_only = frozen()
            if read_only and request.method == "POST":
                raise HTTPException(423, "Alterações em pausa. Procure a gerência.")
            marker = root / ("pending-" + key)
            if marker.exists() or marker.is_symlink():
                raise HTTPException(503)
            # Keep both membership and session stable until this command has committed.
            pinned = db.execute(
                "SELECT a.email,a.role,a.company FROM sessions s JOIN accounts a USING(email) "
                "WHERE token_hash=%s AND boot=%s AND expires>now() AND active FOR SHARE",
                (identity._token(request), accounts.boot),
            ).fetchone()
            if pinned != member:
                raise HTTPException(401)
            if write and (rehearsal or connected):

                def expired():
                    return not db.execute(
                        "SELECT 1 FROM sessions WHERE token_hash=%s AND expires>clock_timestamp()",
                        (identity._token(request),),
                    ).fetchone()

                request.state.inbox_expired = expired
            target = live or pump.store
            path = request.url.path
            if linked is not None:
                agenda.allowed(
                    path in STAFF_INBOX
                    or path
                    in {
                        "/api/state",
                        "/api/agenda",
                        "/api/crm",
                        "/api/tasks",
                        "/api/tasks/transfer",
                        "/api/memory",
                    }
                    or path.startswith("/api/memory/")
                )
            elif manual_only:
                agenda.allowed(
                    path
                    in {
                        "/api/state",
                        "/api/agenda",
                        "/api/crm",
                        "/api/tasks",
                        "/api/memory",
                        "/api/config",
                    }
                    or path.startswith("/api/memory/")
                )
            if path == "/api/action" and live:
                raise HTTPException(403)
            if (local_agenda or live) and request.url.path != "/api/agenda":
                path = request.url.path
                if agenda.restricted(target, member):
                    agenda.allowed(path == "/api/state")
                else:
                    reception = not agenda.manager_access(target, member)
                    if reception:
                        agenda.allowed(
                            path
                            in {
                                "/api/state",
                                "/api/crm",
                                "/api/tasks",
                                "/api/tasks/transfer",
                                "/api/action",
                                "/api/action/check",
                                "/api/memory",
                                "/api/real/inbox/action",
                                "/api/real/inbox/reply",
                                "/api/real/inbox/receipt",
                                "/api/real/inbox/suggest",
                            }
                            or path.startswith("/api/memory/")
                        )
                    # Pin the destination account until a reassignment commits.
                    if path in {"/api/state", "/api/tasks", "/api/tasks/transfer", "/api/action"}:
                        operators = [
                            r["email"]
                            for r in db.execute(
                                "SELECT email FROM accounts WHERE company=%s AND role='operator' "
                                "AND active ORDER BY email FOR SHARE",
                                (key,),
                            )
                        ]
                        member = dict(member, operators=operators, reception=reception)
            # GETs also reconcile queue assignments and purge expired memory.
            # In a frozen book show that projection without committing these effects.
            with target._connect() if read_only else nullcontext() as view:
                yield (
                    pump.store,
                    dict(member, session=identity._token(request))
                    if pump.store.interactive
                    else member,
                )
                if read_only:
                    view.rollback()

    if local_agenda or connected:
        from . import assist, crm, memory, tasks

        @contextmanager
        def desk_access(request, write=False):
            with access(request, write) as (store, member):
                target = store if local_agenda else desk.workspace(store)
                if not target:
                    raise HTTPException(403)
                yield target, member

        agenda.install(app, desk_access, accounts)
        crm.install(app, desk_access)
        memory.install(app, desk_access)
        tasks.install(app, desk_access)

        @app.post("/api/action/check")
        def check_capture(request: Request, command: StudioCommand):
            if not captured_agenda or command.action != "manual":
                raise HTTPException(409)
            with access(request, True) as (store, member), store._connect() as db:
                row = db.execute(
                    "SELECT digest FROM agenda_receipts WHERE actor=? AND operation=?",
                    (member["email"], "reception:" + command.operation),
                ).fetchone()
                return {"captured": bool(row and row[0] == assist.digest(command.model_dump()))}

    if channels is None and rehearsal is None and not manual_only:
        install_diagnostics(app, access)

    if channels is not None and rehearsal is None:

        @app.get("/api/real/diagnosis")
        def live_diagnosis(request: Request):
            from .live_diagnosis import recent

            with access(request, True) as (store, _):
                return dict(turns=recent(store))

    @app.get("/api/context")
    def context():
        # Only identifies the sign-in screen. Never use this to authorize actions.
        if team:
            return dict(
                mode="team",
                team=True,
                capture=capture,
                inbox=inbox,
                recovery="mail" if smtp_port or online is not None else "disabled",
                **({"google": True} if online is not None and online.google_client_id else {}),
                **({"online": True} if online is not None else {}),
            )
        return {"mode": "live" if channels is not None else "demo"}

    panel = bool(getattr(rehearsal, "panel", False))

    def team_scope(store, member):
        if not team:
            return {}
        with store._connect() as db:
            book = agenda.Book(store, db, member)
            return dict(
                team=True,
                capture=capture,
                manager=book.manager,
                role=member["role"],
                reception=book.reception,
                canBook=book.own_agenda and any(book.can(k, "write") for k in book.state["staff"]),
            )

    def present(store, member, data):
        data = workspace_view(store, member, data)
        if team:
            data.update(team_scope(store, member), restricted=False)
        return data

    def workspace_view(store, member, data):
        writable = member["role"] == "operator"
        if manual_only or (local_agenda and member.get("reception")):
            # No budget, publication, diagnostic, or infrastructure metadata on the desk.
            with store._connect() as db:
                drafts = assist.private_chats(db)
            data["chats"] = [c for c in data["chats"] if c["id"] not in drafts]
            active = sum(c["control"] == "auto" for c in data["chats"])
            data["counts"] = dict(active=active, paused=len(data["chats"]) - active)
            if not manual_only:
                assist.decorate(store, member, data["chats"])
            queue = tasks.snapshot(store, member, data["chats"])
            data["counts"]["pending"] = queue["count"]
            return dict(
                agenda=True,
                reception=member.get("reception", False),
                ready=False if manual_only else data["ready"],
                canStart=False,
                **(
                    {"configRevision": store.profile.revision}
                    if not member.get("reception")
                    else {}
                ),
                opened=data.get("opened"),
                writable=True,
                queue=queue,
                company=store.profile.name,
                **{k: data[k] for k in ("observedAt", "chats", "counts", "admission", "paused")},
            )
        # This listener is the offline environment, never a credential or webhook API.
        with store._connect() as db:
            tokens_in, tokens_out = db.execute(
                "SELECT COALESCE(sum(input_tokens),0), "
                "COALESCE(sum(output_tokens),0) FROM generation_metrics"
            ).fetchone()
        data["reviews"]["conexoes"].extend(
            [
                ["Consumo local", "R$ 0,00 · respostas simuladas, sem cobrança."],
                ["Consumo simulado", f"{tokens_in} tokens de entrada e {tokens_out} de saída."],
                ["Modelo e áudio reais", "Fora do simulador · conexão não testada."],
                ["Autorização externa", "Desativada · nenhum envio permitido."],
                ["Última confirmação externa", "Sem evidência de operação real."],
            ]
        )
        data["model"] = "gpt-6-luna"
        if store.interactive:
            with store._connect() as db:
                simulated, inputs, outputs = db.execute(
                    "SELECT simulated,inputs,outputs FROM private_usage"
                ).fetchone()
            tokens_in += inputs
            tokens_out += outputs
            data["interactive"] = dict(
                limit_brl=store.interactive.limit_brl,
                remaining=store.interactive.remaining(store),
                approved=store.interactive.session == member.get("session"),
            )
            data["reviews"]["conexoes"][-5:] = [
                ["GPT-6 Luna", "Teste privado · sem WhatsApp"],
                ["Tentativas", f"{store.used - simulated} reservadas, incluindo falhas."],
                ["Uso medido", f"{tokens_in} tokens de entrada e {tokens_out} de saída."],
            ]
        channel = None if rehearsal else getattr(store, "external_channel", None)
        if channel is None:
            data["reviews"]["conexoes"].append(
                [
                    "WhatsApp real",
                    "Desconectado · " + getattr(store, "gateway_status", "sem canal habilitado"),
                ]
            )
        if channel is not None:
            rows = data["reviews"]["conexoes"]
            confirmation = rows[-1]
            rows[0][1] = "Configurado para teste privado."
            rows[-3][1] = "GPT-6 Luna · áudio bloqueado na janela privada."
            rows[-2][1] = "Sem confirmação de autorização."
            journal = channel.state.journal
            # Never wait on the channel journal while holding the company lock.
            if journal.lock.acquire(blocking=False):
                try:
                    journal.refresh()
                    active = channel.state.store.active()
                    rows[-2][1] = (
                        "Janela privada ativa." if active else "Pausada ou fora da janela."
                    )
                    if channel.state.store.settings.ycloud_operation_mode == "continuous":
                        rows[0][1] = "WhatsApp real · texto restrito"
                        rows[-3][1] = "GPT-6 Luna · áudio bloqueado"
                        rows[-2][1] = "Ativa" if active else "Pausada ou bloqueada"
                        data["real"] = overview(channel, include_messages=False)
                        if channel.state.store.settings.installation_id:
                            from .recovery import installation_matches

                            data["real"]["locked"] = not (
                                channel.state.store.settings.free_service_verified
                                and installation_matches(channel.state.store)
                            )
                        monthly = journal.monthly_budget_status()
                        if monthly:
                            used = monthly["reserved_microbrl"] / 1e6
                            limit = monthly["limit_microbrl"] / 1e6
                            alert = monthly.get("alert_percent", 0)
                            data["real"]["monthly"] = {
                                "period": monthly["period"],
                                "valid_until": monthly["valid_until"],
                                "reserved": used,
                                "limit": limit,
                                "available": bool(monthly["available"]),
                                "alert": alert,
                            }
                            rows.append(
                                [
                                    "Orçamento real · " + monthly["period"],
                                    f"R$ {used:.4f} reservados de R$ {limit:.2f} · "
                                    f"{monthly['models_reserved']} reservas de IA · "
                                    + (
                                        "serviço sem tarifa adicional"
                                        if channel.state.store.settings.free_service_verified
                                        else "franquia em verificação · saída bloqueada"
                                    ),
                                ]
                            )
                            if alert or not monthly["available"]:
                                rows.append(
                                    [
                                        "Alerta de orçamento",
                                        "Bloqueado"
                                        if not monthly["available"]
                                        else f"{alert}% atingido",
                                    ]
                                )
                    diag = channel.state.account_diagnostics
                    if diag["account"] and diag["checked_at"]:
                        confirmation[1] = (
                            "Conta verificada em "
                            + diag["checked_at"]
                            + ". Entrega não confirmada."
                        )
                    rows.append(
                        [
                            "Reserva externa",
                            f"US$ {journal.reserved_microusd / 1e6:.4f} · "
                            f"{journal.calls} tentativas. Estimativa, sujeita à conciliação.",
                        ]
                    )
                finally:
                    journal.lock.release()
        if channels is not None:
            # Never put simulated conversations underneath a live/disconnected inbox.
            data.update(chats=[], counts=dict(active=0, paused=0, pending=0), canStart=False)
            if "real" in data:
                data["real"].pop("messages", None)
        if writable and channels is None and rehearsal is None:
            store.attach_diagnoses(data["chats"])
            if (
                store.profile.draft.services is not None
                and store.profile.draft != store.profile.edition
            ):
                data["draftRevision"] = store.profile.revision
        if captured_agenda and not agenda.restricted(store, member):
            assist.decorate(store, member, data["chats"])
            data["agenda"] = True
            data["queue"] = tasks.snapshot(store, member, data["chats"])
            data["counts"]["pending"] = data["queue"]["count"]
        return dict(
            data,
            operational=channels is not None,
            rehearsal=panel,
            summary=writable and store.settings.summary,
            writable=writable,
            company=store.profile.name,
            configRevision=store.profile.revision,
            integrations=integrations(store),
            budget=budget(store),
        )

    if captured_agenda:
        from .lab import install

        install(app, access)

    @app.get("/api/state")
    def state(request: Request):
        with access(request) as (store, member):
            if online is not None and not manager(member["company"]):
                return {"pendingAccess": True}
            live = desk.workspace(store) if connected else None
            if linked is not None and live is not linked:
                raise HTTPException(503)
            if (local_agenda or live) and agenda.restricted(live or store, member):
                return dict(
                    agenda=True,
                    restricted=True,
                    **({"frozen": frozen()} if linked is not None else {}),
                    **team_scope(live or store, member),
                    company=store.profile.name,
                    counts=dict(pending=0),
                    chats=[],
                    observedAt=datetime.now(UTC),
                )
            if linked is not None:
                return linked.present(
                    member,
                    dict(
                        **team_scope(linked, member),
                        operational=True,
                        company=store.profile.name,
                        observedAt=datetime.now(UTC),
                        writable=member["role"] == "operator",
                        restricted=False,
                        paused=linked.paused,
                        frozen=frozen(),
                    ),
                )
            if live and member.get("reception"):
                return live.present(
                    member,
                    dict(
                        operational=True,
                        company=store.profile.name,
                        observedAt=datetime.now(UTC),
                        writable=True,
                        reception=True,
                    ),
                )
            data = present(store, member, store.view())
            if live:
                return live.present(member, data)
            if local_agenda:
                data["agenda"] = True
            return data

    if rehearsal:
        rehearsal.install(app, access)

    @app.post("/api/inbox")
    def reception(request: Request, form: inbox_api.Query):
        with access(request) as (store, member):
            if rehearsal:
                result = rehearsal.read(store, member, form)
                if panel:
                    result["panel"] = True
                return result
            return inbox_api.read(store, member, form, live=channels is not None)

    if connected:

        @app.post("/api/real/inbox/check")
        def pilot_check(request: Request):
            with access(request, True) as (store, member):
                target = readiness.target(store, member)
            remote = readiness.authority(target)
            with access(request, True) as (store, member):
                if target is not readiness.target(store, member):
                    raise HTTPException(409)
                return readiness.sample(target, remote)

        @app.post("/api/real/inbox/suggest")
        def suggest(request: Request, form: suggestions.Request):
            with access(request, True) as (store, member):
                channel = getattr(store, "external_channel", None)
                if (
                    not channel
                    or not channel.state.store.pg
                    or "catalog" not in channel.state.store.pg.get()
                ):
                    return suggestions.create(store, member, form, request.state.inbox_expired)

            # A slow Responses request must not pin the company or account for its lifetime.
            # Re-enter the ordinary role, company, session and agenda checks at every stage.
            def expired():
                try:
                    with access(request, True) as (current, actor):
                        return (
                            current is not store
                            or actor != member
                            or current.external_channel is not channel
                            or request.state.inbox_expired()
                        )
                except HTTPException:
                    return True

            return suggestions.create(store, member, form, expired, concurrent=True)

        @app.post("/api/real/inbox/receipt")
        def receipt(request: Request, form: manual.Reply):
            with access(request, True) as (store, member):
                live = desk.workspace(store)
                if not live:
                    raise HTTPException(403)
                return manual.receipt(live.store, member, form)

        @app.post("/api/real/inbox/reply")
        def reception_reply(request: Request, form: manual.Reply):
            with access(request, True) as (store, member):
                return manual.send(store, member, form, request.state.inbox_expired)

        @app.post("/api/real/inbox/action")
        def reception_action(request: Request, form: inbox_api.Intervention):
            with access(request, True) as (store, member):
                return reviewed_intervention(store, member, form, request.state.inbox_expired)

    @app.post("/api/budget")
    def change_budget(request: Request, form: Budget):
        with access(request, True) as (store, member):
            channel = None if rehearsal else getattr(store, "external_channel", None)
            if channel:
                j = channel.state.journal
                if not j.lock.acquire(blocking=False):
                    raise HTTPException(409)
                try:
                    j.refresh()
                    if not j.paused or form.brl > channel.state.store.settings.monthly_brl:
                        raise HTTPException(409)
                    budget(store, form)
                    j.company_limit = form.brl * 1_000_000
                finally:
                    j.lock.release()
            else:
                budget(store, form)
            return present(store, member, store.view())

    @app.post("/api/real/{action}")
    def real_control(action: str, request: Request, form: dict):
        if action not in (
            "pause",
            "resume",
            "take",
            "return",
            "resolve",
            "manual",
            "suggestions-on",
            "suggestions-off",
        ):
            raise HTTPException(404)
        with access(request, True) as (store, member):
            channel = None if rehearsal else getattr(store, "external_channel", None)
            if not channel or channel.state.store.settings.ycloud_operation_mode != "continuous":
                raise HTTPException(409)
            journal = channel.state.journal
            if not journal.lock.acquire(blocking=False):
                raise HTTPException(409)
            try:
                journal.refresh()
                if action in {"take", "return", "resolve"}:
                    from .pilot import supervised

                    if supervised(channel.state.store.settings):
                        raise HTTPException(409, "review_required")
                    try:
                        intervene(
                            channel.state.store,
                            action,
                            form,
                            sha256(member["email"].encode()).hexdigest(),
                        )
                    except (ValueError, LookupError):
                        raise HTTPException(409, "review_required") from None
                    return present(store, member, store.view())
                if (
                    type(form.get("revision")) is not int
                    or form["revision"] != journal.control_revision
                    or not journal.persistent_policy
                    or journal.policy_revoked
                ):
                    raise HTTPException(409)
                suggestions.control(channel.state, action)
            finally:
                journal.lock.release()
            return present(store, member, store.view())

    def action_view(store, member, command, data):
        # access() holds the processing lock through validation and ingestion.
        # Only arm an accepted inbound. A replay or stale command cannot alter
        # the original turn's permission or opt a second session into charges.
        if store.interactive and command.action == "customer":
            store.interactive.admit(member["session"], command.operation)
        if captured_agenda and command.action == "customer":
            with store._connect() as db:
                data["opened"] = db.execute(
                    "SELECT i.opaque_id FROM messages m "
                    "JOIN conversation_operation_ids i USING(conversation_id) "
                    "WHERE m.direction='inbound' AND m.provider_message_id=?",
                    (command.operation,),
                ).fetchone()[0]
        return present(store, member, data)

    @app.post("/api/action")
    def action(request: Request, command: StudioCommand):
        now = datetime.now(UTC)
        with access(request, True) as (store, member):
            if team and member.get("reception") and command.action == "customer":
                raise HTTPException(403)
            if command.action == "customer" and (
                command.review or (command.confirmed and not store.interactive)
            ):
                raise HTTPException(409)
            try:
                if store.interactive and command.action == "customer":
                    store.interactive.check_admission(
                        store,
                        member,
                        identity._token(request),
                        command.operation,
                        command.confirmed,
                    )
                if command.external_request:
                    from .interpret import mode

                    if (
                        not captured_agenda
                        or mode() != "contextual"
                        or command.id
                        or command.action != "customer"
                        or command.draft_revision is not None
                    ):
                        raise ValueError("new_capture_only")
                    with store.journal.lock, store._connect() as db:
                        data = assist.execute(store, member, command, now)
                        db.execute(
                            "INSERT INTO private_external SELECT conversation_id FROM messages "
                            "WHERE direction='inbound' AND provider_message_id=?",
                            (command.operation,),
                        )
                    return action_view(store, member, command, data)
                if command.draft_revision is not None:
                    if member.get("reception"):
                        raise HTTPException(403)
                    if (
                        channels is not None
                        or rehearsal
                        or command.action != "customer"
                        or command.id
                    ):
                        raise ValueError("private_only")
                    with store._connect() as db:
                        db.crm_draft = True
                        data = execute(store, command, now)
                        choose_draft(store, command, db)
                    return action_view(store, member, command, data)
                if command.action == "customer" and command.id:
                    with store._connect() as db:
                        if db.execute(
                            "SELECT 1 FROM private_drafts d "
                            "JOIN conversation_operation_ids i ON i.conversation_id=d.conversation "
                            "WHERE i.opaque_id=? AND d.revision<>?",
                            (command.id, store.profile.revision),
                        ).fetchone():
                            raise ValueError("stale_draft")
                if captured_agenda:
                    return action_view(
                        store, member, command, assist.execute(store, member, command, now)
                    )
                return action_view(store, member, command, execute(store, command, now))
            except ValueError:
                raise HTTPException(409) from None

    @app.post("/api/automation")
    def automation(request: Request, command: Switch):
        with access(request, True) as (store, member):
            try:
                store.pause(command.paused, command.admission)
            except ValueError:
                raise HTTPException(409) from None
            return present(store, member, store.view())

    @app.get("/api/summary")
    def summary(request: Request):
        with access(request, True) as (store, _):
            if not store.settings.summary:
                raise HTTPException(403)
            authors = [m["author"] for c in store.view()["chats"] for m in c["messages"]]
            return dict(received=authors.count("Cliente"), captured=authors.count("Lívia"))

    @app.post("/api/integrations")
    def update_integrations(request: Request, form: IntegrationSettings):
        with access(request, True) as (store, member):
            integrations(store, form)
            return present(store, member, store.view())

    @app.get("/api/config")
    def config(request: Request):
        with access(request) as (store, _), store._connect() as db:
            return store.profile.read(db)

    @app.post("/api/config")
    def update(request: Request, form: Change):
        with access(request, True) as (store, member):
            return store.profile.change(member["email"], form)

    @app.get("/s1/style.css")
    def style():
        return FileResponse(ASSETS / "style.css")

    app.mount("/", StaticFiles(directory=ASSETS.parent / "pilot", html=True))
    return app
