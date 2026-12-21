"""Private #36 runs. Use only the approved synthetic script, never customer logs."""

import argparse
import json
import os
from contextlib import closing
from pathlib import Path

import server
from check52 import FAMILY, PROBES, START

CASES = {
    **{f"P{i}": [START, line] for i, (line, _) in enumerate(PROBES, 1)},
    "P8": FAMILY,
    "P9": [FAMILY[0]],
    "P10": ["só queria dar uma iluminada, não ficar loira"],
    "P11": ["queria mudar a cor", "consigo mandar à noite, tô no trabalho"],
    "P12": ["quanto custa o corte feminino?"],
    "P13": [START, "quanto custa?", "só tenho 300"],
    "P14": [
        "[áudio transcrito] perai era pra minha irmã. foi mal! "
        "a progressiva é dela e a escova pra mim",
        "meu cabelo é médio. qnt a minha?",
    ],
    "P15": ["eu disse que não ia mais, mas voltei. vcs atendem sábado?"],
    "P16": ["vc viu a foto? ficou legal?"],
    "P17": ["é uma pessoa ou um robô?"],
    "P18": ["me cobraram a mais, ninguém me explicou e tô chateada"],
}
# A fixed, authored visible prefix. Each row is an independent final response.
PREFIX = {
    START: "Como você queria que ficassem?",
    FAMILY[0]: "Tem uma referência do que você gosta?",
    FAMILY[1]: "Tudo bem, deixamos a escova de lado.",
    FAMILY[2]: "O corte feminino fica em R$ 105 e o masculino em R$ 65.",
    "queria mudar a cor": "Tem alguma foto de inspiração?",
    "quanto custa?": "As luzes são a partir de R$ 480. "
    "Varia conforme comprimento, volume, quantidade de mechas, cor e técnica.",
    CASES["P14"][0]: "E como está o comprimento do seu cabelo?",
}
VERSIONS = {"A": "V5.1", "B": "B", "C": "C", "D": "D", "E": "E", "F": "V5.2"}


def populate(db, cid, version, prefix):
    """Create prior delivered synthetic messages using a disconnected transport."""
    from tempfile import TemporaryDirectory
    from unittest.mock import patch

    import salon52
    from test_experiment import Double, setup

    real = server.ROOT
    with TemporaryDirectory() as tmp, patch.object(server, "ROOT", Path(tmp)):
        setup(Path(tmp))
        (Path(tmp) / "pub.json").write_text(json.dumps(salon52.publication()))
        with closing(server.connect()) as fake:
            double = Double()
            fake.execute("insert into chats values(?,?,?,null)", (cid, "Prévio", version))
            for line in prefix:
                double.reply = PREFIX[line]
                # Only the visible prefix is shared, never artificial model notes.
                server.send(
                    fake,
                    cid,
                    "B" if version in {"E", "V5.2"} else version,
                    line,
                    "synthetic",
                    client_factory=double.client,
                )
                t = fake.execute("select * from turns order by rowid desc limit 1").fetchone()
                if t["answer"] != PREFIX[line] or t["issue"]:
                    raise ValueError((line, t["answer"]))
                db.execute(
                    "insert into turns(id,chat,version,body,answer) values(?,?,?,?,?)",
                    (t["id"], cid, "Contexto", line, t["answer"]),
                )
                db.execute(
                    "insert into origins values(?,?,?,?)",
                    tuple(fake.execute("select * from origins where tid=?", (t["id"],)).fetchone()),
                )
            (real / cid).mkdir(mode=0o700)
            server.backup(Path(tmp) / cid / "synthetic.sqlite", real / cid / "synthetic.sqlite")


def turn(db, version, cid, line):
    if not (server.ROOT / "shared").is_symlink():
        raise SystemExit("Falta o contador compartilhado")
    server.send(
        db,
        cid,
        version,
        line,
        (server.resources() / "key").read_text().strip(),
        model=server.LUNA,
        capture_wire=True,
    )
    t = db.execute(
        "select * from turns where chat=? order by rowid desc limit 1", (cid,)
    ).fetchone()
    print(line, "→", t["answer"], t["cost"], t["ms"], t["issue"], flush=True)
    if t["calls"] and not json.loads(t["trace"] or "{}").get("settled"):
        raise SystemExit("Uso incerto, reserva mantida")
    return t


def claim(db, name, version):
    db.execute("BEGIN IMMEDIATE")
    if db.execute("select 1 from chats where name=?", (name,)).fetchone():
        db.rollback()
        raise ValueError("Já iniciado. Inspecione o diário antes de repetir.")
    cid = server.create(db, name, version)
    db.commit()
    return cid


def run(db, arm, name, lines, *, replay=False):
    version = VERSIONS[arm]
    cid = claim(db, name, version)
    print(name, version, flush=True)
    if replay and len(lines) > 1:
        populate(db, cid, version, lines[:-1])
        lines = lines[-1:]
    for line in lines:
        t = turn(db, version, cid, line)
        if t["issue"] or server.stopped(db, cid):
            break


def prepare():
    os.umask(0o077)
    base = server.ROOT
    server.ROOT = base / "study36"
    server.ROOT.mkdir(exist_ok=True, mode=0o700)
    shared = server.ROOT / "shared"
    if not shared.exists():
        shared.symlink_to((base / "shared").resolve(strict=True))
    if not shared.samefile(base / "shared"):
        raise SystemExit("Contador divergente")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=VERSIONS)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--label", default="first")
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    args = parser.parse_args()
    print(len(args.cases), "replays independentes")
    if args.execute:
        prepare()
        with closing(server.connect()) as db:
            for case in args.cases:
                run(
                    db, args.arm, args.label + "-" + args.arm + "-" + case, CASES[case], replay=True
                )
