"""Isolated adaptive evaluation. No live channel, authorizations or synthetic cases in git.

Read an append-only JSON queue of fictional turns. Give the evaluator only the
accepted reply. The operator can inspect the full private record. A distinct,
single-use grant is required for each revision and partition of an approved run.
"""

import argparse
import hashlib
import json
import os
import secrets
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from catalog52 import configure
from fastapi.testclient import TestClient
from rehearsal49 import OPERATOR, open_panel, private_read, snapshot, submit
from test_agenda_chat import Reception

from rj_studio_ai.livia_pg import app, cluster
from rj_studio_ai.livia_pg.interactive import RESERVE_MICROBRL, InteractiveAccess
from rj_studio_ai.waha_monthly_budget import MODEL, PRICE_VALID_UNTIL, configuration


class LegacyExternal(Reception):
    """#51's external panel does not return the conversation ID or a CRM queue."""

    def post(self, path, **body):
        response = super().post(path, **body)
        if path == "action":
            with self.store._connect() as db:
                response["opened"] = db.execute(
                    "SELECT i.opaque_id FROM messages m "
                    "JOIN conversation_operation_ids i USING(conversation_id) "
                    "WHERE m.direction='inbound' AND m.provider_message_id=?",
                    (body["operation"],),
                ).fetchone()[0]
        return response


class External(Reception):
    def post(self, path, **body):
        if path == "action" and not body.get("id"):
            body["external_request"] = True
        return super().post(path, **body)


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def authorize(folder, company, spec, key_path):
    grant = json.loads(private_read(folder / "grant"))
    now = datetime.now(UTC)
    expiry = datetime.fromisoformat(grant["expires_at"])
    configuration(int(now.timestamp() * 1000))
    if (
        not now < expiry <= datetime.fromtimestamp(PRICE_VALID_UNTIL / 1000, UTC)
        or not grant["reference"]
        or not all(grant.get(k) == v for k, v in spec.items())
        or type(grant["limit_brl"]) is not int
        or not 1 <= grant["limit_brl"] <= 10
        or subprocess.check_output(["git", "status", "--porcelain"])
        or grant["sha"] != revision()
    ):
        raise ValueError("Escopo, revisão, validade ou autorização divergente.")

    def key():
        if datetime.now(UTC) >= expiry:
            raise ValueError("Autorização expirada.")
        return private_read(key_path)

    key()
    (folder / "used").touch(mode=0o600, exist_ok=False)
    return InteractiveAccess(company, OPERATOR, key, limit_brl=grant["limit_brl"])


def turns(folder, limit):
    for position in range(1, limit + 1):
        path = folder / f"{position:03}.in"
        until = time.monotonic() + 1200
        while not path.is_file():
            if (folder / "stop").exists() or time.monotonic() >= until:
                return
            time.sleep(0.25)
        yield position, json.loads(private_read(path))


def write(folder, index, response):
    target = folder / f"{index:03}.out"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(response, ensure_ascii=False))
    tmp.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--sample", required=True, choices=["central", "a", "b"])
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--limit", type=int, required=True)
    parser.add_argument("--side", choices=["base", "candidate"], required=True)
    parser.add_argument("--mode", choices=["internal", "external"], required=True)
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    folder = args.folder.resolve()
    mode = os.environ.get("LIVIA_INTERPRETATION")
    if (
        cluster.ROOT.parent != Path.cwd()
        or cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] != 56556
        or os.getenv("LIVIA_PG_TEST") != "1"
        or not 1 <= args.limit <= 40
        or folder.stat().st_mode & 0o077
        or mode != ("contextual" if args.side == "candidate" else "apply")
    ):
        parser.error("Confira a cópia isolada, modo, diretório e laboratório.")
    spec = dict(
        mission=52,
        model=MODEL,
        scope="synthetic-capture",
        sha=revision(),
        mode=args.mode,
        sample=args.sample,
        side=args.side,
        limit=args.limit,
        protocol=hashlib.sha256(args.protocol.read_bytes()).hexdigest(),
    )
    root = cluster.ROOT / ("trial52-" + uuid4().hex)
    root.mkdir(mode=0o700)
    password = secrets.token_urlsafe(20)
    with open_panel(root) as c:
        company = configure(root, c, password, args.sample)
    access = authorize(folder, company, spec, args.key_file) if args.key_file else None
    external = args.mode == "external"
    legacy = external and args.side == "base"
    harness = LegacyExternal if legacy else External if external else Reception
    with (
        TestClient(
            app.create_app(root, agenda_demo=not legacy, interactive=access),
            base_url=app.ORIGIN,
            headers={"Origin": app.ORIGIN},
        ) as c,
        (folder / "turns.jsonl").open("x") as out,
    ):
        desk = harness(c)
        desk.login(OPERATOR, password)
        store = desk.store = c.app.state.pumps[company].store
        if not access:
            # A dry run only verifies configuration. No automatic provider fallback.
            print("Preparação concluída, sem inferência.", flush=True)
            return
        refs = {}
        counts = {}
        (folder / "ready").write_text(root.name)
        for index, item in turns(folder, args.limit):
            case = item["case"]
            prompt = item["question"]
            if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 1000:
                raise ValueError("Entrada inválida")
            if access.remaining(store) < 4:
                raise SystemExit("Sem reserva para quatro chamadas. Não repetir esta entrada.")
            before = store.used
            ref, trace, reply, delivery, ms = submit(desk, store, refs.get(case), prompt, True)
            refs[case] = ref
            counts[case] = counts.get(case, 0) + 1
            database = snapshot(store, ref)
            queue = desk.state().get("queue", {"crm": {"customers": []}, "items": []})
            card = next((x for x in queue["crm"]["customers"] if x["conversation"] == ref), None)
            tasks = [
                t
                for t in queue["items"]
                if card and t["customer"] == card["id"] and t["status"] == "open"
            ]
            with store._connect() as db:
                database["intake"] = db.execute(
                    """SELECT desired_service,preferred_day,preferred_time,professional_preference
                    FROM appointment_intakes JOIN conversation_operation_ids USING(conversation_id)
                    WHERE opaque_id=? AND state='handoff'""",
                    (ref,),
                ).fetchone()
                if args.side == "candidate" and card:
                    database["memory"] = db.execute(
                        """SELECT kind,title,value,state,allowed FROM care_memory
                        WHERE customer=? ORDER BY recorded_at,id""",
                        (card["id"],),
                    ).fetchall()
            count = store.used - before
            row = dict(
                **spec,
                case=case,
                index=counts[case],
                question=prompt,
                reply=reply,
                trace=trace,
                delivery=delivery,
                elapsed_ms=ms,
                database=database,
                card=card,
                tasks=tasks,
                reserved=count * RESERVE_MICROBRL,
            )
            print(json.dumps(row, ensure_ascii=False, default=str), file=out, flush=True)
            if (
                delivery == "unknown"
                or trace.get("cost_microbrl") is None
                or count != sum(s["attempted"] for s in trace["stages"])
                or (reply and (reply != trace["final"] or delivery != "accepted"))
            ):
                raise SystemExit("Concilie a captura e as reservas. Não reenviar.")
            write(folder, index, dict(case=case, reply=reply))
            print(index, trace["status"], ms, count, access.remaining(store), flush=True)


if __name__ == "__main__":
    main()
