"""Private synthetic interactive evaluation. One simulated client, one turn at a time."""

import argparse
import hashlib
import json
from contextlib import closing
from pathlib import Path

import server
from study52 import claim, prepare, turn

DIGEST = "f5762f79c61ab613a59bf30c06418ca4abe7988f3f84b0b39b3e80407c1235d5"


def run(case, label):
    prepare()
    with closing(server.connect()) as db:
        cid = claim(db, label + "-F-" + case["id"], "V5.2")
        print(case["persona"], case["risk"])
        for n, cue in enumerate(case["turns"]):
            print("Pauta sintética", cue, flush=True)
            body = cue if not n else input("Cliente > ").strip()
            if not body or len(body) > 500:
                break
            t = turn(db, "V5.2", cid, body)
            if t["issue"] or server.stopped(db, cid):
                break


if __name__ == "__main__":
    data = (Path(__file__).resolve().parents[1] / "docs/evals/livia36/reserva.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise SystemExit("Reserva divergente")
    cases = {c["id"]: c for c in json.loads(data)}
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=cases)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--label", default="final")
    args = parser.parse_args()
    if args.execute:
        run(cases[args.case], args.label)
    else:
        print(args.case, len(cases[args.case]["turns"]), "turnos planejados, sem execução.")
