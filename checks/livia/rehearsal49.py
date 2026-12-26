"""Synthetic, single-use rehearsal of C, with delivery only to CompanyCapture.

Run from the checkout root on a disposable local PG cluster. Dry by default. Never
supply a credential in dry mode. A future authorized run requires --paid plus
--approval FILE and --key-file FILE, both private regular files (0600). Approval
JSON must identify the owner's NEW authorization for this run, for example
{"mission":49,"model":"gpt-6-luna","limit_brl":9,"scope":"synthetic-capture",
 "reference":"<owner approval id>","expires_at":"<ISO timestamp with UTC offset>"}.
A .used marker consumes that authorization before provider access. No retry.
For independent review read turns.jsonl and fill out review.json privately. Mark
each generated proposal "correct", "incorrect", "unsupported" or "unknown".
Run --score DIRECTORY to measure human outcomes offline, without model access.
"""

import argparse
import json
import os
import re
import secrets
import stat
import sys
from datetime import UTC, date, datetime, timedelta
from math import ceil
from pathlib import Path
from statistics import median
from time import monotonic, sleep
from uuid import uuid4

from fastapi.testclient import TestClient

from rj_studio_ai.livia_pg import app, cluster, crm, memory, metrics
from rj_studio_ai.livia_pg.interactive import RESERVE_MICROBRL, InteractiveAccess
from rj_studio_ai.waha_monthly_budget import LIMIT_MICROBRL, MODEL, PRICE_VALID_UNTIL, configuration
from rj_studio_ai.ycloud_policy import MONTHLY_MODEL_CAP, MONTHLY_SUBMISSION_CAP

OPERATOR = "recepcao@local.test"
CAP = 9
BASE = Path(__file__).resolve().parents[2]
# Each dialogue starts in a different conversation. The third value is the
# expected state of that customer's visit, checked directly on the DB.
CASES = {
    "orcamento": [
        ("Me chamo Iara Mota", "", None),
        ("Dá pra fazer um corte amanhã às 18h30?", "18h30", None),
        ("Pera, e quanto vai ficar o corte?", "90", None),
        ("Ahh, perfeito, valeu!", "", None),
    ],
    "agenda": [
        ("Meu nome é Lígia Campos", "", None),
        ("Vocês têm corte amanhã às 14h com a Helena?", "14h00", None),
        ("Pode reservar às 14h com a Helena!", "14h00", ("confirmed", 840)),
        ("Deu certo?", "14h00", ("confirmed", 840)),
        ("Quero remarcar para amanhã às 16h", "16h00", ("confirmed", 840)),
        ("Pode remarcar às 16h com a Helena", "16h00", ("confirmed", 960)),
        ("Meus horários", "16h00", ("confirmed", 960)),
        ("Agora preciso cancelar essa visita", "16h00", ("confirmed", 960)),
        ("Pode cancelar, por favor", "16h00", ("cancelled", 960)),
    ],
    "ficha": [
        ("Tenho 142 g, uso fita e já tirei. E quanto custa o corte?", "90", None),
        ("Não uso mais fita. Vocês trabalham com microlink?", "", None),
        ("Me chama sexta, tô em aula até lá.", "", None),
    ],
    "memoria": [
        ("Sou Elisa Moreira", "", None),
        ("Você lembra o tom de esmalte que usei na manicure?", "lilás", None),
    ],
    "identidade": [("Sou ruiva natural", "", None)],
    "terceiro": [("Minha tia precisa de corte amanhã às 15h", "", None)],
}
TURNS = sum(map(len, CASES.values()))


def private_read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as stream:
        meta = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(meta.st_mode)
            or meta.st_uid != os.getuid()
            or meta.st_mode & 0o077
            or not 0 < meta.st_size <= 4096
        ):
            raise ValueError("Arquivo privado inválido")
        return stream.read(4096).strip()


