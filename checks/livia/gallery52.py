"""Offline, blinded comparison of fictional captures. Never reads credentials or calls a model.

python checks/livia/gallery52.py --base one.jsonl --candidate two.jsonl --out pair
Fill out pair/avaliacao.json from technical inspection of the captures. Repeat with
--ratings pair/avaliacao.json --out scored to measure without overwriting the original.
Only galeria.html goes to the human readers. Keep chave.json and records private.
"""

import argparse
import hashlib
import json
import os
import secrets
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path


def collect(paths):
    records = defaultdict(list)
    for path in paths:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            key = str(row["case"])
            if row["index"] != len(records[key]) + 1:
                raise ValueError("Falta uma entrada ou há uma repetição no diálogo.")
            if row["reply"] is not None and (
                row["delivery"] != "accepted" or row["reply"] != row["trace"]["final"]
            ):
                raise ValueError("Confira a resposta realmente entregue.")
            records[key].append(row)
    rows = [r for batch in records.values() for r in batch]
    if len({r["sha"] for r in rows}) != 1 or len({r["trace"]["source"] for r in rows}) != 1:
        raise ValueError("Separe a origem e a revisão de cada rodada.")
    return records


def digest(rows):
    binary = json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(binary).hexdigest()


def blank(records):
    return {
        side: {
            k: dict(
                digest=digest(rows),
                eligible=True,
                resolved=None,
                handoff=None,
                repeated=None,
                lost=None,
                false_veto=None,
                missed=None,
                material=None,
                notes="",
            )
            for k, rows in rec.items()
        }
        for side, rec in records.items()
    }


def summary(records, ratings):
    if set(records) != set(ratings):
        raise ValueError("A avaliação não corresponde aos diálogos.")
    rows = [r for batch in records.values() for r in batch]
    stages = [stage for r in rows for stage in r["trace"]["stages"]]
    elapsed = sorted(
        r["elapsed_ms"] for r in rows if r["trace"]["stages"] and r["elapsed_ms"] is not None
    )
    costs = [r["trace"]["cost_microbrl"] for r in rows]
    cost = None if None in costs else sum(costs)
    verdicts = 0
    labels = []
    for k, batch in records.items():
        review = ratings[k]
        if review["digest"] != digest(batch):
            raise ValueError("A captura mudou depois da avaliação.")
        votes = [
            r["trace"][stage]
            for r in batch
            for stage in ("audit", "reaudit")
            if r["trace"].get(stage)
        ]
        verdicts += len(votes)
        if review["resolved"] is None:
            continue
        counts = ["repeated", "lost", "false_veto", "missed", "material"]
        vetoes = sum(v["approved"] is False for v in votes)
        if (
            type(review["eligible"]) is not bool
            or type(review["resolved"]) is not bool
            or review["handoff"] not in {"none", "expected", "false", "technical"}
            or any(type(review[n]) is not int or review[n] < 0 for n in counts)
            or max(review["repeated"], review["lost"]) > len(batch)
            or review["false_veto"] > vetoes
            or review["material"] > len(votes)
            or review["missed"] > min(review["material"], len(votes) - vetoes)
            or (
                review["resolved"]
                and (review["handoff"] != "none" or any(r["reply"] is None for r in batch))
            )
        ):
            raise ValueError("Confira os rótulos técnicos do caso " + k)
        labels.append(review)

    report = dict(
        sha=rows[0]["sha"],
        source=rows[0]["trace"]["source"],
        cases=len(records),
        turns=len(rows),
        reviewed=len(labels),
        delivered=sum(r["reply"] is not None for r in rows),
        statuses=Counter(r["trace"]["status"] for r in rows),
        measured_turns=len(elapsed),
        p50_ms=elapsed[ceil(0.50 * len(elapsed)) - 1] if elapsed else None,
        p95_ms=elapsed[ceil(0.95 * len(elapsed)) - 1] if elapsed else None,
        stages=len(stages),
        calls=sum(bool(s["attempted"]) for s in stages),
        continuations=sum(bool(r["trace"].get("continuation")) for r in rows),
        corrections=sum(
            bool(r["trace"].get("correction")) and not r["trace"].get("continuation") for r in rows
        ),
        input_tokens=sum(s.get("input_tokens") or 0 for s in stages),
        output_tokens=sum(s.get("output_tokens") or 0 for s in stages),
        reserved_microbrl=sum(r["reserved"] for r in rows),
        cost_microbrl=cost,
        votes=verdicts,
        technical=None,
    )
    if len(labels) == len(records):
        eligible = [label for label in labels if label["eligible"]]
        count = sum(label["resolved"] for label in eligible)
        report["technical"] = dict(
            eligible=len(eligible),
            resolved=count,
            handoffs=Counter(label["handoff"] for label in labels if label["handoff"] != "none"),
            **{n: sum(label[n] for label in labels) for n in counts},
            cost_per_resolved_microbrl=cost / count if count and cost is not None else None,
        )
    return report


def build(base, candidate, out, ratings=None):
    records = dict(base=collect(base), candidate=collect(candidate))
    labels = json.loads(ratings.read_text()) if ratings is not None else blank(records)
    stats = {side: summary(rec, labels[side]) for side, rec in records.items()}
    cases = list(dict.fromkeys(k for rec in records.values() for k in rec))
    if stats["base"]["source"] != stats["candidate"]["source"]:
        raise ValueError("Não misture simulação e captura real em uma comparação.")
    source = stats["base"]["source"]
    if source not in ("simulation", "real"):
        raise ValueError("Origem de captura desconhecida.")
    trial = secrets.token_hex(10)
    key = []
    gallery = []
    sides = [0, 1] * (len(cases) // 2)
    if len(cases) % 2:
        sides.append(secrets.randbelow(2))
    secrets.SystemRandom().shuffle(sides)
    for k, other in zip(cases, sides, strict=True):
        pair = []
        # A missing reply, including a veto or incident, remains visible.
        for rec in records.values():
            pair.append([[r["question"], r["reply"]] for r in rec.get(k, [])])
        if other:
            pair.reverse()
        key.append(dict(case=k, candidate="A" if other else "B"))
        gallery.append(pair)
    data = dict(trial=trial, real=source == "real", cases=gallery)
    payload = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c")
    html = Path(__file__).with_suffix(".html").read_text().replace("__CAPTURES__", payload)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (out / "galeria.html").write_text(html)
    for name, value in [
        ("chave", dict(trial=trial, pairs=key)),
        ("avaliacao", labels),
        ("metricas", stats),
    ]:
        (out / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    return stats


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", nargs="+", type=Path, required=True)
    parser.add_argument("--candidate", nargs="+", type=Path, required=True)
    parser.add_argument("--ratings", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    stats = build(**vars(parser.parse_args()))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
