"""Whole conversations, with real answers visible on every subsequent turn."""

import argparse
from contextlib import closing

import server
from check52 import FAMILY
from study52 import VERSIONS, prepare, run, turn

DEV = {
    "M1": [
        *FAMILY,
        "o meu é só dar uma iluminada sem ficar loira",
        "meu orçamento é 300. rola?",
        "então esquece o meu",
        "e o dela mesmo?",
    ],
    "M2": [
        "oiii",
        "pensei numas mexas mas tenho medo kkk",
        "foi tinta preta ano passado",
        "queria só nas pontas",
        "n vou mandar foto. tô sem tempo agora",
        "e qto sairia?",
        "esse é o máximo?",
        "vou pensar, valeu",
    ],
}


def interactive(db, arm, name):
    version = VERSIONS[arm]
    if db.execute("select 1 from chats where name=?", (name,)).fetchone():
        raise SystemExit("Use um novo identificador.")
    cid = server.create(db, name, version)
    for _ in range(10):
        line = input("Cliente sintética > ").strip()
        if not line:
            break
        t = turn(db, version, cid, line)
        if t["issue"] or server.stopped(db, cid):
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arms", nargs="+", choices=VERSIONS)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--interactive")
    parser.add_argument("--label", default="dev")
    args = parser.parse_args()
    if args.execute:
        prepare()
        with closing(server.connect()) as db:
            for arm in args.arms:
                prefix = args.label + "-" + arm + "-"
                if args.interactive:
                    interactive(db, arm, prefix + args.interactive)
                else:
                    for case, lines in DEV.items():
                        run(db, arm, prefix + case, lines)
    else:
        print(len(args.arms), "braços,", sum(map(len, DEV.values())), "turnos por braço.")
