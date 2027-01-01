"""V7 commands. Never log argv, a configuration value, an exception body or an operator form."""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from rj_studio_ai.livia_pg import cluster

from . import archive, archive_data, handover, maintenance, operations, reversal, runtime
from .archive_data import check
from .storage import Storage, directory, private
from .vault import Vault

HOME = Path("/var/lib/tribel")
PRIVATE = Path("/run/tribel")
SOCKETS = Path("/run/edge")
SPOOL = Path("/var/lib/spool")
FEED = Path("/var/lib/observations")
NOTICES = Path("/var/lib/notice")
OWNER = {
    "init",
    "prepare",
    "upgrade",
    "restore",
    "import",
    "cut-request",
    "cut-apply",
    "return-prepare",
    "return-admit",
    "return-thaw",
}


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        self.exit(2, "Confira o comando e os campos com --help.\n")


def timestamp(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise ValueError


def preflight(path, *protected):
    archive_data.outside(path, *protected)
    directory(path.parent)
    if os.path.lexists(path):
        raise FileExistsError
    check(os.access(path.parent, os.W_OK | os.X_OK))


def encoded(value):
    return json.dumps(
        value, default=timestamp, allow_nan=False, sort_keys=True, ensure_ascii=True
    ).encode()


def export(path, value):
    preflight(path)
    archive_data.durable(path, encoded(value))
    maintenance.sync(path.parent)
    return {"saved": True}


def vault_options(sub, *, staging=True):
    sub.add_argument("--vault", type=Path, default=PRIVATE / "vault.json")
    if staging:
        sub.add_argument("--spool", type=Path, default=SPOOL)


def parser():
    p = Parser(
        prog="tribel",
        description="Operação da plataforma V7. Use arquivos privados para credenciais.",
    )
    p.add_argument("--root", type=Path, default=HOME)
    subs = p.add_subparsers(dest="task", required=True)
    subs.add_parser("schema", help="Obter a revisão da estrutura sem abrir a instalação")
    sub = subs.add_parser("init", help="Inicializar somente uma pasta nova")
    sub.add_argument("--cluster", help="Nome do agrupamento vazio preparado pelo pacote")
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
    sub = subs.add_parser(
        "observe", help="Acompanhar serviços e contas e gravar somente sinais agregados"
    )
    sub.add_argument("--feed", type=Path, default=FEED)
    sub.add_argument("--web-sockets", type=Path, default=SOCKETS / "web")
    sub.add_argument("--hook-sockets", type=Path, default=SOCKETS / "hooks")
    sub.add_argument("--alert-status", type=Path)
    sub.add_argument("--once", action="store_true")
    sub = subs.add_parser(
        "alerts", help="Verificar o sinal agregado e avisar apenas o responsável configurado"
    )
    sub.add_argument("--config", type=Path, required=True)
    sub.add_argument("--feed", type=Path, default=FEED)
    sub.add_argument("--state", type=Path, default=NOTICES)
    mode = sub.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="Um ciclo com possibilidade de envio")
    mode.add_argument(
        "--test", action="store_true", help="Solicitar um e-mail de teste para o responsável"
    )
    sub = subs.add_parser("worker", help="Executar somente concessões novas e verificadas")
    sub.add_argument("--authority", type=Path, default=PRIVATE / "authority.json")
    sub.add_argument("--api-file", type=Path, default=PRIVATE / "model")
    sub.add_argument("--workers", type=int, choices=range(1, 11), default=8)
    subs.add_parser("drain", help="Pausar os canais e conferir revogações")
    sub = subs.add_parser(
        "retire-drain", help="Concluir revogações após a parada, sem ativar canais"
    )
    sub.add_argument("--authority", type=Path, default=PRIVATE / "authority.json")
    sub = subs.add_parser(
        "freeze", help="Bloquear o serviço. Uma mudança de estrutura exige nova cópia"
    )
    sub.add_argument("--target")
    vault_options(sub)
    subs.add_parser("upgrade", help="Atualizar ou retomar pelo mesmo pacote sob a barreira")
    subs.add_parser("thaw", help="Reabrir a aplicação depois de conferir todas as bases")
    sub = subs.add_parser("backup", help="Criar uma cópia ou executar o serviço periódico")
    vault_options(sub)
    every = sub.add_mutually_exclusive_group()
    every.add_argument("--out", type=Path)
    every.add_argument("--interval", type=int, help="Intervalo de 60 a 600 segundos entre capturas")
    sub = subs.add_parser("record-drill", help="Verificar comprovante de recuperação integral")
    vault_options(sub)
    sub.add_argument("--proof", type=Path, required=True)
    sub = subs.add_parser("return-choice", help="Identificar a captura da barreira nesta origem")
    sub.add_argument("--out", type=Path, required=True)
    sub = subs.add_parser(
        "return-retire", help="Inabilitar esta origem de forma permanente após decisão independente"
    )
    sub.add_argument("--decision", type=Path, required=True)
    sub.add_argument("--out", type=Path, required=True)
    for op, label in (
        ("fetch", "Preparar cópia para transferência privada"),
        ("restore", "Recuperar sem acesso ao cofre nem à rede"),
        ("return-prepare", "Reconstruir a edição anterior sem acesso à rede"),
        ("return-admit", "Validar a substituição em recinto isolado e manter a barreira"),
        ("return-thaw", "Rever o receptor e liberar a barreira pelo mesmo socket sem rede"),
    ):
        sub = subs.add_parser(op, help=label)
        if op == "return-prepare":
            sub.add_argument("--ticket", type=Path, required=True)
        elif op in ("return-admit", "return-thaw"):
            sub.add_argument("--receipt", type=Path, required=True)
        else:
            sub.add_argument("--choice", type=Path, required=True)
        sub.add_argument("--escrow", type=Path, required=True)
        if op not in ("return-admit", "return-thaw"):
            sub.add_argument("--exchange", type=Path, required=True)
        if op == "fetch":
            vault_options(sub, staging=False)
        else:
            sub.add_argument("--target", type=Path, required=True)
            sub.add_argument("--socket", type=Path, required=True)
            sub.add_argument("--port", type=int, default=5432)
    operations.options(subs, PRIVATE)
    return p


