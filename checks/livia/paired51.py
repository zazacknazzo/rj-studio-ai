"""Private paired lab. Same fixture across two trees, loopback PG, no external delivery."""

import argparse
import hashlib
import json
import os
import secrets
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from conversations49 import configure
from rehearsal49 import OPERATOR, open_panel, private_read, snapshot, submit
from test_agenda_chat import Reception
from test_memory_pg import visit

from rj_studio_ai.livia_pg import cluster, memory
from rj_studio_ai.livia_pg.interactive import RESERVE_MICROBRL, InteractiveAccess
from rj_studio_ai.waha_monthly_budget import MODEL, configuration


def access(args, company, sha):
    if args.grant is None:
        return None
    grant = json.loads(private_read(args.grant))
    expiry = datetime.fromisoformat(grant["expires_at"])
    configuration(int(datetime.now(UTC).timestamp() * 1000))
    if (
        (grant["mission"], grant["scope"], grant["model"]) != (51, "synthetic-capture", MODEL)
        or grant["sha"] != sha
        or grant["mode"] != os.getenv("LIVIA_INTERPRETATION", "off")
        or not grant["reference"]
        or grant["cases"] != hashlib.sha256(args.cases.read_bytes()).hexdigest()
        or not 1 <= grant["limit_brl"] <= 10
        or datetime.now(UTC) >= expiry
        or subprocess.check_output(["git", "status", "--porcelain"])
    ):
        raise SystemExit("Confira a revisão, os casos e a autorização desta rodada.")

    def key():
        if datetime.now(UTC) >= expiry:
            raise ValueError("Autorização encerrada")
        return private_read(args.key_file)

    key()
    args.grant.with_suffix(".used").touch(mode=0o600, exist_ok=False)
    return InteractiveAccess(company, OPERATOR, key, limit_brl=grant["limit_brl"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--grant", type=Path)
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    if (
        cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] != 56551
        or os.getenv("LIVIA_PG_TEST") != "1"
        or bool(args.grant) != bool(args.key_file)
        or cluster.ROOT.parent != Path.cwd()
    ):
        parser.error("Use a cópia de laboratório com captura e base descartável.")
    os.umask(0o077)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    root = cluster.ROOT / ("lab51-" + uuid4().hex)
    root.mkdir(mode=0o700)
    print(root.name, flush=True)
    cases = json.loads(args.cases.read_text())
    password = secrets.token_urlsafe(20)
    with open_panel(root) as c:
        company = configure(root, c, password)
    cap = access(args, company, sha)
    with open_panel(root, cap) as c, (root / "turns.jsonl").open("x") as out:
        desk = Reception(c)
        desk.login(OPERATOR, password)
        store = c.app.state.pumps[company].store
        for case in cases:
            ref = None
            for n, prompt in enumerate(case["turns"], 1):
                if cap and cap.remaining(store) < 4:
                    raise SystemExit("Sem reserva para um turno completo")
                ref, trace, reply, delivery, ms = submit(desk, store, ref, prompt, bool(cap))
                state = snapshot(store, ref)
                queue = desk.state()["queue"]
                card = next(c for c in queue["crm"]["customers"] if c["conversation"] == ref)
                tasks = [
                    t
                    for t in queue["items"]
                    if t["customer"] == card["id"] and t["status"] == "open"
                ]
                record = dict(
                    case=case["id"],
                    index=n,
                    sha=sha,
                    question=prompt,
                    reply=reply,
                    trace=trace,
                    delivery=delivery,
                    elapsed_ms=ms,
                    database=state,
                    card=card,
                    tasks=tasks,
                    reserved=len(trace["stages"]) * RESERVE_MICROBRL if cap else 0,
                )
                print(json.dumps(record, ensure_ascii=False), file=out, flush=True)
                print(case["id"], n, trace["status"], len(trace["stages"]), delivery, flush=True)
                if (
                    delivery == "unknown"
                    or (cap and trace.get("cost_microbrl") is None)
                    or (reply and (reply != trace["final"] or delivery != "accepted"))
                ):
                    raise SystemExit("Concilie captura e consumo antes de continuar.")
                if n == 1 and "episode" in case:
                    with store._connect() as db:
                        uid = state["customer"]
                        title, description = case["episode"]
                        memory.seed(
                            db,
                            uid,
                            title,
                            description,
                            visit=visit(db, uid, title, ago=53),
                            days_ago=53,
                        )


if __name__ == "__main__":
    main()
