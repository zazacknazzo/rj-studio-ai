"""Server-side ceremonies. Approvals are external. All private inputs and outputs are files."""

from contextlib import closing
from pathlib import Path

from pydantic import Field

from rj_studio_ai.livia_pg.identity import Form, Key

from . import activation, legacy_source, maintenance, migration, recovery, runtime, transition
from .archive_data import check
from .storage import private

COLD = {"pin", "import", "cut-request", "cut-apply", "cut-status"}
GRANTS = {"grant-request", "pending", "stage-effect", "apply-effect"}


class Account(Form):
    installation: transition.Digest
    tenant: Key


class Order(Account):
    expires_ms: int = Field(gt=0)
    cap: int = Field(gt=0, le=10_000_000_000_000)
    calls: int = Field(gt=0, le=1000000)
    sends: int = Field(gt=0, le=1000000)


def options(subs, base):
    sub = subs.add_parser("pin", help="Fixar uma única chave pública de decisão de migração")
    sub.add_argument("--public", type=Path, required=True)
    sub = subs.add_parser("cut-status", help="Conferir o recibo de uma decisão de migração")
    sub.add_argument("--decision", type=Path, required=True)
    for name, help_text in (
        ("import", "Receber uma instalação conectada já congelada"),
        ("cut-request", "Exportar pedido de decisão sobre uma migração"),
        ("cut-apply", "Conferir decisão assinada sem abrir canais"),
    ):
        sub = subs.add_parser(name, help=help_text)
        sub.add_argument("--origin", type=Path, required=True)
        sub.add_argument(
            "--source-socket", type=Path, help="Diretório privado do PostgreSQL da cópia antiga"
        )
        sub.add_argument("--config", type=Path, default=base / "linked.json")
        if name == "cut-request":
            sub.add_argument(
                "--operation", choices=("preview", "reverted", "released"), required=True
            )
        if name == "cut-apply":
            sub.add_argument("--decision", type=Path, required=True)
        else:
            sub.add_argument("--out", type=Path, required=True)
    for name, help_text in (
        ("grant-request", "Exportar pedido da empresa para a estação independente"),
        ("pending", "Consultar pendências sem alterar o canal"),
        ("stage-effect", "Conferir e preparar conciliação"),
        ("apply-effect", "Aplicar conciliação com decisão externa"),
    ):
        sub = subs.add_parser(name, help=help_text)
        sub.add_argument("--form", type=Path, required=True)
        if name != "grant-request":
            sub.add_argument("--authority", type=Path, default=base / "authority.json")
        if name in ("grant-request", "pending"):
            sub.add_argument("--out", type=Path, required=True)


def transfer(store, args):
    from .command import export, preflight

    with maintenance.lease(store, exclusive=True):
        migration.frozen(store)
        if args.task == "cut-status":
            form = transition.Consent.model_validate_json(private(args.decision))
            return transition.receipt(store, form)
        if args.task == "pin":
            transition.pin(store, private(args.public).decode("ascii"))
            return {"pinned": True}
        check(
            args.origin.is_absolute()
            and args.origin.resolve() == args.origin
            and not store.root.is_relative_to(args.origin)
            and not args.origin.is_relative_to(store.root)
        )
        if args.task in ("import", "cut-request"):
            preflight(args.out, store.root, args.origin)
        origin = legacy_source.Origin.read(args.origin, args.config, socket=args.source_socket)
        if args.task == "import":
            return export(args.out, migration.stage(store, origin))
        if args.task == "cut-request":
            request = transition.request(store, origin, args.operation)
            return export(args.out, request.model_dump())
        if args.task == "cut-apply":
            form = transition.Consent.model_validate_json(private(args.decision))
            return transition.apply(store, origin, form)
    raise ValueError


def channel(store, args):
    from .command import export

    schema = {"grant-request": Order, "pending": Account}.get(args.task, recovery.Resolution)
    form = schema.model_validate_json(private(args.form))
    check(form.installation == store.instance)
    if args.task == "grant-request":
        with store.control() as db:
            activation.covered(store, db, form.tenant)
        data = activation.request_packet(
            store, form.tenant, **form.model_dump(exclude={"tenant", "installation"})
        )
        return export(args.out, data)
    with closing(runtime.remote(store, args.authority)) as remote:
        if args.task == "pending":
            return export(args.out, recovery.pending(store, remote, form.tenant))
        if args.task == "stage-effect":
            recovery.stage(store, remote, form)
            return {"staged": True}
        if args.task == "apply-effect":
            recovery.apply(store, remote, form)
            return {"reconciled": True}
    raise ValueError