def store_for(args):
    path = args.root
    check(path.is_absolute() and path.resolve() == path)
    return Storage(path, slots=runtime.SLOTS.get(args.task, 4))


def role_check(task):
    if os.getenv("TRIBEL_PACKAGED") == "1" and task not in OWNER:
        check(not os.path.lexists(cluster.ROOT / "pg-owner"))


def backup(store, args):
    vault = Vault.read(args.vault)
    if args.interval is not None:
        check(vault.external and 60 <= args.interval <= 600)
        with runtime.shutdown_event() as stop:
            runtime.snapshots(store, vault, args.spool, args.interval, stop)
        return
    if args.out:
        vault.separate(args.out)
    result = archive.backup(store, vault, args.spool)
    if args.out:
        export(
            args.out,
            handover.Selection(
                installation=store.instance, snapshot=result["snapshot"]
            ).model_dump(),
        )
    return {
        name: result[name] for name in ("companies", "external", "bytes", "added_bytes", "seconds")
    }


def exchange(args):
    choice = handover.Selection.model_validate_json(private(args.choice))
    if args.task == "fetch":
        return handover.fetch(Vault.read(args.vault), choice, args.escrow, args.exchange)
    result = handover.recover(
        choice, args.escrow, args.exchange, args.target, socket=args.socket, port=args.port
    )
    return {
        name: result[name] for name in ("companies", "partial", "rows", "quarantined", "seconds")
    }


