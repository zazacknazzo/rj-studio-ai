"""V7 commands. Never log argv, a configuration value, an exception body or an operator form."""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from rj_studio_ai.livia_pg import cluster

from . import archive, archive_data, maintenance, runtime
from .archive_data import check
from .storage import Storage, directory
from .vault import Vault

HOME = Path("/var/lib/tribel")
PRIVATE = Path("/run/tribel")
SOCKETS = Path("/run/edge")
SPOOL = Path("/var/lib/spool")
OWNER = {"init", "prepare", "upgrade"}


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        self.exit(2, "Confira o comando e os campos com --help.\n")


def timestamp(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise ValueError


def export(path, value):
    check(path.is_absolute() and path.resolve() == path)
    directory(path.parent)
    archive_data.durable(
        path,
        json.dumps(
            value, default=timestamp, allow_nan=False, sort_keys=True, ensure_ascii=True
        ).encode(),
    )
    maintenance.sync(path.parent)
    return {"saved": True}


def vault_options(sub):
    sub.add_argument("--vault", type=Path, default=PRIVATE / "vault.json")
    sub.add_argument("--spool", type=Path, default=SPOOL)


def parser():
    p = Parser(
        prog="tribel",
        description="Operação da plataforma V7. Use arquivos privados para credenciais.",
    )
    p.add_argument("--root", type=Path, default=HOME)
    subs = p.add_subparsers(dest="task", required=True)
    subs.add_parser("schema", help="Obter a revisão da estrutura sem abrir a instalação")
    subs.add_parser("init", help="Inicializar somente uma pasta nova")
    subs.add_parser("identity", help="Guardar a identificação privada da instalação").add_argument(
        "--out", type=Path, required=True
    )
    for role in ("web", "hooks"):
        sub = subs.add_parser(role, help="Atender em um socket privado")
        sub.add_argument("--config", type=Path, default=PRIVATE / (role + ".json"))
        sub.add_argument("--sockets", type=Path, default=SOCKETS)
    sub = subs.add_parser("probe", help="Verificar serviço e acesso ao banco")
    sub.add_argument("role", choices=("web", "hooks"))
    sub.add_argument("--sockets", type=Path, default=SOCKETS)
    sub = subs.add_parser("prepare", help="Preparar cadastros verificados")
    sub.add_argument("--once", action="store_true")
    sub = subs.add_parser("worker", help="Executar somente concessões novas e verificadas")
    sub.add_argument("--authority", type=Path, default=PRIVATE / "authority.json")
    sub.add_argument("--api-file", type=Path, default=PRIVATE / "model")
    sub.add_argument("--workers", type=int, choices=range(1, 11), default=8)
    subs.add_parser("drain", help="Pausar os canais e conferir revogações")
    sub = subs.add_parser(
        "freeze", help="Bloquear o serviço. Uma mudança de estrutura exige nova cópia"
    )
    sub.add_argument("--target")
    vault_options(sub)
    subs.add_parser("upgrade", help="Atualizar ou retomar pelo mesmo pacote sob a barreira")
    subs.add_parser("thaw", help="Reabrir a aplicação depois de conferir todas as bases")
    return p


def store_for(args):
    path = args.root
    check(path.is_absolute() and path.resolve() == path)
    return Storage(path, slots=runtime.SLOTS.get(args.task, 4))


def role_check(task):
    if os.getenv("TRIBEL_PACKAGED") == "1" and task not in OWNER:
        check(not os.path.lexists(cluster.ROOT / "pg-owner"))


def execute(args):
    task = args.task
    role_check(task)
    if task == "schema":
        return {"schema": archive.schema_id()}
    if task == "probe":
        return runtime.probe(args.sockets, args.role)
    if task == "init":
        maintenance.initialize(args.root)
        return {"initialized": True, "schema": archive.schema_id()}
    store = store_for(args)
    if task == "freeze":
        vault = Vault.read(args.vault) if args.target is not None else None
        return maintenance.freeze(store, target=args.target, vault=vault, spool=args.spool)
    if task in ("drain", "upgrade", "thaw"):
        return {
            "drain": maintenance.drain,
            "upgrade": maintenance.upgrade,
            "thaw": maintenance.thaw,
        }[task](store)

    with maintenance.lease(store):
        if task == "identity":
            runtime.check_database(store)
            return export(args.out, {"installation": store.instance})
        if task in ("web", "hooks"):
            return runtime.serve(store, task, args.config, args.sockets)
        if task == "prepare":
            with runtime.shutdown_event() as stop:
                return runtime.prepare(store, stop, once=args.once)
        if task == "worker":
            return runtime.work(
                store, authority_file=args.authority, api_file=args.api_file, workers=args.workers
            )
    raise ValueError


def main(argv=None):
    os.umask(0o077)
    args = parser().parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(name)s %(message)s")
    for name in ("httpx", "httpcore", "psycopg", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).disabled = True
    try:
        data = execute(args)
        if data is not None:
            print(json.dumps(data, allow_nan=False, sort_keys=True), flush=True)
        return 0
    except Exception as error:
        print(
            json.dumps({"task": args.task, "error": type(error).__name__}),
            file=sys.stderr,
            flush=True,
        )
        return 1