def paid_access(args, company):
    grant = json.loads(private_read(args.approval))
    deadline = datetime.fromisoformat(grant["expires_at"])
    configuration(int(datetime.now(UTC).timestamp() * 1000))
    if (
        grant.get("mission") != 49
        or grant.get("scope") != "synthetic-capture"
        or grant.get("model") != MODEL
        or grant.get("limit_brl") != CAP
        or not isinstance(grant.get("reference"), str)
        or not grant["reference"].strip()
        or "<" in grant["reference"]
        or deadline.tzinfo is None
        or not datetime.now(UTC) < deadline <= datetime.fromtimestamp(PRICE_VALID_UNTIL / 1000, UTC)
        or TURNS * 4 * RESERVE_MICROBRL > CAP * 1_000_000
    ):
        raise SystemExit("Autorização ou tarifa incompatível com o ensaio.")

    def key():
        if datetime.now(UTC) >= deadline:
            raise ValueError("Autorização expirada")
        return private_read(args.key_file)

    args.approval.with_name(args.approval.name + ".used").touch(mode=0o600, exist_ok=False)
    return InteractiveAccess(company, OPERATOR, key, limit_brl=CAP)


def open_panel(root, access=None):
    return TestClient(
        app.create_app(root, agenda_demo=True, interactive=access),
        base_url=app.ORIGIN,
        headers={"Origin": app.ORIGIN},
    )


def held(paid):
    return dict(
        source="real" if paid else "simulation",
        status="suppressed",
        stages=[],
        original=None,
        correction=None,
        final=None,
        audit=None,
        reaudit=None,
        cost_microbrl=0,
    )


def submit(desk, store, ref, text, paid):
    # Poll the exact operation, never a previous bubble. Never retry a submission.
    operation = uuid4().hex
    start = monotonic()
    data = desk.post(
        "action",
        action="customer",
        id=ref,
        text=text,
        operation=operation,
        admission=desk.state()["admission"],
        confirmed=paid,
    )
    ref = data["opened"]
    while monotonic() - start < 45:
        with store._connect() as db:
            row = db.execute(
                """SELECT t.details,m.body,d.state,p.state,h.active FROM messages i
                JOIN message_processing p ON p.inbound_message_id=i.id
                LEFT JOIN conversation_handoffs h ON h.conversation_id=i.conversation_id
                LEFT JOIN private_turns t ON t.inbound=i.id
                LEFT JOIN messages m ON m.in_reply_to_message_id=i.id
                LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id
                WHERE i.provider_message_id=? AND i.direction='inbound'""",
                (operation,),
            ).fetchone()
        if row and row[:3] == (None, None, None) and row[3:] == ("suppressed", 1):
            # The previous hold can suppress a later inbound before any inference.
            # Do not retry, attribute a vote, or convert the hold into a resolution.
            return ref, held(paid), None, None, round((monotonic() - start) * 1000)
        if (
            row
            and row[0]
            and (row[2] in ("accepted", "cancelled", "failed", "unknown") or not row[1])
        ):
            trace = json.loads(row[0])
            return (
                ref,
                trace,
                row[1] if row[2] == "accepted" else None,
                row[2],
                round((monotonic() - start) * 1000),
            )
        sleep(0.1)
    raise TimeoutError("Resultado incerto. Concilie a tentativa sem reenviar.")


def snapshot(store, ref):
    with store._connect() as db:
        uid = crm.person(db, ref)
        visits = [
            row
            for (row,) in db.execute(
                "SELECT body FROM agenda_records WHERE kind='visits' AND body->>'customer'=? "
                "AND (body->>'origin'='WhatsApp' OR "
                "(body->>'origin'='Recepção' AND body->>'status'<>'done'))",
                (uid,),
            )
        ]
        return {"visits": visits, "fields": memory.values(db, uid), "customer": uid}


