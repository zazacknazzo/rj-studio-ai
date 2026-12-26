"""Adaptive, capture-only evaluation of two frozen contextual revisions. Dry by default.

Run the same file from each clean checkout, with PYTHONPATH=src:tests:checks/livia.
The evaluator supplies one private batch at a time. No automatic retries. In paid
mode the shared plan limits the entire experiment and each authorization can be
consumed once. Only synthetic cases belong in this harness.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

import catalog52
import test_memory_pg
from rehearsal49 import OPERATOR, held, open_panel, private_read, snapshot
from test_agenda_chat import Reception
from trial52 import External, authorize, revision, write

from rj_studio_ai.livia_local.company_store import CompanyCapture
from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.livia_pg.interactive import RESERVE_MICROBRL
from rj_studio_ai.providers.base import OutboundPermanentError
from rj_studio_ai.waha_monthly_budget import MODEL


def digest(data):
    return hashlib.sha256(data).hexdigest()


def plan_for(folder, side, case, paid):
    plan = json.loads(private_read(folder / "plan.json"))
    trials = plan["trials"]
    maximum = sum(t["cap"] for t in trials.values()) * 2 * 4
    if (
        type(plan["ceiling_microbrl"]) is not int
        or not 1 <= maximum <= 400
        or not maximum * RESERVE_MICROBRL <= plan["ceiling_microbrl"] <= 41_779_200
        or plan["mission"] != 53
        or plan["model"] != MODEL
        or plan["source"] != ("real" if paid else "simulation")
        or (paid and plan["base"] == plan["candidate"])
        or revision() != plan[side]
        or subprocess.check_output(["git", "status", "--porcelain"])
        or not re.fullmatch("[a-f0-9]{64}", plan["manifest"])
        or not all(
            re.fullmatch("[A-Za-z0-9_-]{1,24}", k)
            and type(t["cap"]) is int
            and 1 <= t["cap"] <= 20
            and t["mode"] in ("internal", "external")
            and type(t["eligible"]) is bool
            and t["catalog"] in ("regular", "short")
            for k, t in trials.items()
        )
    ):
        raise ValueError("Plano, origem, teto ou revisão inválidos.")
    trial = trials[case]
    return dict(
        mission=53,
        side=side,
        sha=revision(),
        model=MODEL,
        case=case,
        scope="synthetic-capture",
        protocol=digest((folder / "plan.json").read_bytes()),
        runner=digest(Path(__file__).read_bytes()),
        date=plan["date"],
        **trial,
    )


def today():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()


def publication(kind):
    services, team = catalog52.publication("central")
    ids = ["z53", "h72", "m61", "k39", "u88", "t11"]
    names = [
        "Cuidado clássico das mãos",
        "Pedicure com esmaltação",
        "Corte com lavagem",
        "Escova no secador",
        "Mechas e luzes",
        "Tratamento hidratante",
    ]
    for item, name, code in zip(services, names, ids, strict=True):
        item.update(name=name, id=code)
    cut, short = (20, 30) if kind == "short" else (45, 45)
    services[2]["minutes"] = cut
    variants = services[3]["price"]["variants"]
    variants[0]["id"], variants[1]["id"] = "v86", "v62"
    team = [
        ("Luana Nóbrega", [(ids[0], 30), (ids[1], 45)]),
        ("Soraia Lopes", [(ids[2], cut), ("k39:v86", short), ("k39:v62", 60), (ids[5], 30)]),
    ]
    return [services[i] for i in (5, 3, 1, 2, 4, 0)], team


def private_folder(folder):
    info = folder.stat()
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Use uma pasta privada sem links.")


def provision(spec, folder, key):
    root = cluster.ROOT / ("trial53-" + uuid4().hex)
    root.mkdir(mode=0o700)
    password = secrets.token_urlsafe(24)
    fixture = publication(spec["catalog"])
    original = test_memory_pg.field

    def named_field(desk, title, kind, **options):
        # Both revisions receive the same typed field. Do not depend on newer metadata.
        return original(desk, "Peso em gramas" if kind == "number" else title, kind, **options)

    with (
        open_panel(root) as c,
        patch.object(catalog52, "publication", return_value=fixture),
        patch.object(test_memory_pg, "field", named_field),
    ):
        company = catalog52.configure(root, c, password)
    access = authorize(folder, company, spec, key) if key else None
    if access:
        if access.max_attempts < spec["cap"] * 4:
            raise ValueError("Reserva insuficiente para o lote.")
        # The parent plan funds both sides. Further restrict this single-use local counter.
        access.max_attempts = spec["cap"] * 4
    return root, password, company, access


def state(desk, store, ref):
    database = snapshot(store, ref)
    panel = desk.state()
    queue = panel["queue"]
    card = next((c for c in queue["crm"]["customers"] if c["conversation"] == ref), None)
    with store._connect() as db:
        database["intake"] = db.execute(
            """SELECT desired_service, preferred_day, preferred_time, professional_preference
            FROM appointment_intakes JOIN conversation_operation_ids USING(conversation_id)
            WHERE opaque_id=? AND state='handoff'""",
            (ref,),
        ).fetchall()
        database["memory"] = db.execute(
            """SELECT kind,title,value,state,allowed FROM care_memory
            WHERE customer=? ORDER BY recorded_at,id""",
            (database["customer"],),
        ).fetchall()
        database["receipts"] = db.execute(
            "SELECT operation,result FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
        ).fetchall()
    return dict(
        database=database,
        card=card,
        tasks=[t for t in queue["items"] if card and t["customer"] == card["id"]],
        pending=next((c["pending"] for c in panel["chats"] if c["id"] == ref), None),
        grid=desk.agenda()["visits"],
        staff=desk.agenda()["staff"],
    )


def wait_result(store, operation, paid):
    until = time.monotonic() + 45
    while time.monotonic() < until:
        with store._connect() as db:
            row = db.execute(
                """SELECT t.details,m.body,d.state,p.state,b.leader_id,i.id
                   FROM messages i JOIN message_processing p ON p.inbound_message_id=i.id
                   LEFT JOIN waha_message_batches b ON b.member_id=i.id
                   LEFT JOIN private_turns t ON t.inbound=i.id
                   LEFT JOIN messages m ON m.in_reply_to_message_id=i.id
                   LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id
                   WHERE i.provider_message_id=? AND i.direction='inbound'""",
                (operation,),
            ).fetchone()
        if (
            row
            and row[3] in ("suppressed", "completed")
            and (not row[1] or row[2] in ("accepted", "cancelled", "failed", "unknown"))
        ):
            raw, message, delivery, _, leader, mid = row
            trace = json.loads(raw) if raw else held(paid)
            if not raw and leader is not None and leader != mid:
                trace.update(status="grouped")
            return trace, message if delivery == "accepted" else None, delivery
        time.sleep(0.10)
    raise TimeoutError("Operação incerta, concilie sem reenviar.")


def employee(desk, ref, action):
    if action["api"] == "agenda" and action["body"]["op"] in {"block", "visit", "status"}:
        return desk.post("agenda", key=uuid4().hex, **action["body"])["result"]
    if action["api"] == "action" and action["body"]["action"] in {"take", "release", "resolve"}:
        chat = next(c for c in desk.state()["chats"] if c["id"] == ref)
        desk.post(
            "action",
            operation=uuid4().hex,
            id=ref,
            review=chat["review"],
            action=action["body"]["action"],
            confirmed=action["body"]["action"] == "release",
        )
        return action["body"]
    if action["api"] == "tasks" and action["body"]["op"] == "answer":
        body = action["body"]
        if set(body) != {"op", "id", "version", "answer", "cents"}:
            raise ValueError("Confira a pergunta e a versão da tarefa técnica.")
        response = desk.client.post("/api/tasks", json=dict(key=uuid4().hex, **body))
        # A stale or unsupported answer is part of the result, never retried.
        return dict(action="answer", status=response.status_code, version=body["version"])
    raise ValueError("Ação da equipe fora do ensaio.")


def batch(desk, store, access, ref, inputs):
    operations = []
    observed = []
    before = store.used
    interrupted = []
    send = CompanyCapture.send

    def intercept(capture, message, *, timeout_seconds):
        if capture.store is store and not interrupted and inputs.get("fail_after_commit"):
            with store._connect() as db:
                if db.execute(
                    "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
                ).fetchone():
                    interrupted.append(True)
                    raise OutboundPermanentError("Interrupção comprovada no transporte fictício.")
        return send(capture, message, timeout_seconds=timeout_seconds)

    def wait_attempt():
        until = time.monotonic() + 12
        while store.used == before and time.monotonic() < until:
            time.sleep(0.04)
        return store.used > before

    with patch.object(CompanyCapture, "send", intercept):
        for part in inputs["messages"]:
            if part.get("during_generation"):
                observed.append({"generation_observed": wait_attempt()})
            actions = part.get("employees", [])
            if "employee" in part:
                actions = [part["employee"]]
            for action in actions:
                observed.append(employee(desk, ref, action))
            operation = uuid4().hex
            prompt = part["question"]
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
                raise ValueError("Entrada inválida.")
            start = time.monotonic()
            ref = desk.post(
                "action",
                action="customer",
                id=ref,
                text=prompt,
                operation=operation,
                admission=desk.state()["admission"],
                confirmed=bool(access),
            )["opened"]
            operations.append((operation, start, prompt))
            if "race" in part:
                observed.append({"generation_observed": wait_attempt()})
                observed.append(employee(desk, ref, part["race"]))
        rows = []
        for operation, start, prompt in operations:
            trace, reply, delivery = wait_result(store, operation, bool(access))
            count = sum(s["attempted"] for s in trace["stages"])
            rows.append(
                dict(
                    operation=operation,
                    question=prompt,
                    reply=reply,
                    trace=trace,
                    delivery=delivery,
                    elapsed_ms=round(1000 * (time.monotonic() - start)),
                    reserved=count * RESERVE_MICROBRL if access else 0,
                )
            )
    return ref, rows, store.used - before, dict(employee=observed, injection=bool(interrupted))


def run(folder, spec, key):
    root, password, company, access = provision(spec, folder, key)
    with open_panel(root, access) as client, (folder / "turns.jsonl").open("x") as out:
        desk = (External if spec["mode"] == "external" else Reception)(client)
        desk.login(OPERATOR, password)
        store = desk.store = client.app.state.pumps[company].store
        if (
            getattr(store, "external_channel", None)
            or not store.agenda_demo
            or store.channel != "simulation-" + company
            or store.used
        ):
            raise ValueError("Exigida captura nova, sem canal comercial.")
        (folder / "ready").write_text(root.name)
        ref = None
        index = 0
        while index < spec["cap"]:
            path = folder / f"{index + 1:03}.in"
            until = time.monotonic() + 1200
            while not path.is_file():
                if (folder / "stop").exists() or time.monotonic() >= until:
                    return
                time.sleep(0.2)
            if (folder / "stop").exists() or spec["date"] != today():
                return
            inputs = json.loads(private_read(path))
            n = len(inputs["messages"])
            if not 1 <= n <= spec["cap"] - index or access and access.remaining(store) < 4 * n:
                raise ValueError("Lote fora do teto.")
            ref, rows, count, observations = batch(desk, store, access, ref, inputs)
            observed = state(desk, store, ref)
            for row in rows:
                index += 1
                data = dict(**spec, **row, **observations, **observed, index=index, batch_size=n)
                print(json.dumps(data, ensure_ascii=False, default=str), file=out, flush=True)
            if (
                any(
                    r["delivery"] == "unknown"
                    or r["trace"]["cost_microbrl"] is None
                    or r["reply"]
                    and r["reply"] != r["trace"]["final"]
                    or len(r["trace"]["stages"]) > 4
                    for r in rows
                )
                or access
                and count * RESERVE_MICROBRL != sum(r["reserved"] for r in rows)
            ):
                raise SystemExit("Concilie as capturas e reservas. Não reenviar.")
            for i, row in enumerate(rows, start=index - n + 1):
                write(folder, i, dict(reply=row["reply"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("side", choices=["base", "candidate"])
    parser.add_argument("case")
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if (
        args.paid != bool(args.key_file)
        or cluster.ROOT.parent != Path.cwd()
        or cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] != 56654
        or os.getenv("LIVIA_PG_TEST") != "1"
        or os.getenv("LIVIA_INTERPRETATION") != "contextual"
    ):
        parser.error("Confira a autorização, a raiz, o ambiente e a porta do laboratório.")
    private_folder(args.folder)
    spec = plan_for(args.folder, args.side, args.case, args.paid)
    folder = args.folder / f"{args.side}-{args.case}"
    private_folder(folder)
    if spec["date"] != today():
        parser.error("A data local diverge do plano.")
    run(folder, spec, args.key_file)


if __name__ == "__main__":
    main()