def execute(args):
    task = args.task
    role_check(task)
    if task == "schema":
        return {"schema": archive.schema_id()}
    if task in ("fetch", "restore", "return-prepare", "return-admit", "return-thaw"):
        for field in ("target", "exchange", "escrow"):
            if hasattr(args, field):
                receiver = field == "target" and task in ("return-admit", "return-thaw")
                archive_data.outside(getattr(args, field), args.root, receiver=receiver)
    if task in ("fetch", "restore"):
        return exchange(args)
    if task == "return-prepare":
        return reversal.prepare(
            args.ticket, args.escrow, args.exchange, args.target, socket=args.socket, port=args.port
        )
    if task in ("return-admit", "return-thaw"):
        operation = reversal.admit if task == "return-admit" else reversal.release
        return operation(args.escrow, args.target, args.receipt, socket=args.socket, port=args.port)
    if task == "alerts":
        from . import notice

        check(not os.path.lexists(args.root / "key"))
        for path in (args.config, args.feed, args.state):
            archive_data.outside(path, args.root)
        with runtime.shutdown_event() as stop:
            return notice.run(
                args.config, args.feed, args.state, stop, once=args.once, test=args.test
            )
    if task == "probe":
        return runtime.probe(store_for(args), args.sockets, args.role)
    if task == "init":
        if args.cluster is not None or os.getenv("TRIBEL_PACKAGED") == "1":
            maintenance.fresh_cluster(args.cluster)
        maintenance.initialize(args.root)
        return {"initialized": True, "schema": archive.schema_id()}
    store = store_for(args)
    if getattr(args, "out", None):
        preflight(args.out, store.root)
    if task == "return-choice":
        return export(args.out, reversal.selection(store).model_dump())
    if task == "return-retire":
        consent = reversal.Authority.model_validate_json(private(args.decision))
        receipt = reversal.retire(store, consent)
        return export(args.out, json.loads(receipt))
    if task in operations.COLD:
        return operations.transfer(store, args)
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
        if task == "retire-drain":
            from contextlib import closing

            from . import activation

            with closing(runtime.remote(store, args.authority)) as remote:
                return activation.finish_drain(store, remote)
        if task in operations.GRANTS:
            return operations.channel(store, args)
        if task == "backup":
            return backup(store, args)
        if task == "record-drill":
            result = archive.record_drill(store, Vault.read(args.vault), args.proof, args.spool)
            return {name: result[name] for name in ("companies", "external", "seconds")}
        if task == "identity":
            runtime.check_database(store)
            return export(args.out, {"installation": store.instance})
        if task in ("web", "hooks"):
            return runtime.serve(store, task, args.config, args.sockets)
        if task == "observe":
            from . import supervisor

            with runtime.shutdown_event() as stop:
                return supervisor.run(
                    store,
                    stop,
                    feed=args.feed,
                    web_sockets=args.web_sockets,
                    hook_sockets=args.hook_sockets,
                    receiver=args.alert_status,
                    once=args.once,
                )
        if task == "prepare":
            runtime.check_database(store)
            with runtime.shutdown_event() as stop, runtime.started.service("prepare"):
                return runtime.prepare(store, stop, once=args.once)
        if task == "worker":
            return runtime.work(
                store, authority_file=args.authority, api_file=args.api_file, workers=args.workers
            )
    raise ValueError


def main(argv=None):
    return run(parser(), execute, argv)


def run(options, handler, argv=None):
    os.umask(0o077)
    args = options.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(name)s %(message)s")
    for name in ("httpx", "httpcore", "psycopg", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).disabled = True
    try:
        data = handler(args)
        if data is not None:
            print(json.dumps(data, allow_nan=False, sort_keys=True), flush=True)
            if args.task == "retire-drain" and (data["retirements"] or data["unavailable"]):
                return 1
            if args.task == "alerts" and args.test and data["transport"] != "accepted":
                return 1
        return 0
    except Exception as error:
        print(
            json.dumps({"task": args.task, "error": type(error).__name__}),
            file=sys.stderr,
            flush=True,
        )
        return 1