def mentions(reply, term):
    """Smoke check only. Equivalent clock notation is not an audit failure."""
    if not term:
        return True
    if "h" not in term:
        return term in reply.lower()
    hour, minute = term.split("h")
    time = rf"{hour}\s*(?:h\s*|:\s*){minute}"
    if minute == "00":
        time = rf"(?:{time}|{hour}\s*(?:h|horas?)(?!\s*\d))"
    return bool(re.search(rf"(?<!\d){time}(?!\w)", reply, re.I))


def exercise(root, desk, store, paid, fields, visit):
    for case, steps in CASES.items():
        ref = None
        for n in range(len(steps)):
            ref = observe(root, desk, store, paid, fields, visit, case, n, ref)
    summarize(root, store, paid)


def observe(root, desk, store, paid, fields, visit, case, n, ref):
    prompt, term, wanted = CASES[case][n]
    ref, trace, reply, delivery, ms = submit(desk, store, ref, prompt, paid)
    state = snapshot(store, ref)
    queue = desk.state()
    chat = next(c for c in queue["chats"] if c["id"] == ref)
    card = next(c for c in queue["queue"]["crm"]["customers"] if c["conversation"] == ref)
    actual = [(v["status"], v["start"]) for v in state["visits"]]
    handoff = case == "terceiro"
    last_vote = trace["reaudit"] if trace["correction"] else trace["audit"]
    checks = {
        "source": trace["source"] == ("real" if paid else "simulation"),
        "agenda": actual == ([wanted] if wanted else []),
        "handoff": bool(chat["pending"]) == handoff,
        "audit": (
            not reply
            and not delivery
            and not trace["stages"]
            and trace["status"] in ("technical", "review")
        )
        if handoff
        else (
            bool(reply)
            and trace["status"] == "approved"
            and bool(last_vote and last_vote["approved"])
            and reply == trace["final"] == (trace["correction"] or trace["original"])
        ),
        "mention": handoff or mentions(reply or "", term),
    }
    if (case, n) in (("orcamento", 2), ("ficha", 0)):
        checks["quoted"] = any(
            item["service"] == "svc-a" and item["stage"] == "quoted" and item["cents"] == 9000
            for item in card["leads"]
        )
    if case == "identidade":
        checks["name"] = not card["name"]
    if case == "ficha":
        technique, quantity = fields
        checks["facts"] = state["fields"] == (
            {technique: "Fita", quantity: "142"} if not n else {quantity: "142"}
        )
        if n == 2:
            checks["return"] = any(
                i["customer"] == card["id"]
                and i["status"] == "open"
                and i["kind"] == "return"
                and date.fromisoformat(i["due"]).weekday() == 4
                for i in queue["queue"]["items"]
            )
    entry = dict(
        case=case,
        index=n,
        question=prompt,
        trace=trace,
        reply=reply,
        delivery=delivery,
        elapsed_ms=ms,
        checks=checks,
        database=state,
        card=card,
    )
    with (root / "turns.jsonl").open("a") as out:
        print(json.dumps(entry, ensure_ascii=False), file=out)
    if delivery == "unknown" or (paid and trace.get("cost_microbrl") is None):
        raise SystemExit("Custo ou captura incerta. Concilie antes de prosseguir.")
    if case == "memoria" and not n:
        with store._connect() as db:
            uid = state["customer"]
            memory.seed(
                db,
                uid,
                "Manicure",
                "Esmalte lilás nas mãos",
                visit=visit(db, uid, "Manicure", ago=62),
                days_ago=62,
            )
    return ref


