"""Read-only V5 replay. Print only structure, counters and equality flags."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import server
from trials import ROOT, situation
from turn_context import render, summary


def audit(db_path, chat_row):
    turns = []
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            """select body,answer,trace,metric,ms,cost from turns
        where chat=(select id from chats where rowid=?) order by rowid limit 2""",
            (chat_row,),
        ).fetchall()
    for body, answer, raw, usage, ms, cost in rows:
        trace = json.loads(raw)
        metric = json.loads(usage)
        assert trace["revision"] == "RJ-5.6"
        turns.append(dict(user=body, assistant=answer))
        _, ctx, wire, notes = situation(turns, "V5", server.Copy("V5"))
        prompt = wire["input"][0]["content"][0]["text"]
        size = len(json.dumps(wire, ensure_ascii=False).encode())
        print(
            dict(
                roles=[v["role"] for v in wire["input"]],
                bytes=size,
                same_bytes=size == trace["wire_bytes"],
                same_facts=[f.id for f in ctx.knowledge] == trace["facts"],
                empty_memory=notes == trace["summary"] == {},
                prices=sum(f.category.value == "price" for f in ctx.knowledge),
                directive="informe os valores individuais" in prompt,
                unchanged=trace["proposal"]["reply_text"] == trace["final"] == answer,
                intervention=any(trace.get(k) for k in ("guard", "handoff", "veto")),
                tokens=[
                    metric[k]
                    for k in (
                        "input_tokens",
                        "cached_input_tokens",
                        "cache_write_tokens",
                        "output_tokens",
                        "reasoning_tokens",
                    )
                ],
                ms=ms,
                microbrl=cost,
            )
        )


def baseline():
    cases = json.loads((ROOT / "v51/memory45.json").read_text())
    hits = prices = 0
    for case in cases:
        m = render(summary([(str(n), n, line) for n, line in enumerate(case["turns"])], 100))
        hits += set(case["confirmed"]) == ({m["serviço"]} if "serviço" in m else set())
        prices += case["price"] is True and m.get("pedido?") == "preço"
    return hits, prices


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot", type=Path)
    p.add_argument("--row", type=int)
    args = p.parse_args()
    print("V5 memory", baseline())
    if args.snapshot and args.row:
        audit(args.snapshot, args.row)
