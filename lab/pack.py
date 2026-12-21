"""Single optional trial. Dry run by default. Never acquire credentials for planning."""

import argparse
import json
import os
import secrets
import time
from contextlib import closing
from uuid import uuid4

import server
from rates import LUNA
from trials import REVISION, disposition, flags, read_cases, situation

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.grounding import finalize_reply

EXPECTED = {
    "purpose": "issue35-frozen",
    "revision": REVISION,
    "cap_microbrl": server.PACKAGE_CAP,
    "model": LUNA,
    "approved": True,
}


def collect(db, case, arm, key):
    """One final turn; immutable claim prevents paid replay even after a crash."""
    version = "V4.2" if arm == "V4.2" else "V5"
    profile = server.Copy(version)
    msg, ctx, _, notes = situation(case["turns"], arm, profile)
    tid = uuid4().hex
    if not db.execute(
        "insert or ignore into package_runs values(?,?,?)", (tid, case["id"], arm)
    ).rowcount:
        raise RuntimeError("Caso já reivindicado. Confira o diário antes de retomar.")
    db.execute("insert into turns(id,version,body) values(?,?,?)", (tid, version, msg.body))
    meter = server.Meter(db, tid, key, model=LUNA)
    meter.package = True
    if version == "V5":
        meter.trace.update(revision=REVISION, summary=notes)
    start = time.monotonic()
    try:
        generated = meter.generate(msg, context=ctx, remaining_budget=24)
        result = finalize_reply(generated.decision, customer_message=msg.body, context=ctx)
        answer = result.reply_text
        if result.handoff:
            from rj_studio_ai.handoff import handoff_confirmation, safe_handoff_reason

            answer = handoff_confirmation(safe_handoff_reason(result.handoff_reason), msg.body)
        meter.trace.update(review=flags(case, answer), handoff=result.handoff)
        db.execute(
            "update turns set answer=?,ms=? where id=?",
            (answer, round(1000 * (time.monotonic() - start)), tid),
        )
        return answer
    except GenerationFailure as exc:
        raise RuntimeError("Provedor ou veto. Inspecione a reserva local.") from exc
    finally:
        db.execute("update turns set trace=? where id=?", (json.dumps(meter.trace), tid))


def main(execute=False):
    os.umask(0o077)
    cases = [c for c in read_cases() if disposition(c["turns"]) == "elegível"]
    print(
        "Pares",
        len(cases),
        " · chamadas máximas",
        2 * len(cases),
        " · teto R$",
        server.PACKAGE_CAP / 1e6,
        " · preservar R$",
        server.INTERACTIVE_FLOOR / 1e6,
    )
    if not execute:
        return
    approval = server.ROOT / "approved-pack35.json"
    if not approval.is_file() or json.loads(approval.read_text()) != EXPECTED:
        raise SystemExit("Não há autorização específica para o pacote.")
    if server.resources() == server.ROOT:
        raise SystemExit("Contador compartilhado obrigatório.")
    with closing(server.connect()) as db:
        if db.execute("select count(*) from package_runs").fetchone()[0]:
            raise SystemExit("Pacote já iniciado. Nunca repita automaticamente.")
        key = (server.resources() / "key").read_text().strip()
        if not key:
            raise SystemExit("Sem acesso.")
        for case in cases:
            versions = ["V4.2", "V5"]
            secrets.SystemRandom().shuffle(versions)
            answers = {v: collect(db, case, v, key) for v in versions}
            pid = uuid4().hex
            turns = case["turns"]
            hist = [dict(body=t["user"], answer=t["assistant"]) for t in turns[:-1]]
            db.execute("insert into pair_revisions values(?,?)", (pid, REVISION))
            db.execute(
                "insert into comparisons values(?,?,?,?,?,?)",
                (
                    pid,
                    "pack35",
                    case["id"],
                    turns[-1]["user"],
                    json.dumps(hist[-6:]),
                    json.dumps(answers),
                ),
            )
            print(case["id"], "par salvo")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--execute", action="store_true")
    main(cli.parse_args().execute)