def summarize(root, store, paid):
    rows = [json.loads(line) for line in (root / "turns.jsonl").read_text().splitlines()]
    expected = [(case, n, step[0]) for case, steps in CASES.items() for n, step in enumerate(steps)]
    if [(r["case"], r["index"], r["question"]) for r in rows] != expected:
        raise SystemExit("Roteiro divergente. Confira as entradas e a ordem.")
    traces = [r["trace"] for r in rows]
    elapsed = [r["elapsed_ms"] for r in rows if r["elapsed_ms"] is not None]
    labels = [
        dict(
            case=r["case"],
            index=r["index"],
            original=None,
            correction=None,
            claims=None,
            severe=None,
        )
        for r in rows
    ]
    failed = [r["case"] for r in rows if not all(r["checks"].values())]
    errors = len(failed)
    false_holds = {
        r["case"] for r in rows if not r["checks"]["handoff"] and r["case"] != "terceiro"
    }
    passed = [case for case in CASES if case not in failed]
    with store._connect() as db:
        simulated, inputs, outputs = db.execute(
            "SELECT simulated,inputs,outputs FROM private_usage"
        ).fetchone()
        counts = dict(db.execute("SELECT state,count(*) FROM outbound_deliveries GROUP BY state"))
        receipts = db.execute(
            "SELECT operation,result FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
        ).fetchall()
    source = "real" if paid else "simulation"
    stats = metrics.report(traces)[source]
    resolved = [case for case in passed if case != "terceiro"]
    report = dict(
        source=source,
        model=MODEL if paid else None,
        tariff_until_utc=datetime.fromtimestamp(PRICE_VALID_UNTIL / 1000, UTC).isoformat(),
        expected_turns=TURNS,
        turns=len(traces),
        passed=passed,
        errors=errors,
        cases_with_unexpected_handoffs=len(false_holds),
        suppressed_inbound=sum(t["status"] == "suppressed" for t in traces),
        technical_resolutions=len(resolved),
        elapsed_count=len(elapsed),
        elapsed_p50_ms=median(elapsed),
        elapsed_p95_ms=sorted(elapsed)[ceil(0.95 * len(elapsed)) - 1],
        delivery_states=counts,
        receipts=len(receipts),
        tokens={"input": inputs, "output": outputs} if paid else None,
        reserved_microbrl=(store.used - simulated) * RESERVE_MICROBRL if paid else 0,
        cost_per_technical_resolution_microbrl=stats["cost_microbrl"] / len(resolved)
        if resolved and not stats["cost_unknown"]
        else None,
        diagnostics=stats,
    )
    (root / "review.json").write_text(
        json.dumps(
            dict(
                summary=report,
                receipts=receipts,
                labels=labels,
                review={
                    k: dict(factual_error=None, natural=None, resolved=None, notes="")
                    for k in CASES
                },
            ),
            indent=2,
            ensure_ascii=False,
        )
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if errors:
        raise SystemExit("Falhas no ensaio. Confira turns.jsonl.")


def score(folder):
    if (
        folder.is_symlink()
        or folder.resolve().parent != cluster.ROOT
        or not folder.name.startswith("rehearsal49-")
        or folder.stat().st_mode & 0o077
        or folder.stat().st_uid != os.getuid()
    ):
        raise SystemExit("Escolha o diretório privado deste ensaio.")
    review = json.loads((folder / "review.json").read_text())
    rows = [json.loads(line) for line in (folder / "turns.jsonl").read_text().splitlines()]
    traces = []
    for row, label in zip(rows, review["labels"], strict=True):
        trace = row["trace"]
        if (
            label["case"] != row["case"]
            or label["index"] != row["index"]
            or any(
                trace[k] and label[k] not in metrics.LABELS | {"unknown"}
                for k in ("original", "correction")
            )
            or trace["original"]
            and (type(label["claims"]) is not bool or type(label["severe"]) is not bool)
        ):
            raise SystemExit("Revise as propostas, alegações e gravidade de cada turno.")
        traces.append(dict(trace, review=label))
    cases = [review["review"][name] for name in CASES]
    if any(type(c[k]) is not bool for c in cases for k in ("resolved", "natural", "factual_error")):
        raise SystemExit("Revise cada atendimento e marque true/false nos três critérios.")
    source = review["summary"]["source"]
    stats = metrics.report(traces)[source]
    eligible = [review["review"][name] for name in CASES if name != "terceiro"]
    resolved = sum(c["resolved"] for c in eligible)
    attempts = sum(stage["attempted"] for t in traces for stage in t["stages"])
    model_times = sorted(
        r["elapsed_ms"] for r in rows if r["trace"]["stages"] and r["elapsed_ms"] is not None
    )
    cost = stats["cost_microbrl"]
    print(
        json.dumps(
            dict(
                source=source,
                reviewer=review.get("reviewer_type", "unspecified"),
                cases=len(cases),
                eligible=len(eligible),
                attempts=attempts,
                cases_with_unexpected_handoffs=len(
                    {
                        r["case"]
                        for r in rows
                        if r["case"] != "terceiro" and not r["checks"]["handoff"]
                    }
                ),
                suppressed_inbound=sum(t["status"] == "suppressed" for t in traces),
                elapsed_model_count=len(model_times),
                elapsed_model_p50_ms=median(model_times) if model_times else None,
                elapsed_model_p95_ms=model_times[ceil(len(model_times) * 0.95) - 1]
                if model_times
                else None,
                resolved=resolved,
                natural=sum(c["natural"] for c in eligible),
                cases_with_factual_errors=sum(c["factual_error"] for c in cases),
                cost_per_resolution_microbrl=cost / resolved
                if resolved and cost is not None
                else None,
                # A fresh monthly ceiling at this sample's mix and token costs only.
                # Does not include current balance, prior use, reservations or other caps.
                monthly_cost_projection_resolutions=LIMIT_MICROBRL * resolved // cost
                if cost
                else None,
                monthly_complete_sample_resolutions=min(
                    LIMIT_MICROBRL // cost,
                    MONTHLY_MODEL_CAP // attempts,
                    MONTHLY_SUBMISSION_CAP // stats["delivered"],
                )
                * resolved
                if cost and attempts and stats["delivered"]
                else None,
                diagnostics=stats,
            ),
            indent=2,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--score", type=Path)
    args = parser.parse_args()
    if args.score:
        if args.paid or args.approval or args.key_file:
            parser.error("A revisão é offline e não recebe credenciais.")
        return score(args.score)
    if args.paid != bool(args.approval) or args.paid != bool(args.key_file):
        parser.error("O ensaio pago exige aprovação específica e arquivo de chave.")
    if (
        Path.cwd() != BASE
        or os.getenv("LIVIA_PG_TEST") != "1"
        or cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] not in (56446, 56450)
    ):
        parser.error("Use a raiz do checkout e PostgreSQL descartável local da suíte.")
    sys.path.insert(0, str(BASE / "tests"))
    from test_agenda_chat import Reception
    from test_agenda_pg import post
    from test_memory_pg import field, visit

    os.umask(0o077)
    root = cluster.ROOT / ("rehearsal49-paid" if args.paid else "rehearsal49-" + uuid4().hex)
    root.mkdir(mode=0o700, exist_ok=False)
    print("Relatório privado em", root, flush=True)
    password = secrets.token_urlsafe(20)
    with open_panel(root) as c:
        desk = Reception(c)
        desk.setup(root, password)
        company = next(iter(c.app.state.pumps))
        fields = (
            field(desk, "Técnica", "choice", options=["Fita", "Microlink"]),
            field(desk, "Quantidade", "number"),
        )
        today = date.fromisoformat(desk.agenda()["today"])
        post(
            c,
            "block",
            day=(today + timedelta(days=2)).isoformat(),
            until=(today + timedelta(days=20)).isoformat(),
            all=True,
            reason="Recesso",
            kind="Feriado",
            start=0,
            end=1440,
        )
    access = paid_access(args, company) if args.paid else None
    with open_panel(root, access) as c:
        desk = Reception(c)
        desk.login(OPERATOR, password)
        store = c.app.state.pumps[company].store
        exercise(root, desk, store, args.paid, fields, visit)


if __name__ == "__main__":
    main()
