"""Read-only #36 analytics. Only anonymous aggregates belong in Git."""

import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parents[2]
METRICS = (
    "input_tokens",
    "cached_input_tokens",
    "cache_write_tokens",
    "output_tokens",
    "reasoning_tokens",
)
GROUPS = (
    "first",
    "dev",
    "adaptive",
    "final",
    "release",
    "rc",
    "ready",
    "check",
    "short",
    "bound",
    "full",
    "render",
)


def read():
    path = BASE / "private/study36/lab.sqlite"
    data = {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for r in db.execute("""select c.name,t.version,t.body,t.answer,t.trace,t.metric,
                  t.issue,t.ms,t.cost,t.calls from turns t join chats c on t.chat=c.id
                  order by t.rowid"""):
            name = r["name"]
            if not re.fullmatch(
                r"(?:first|dev|adaptive|final|release|rc|ready|check|short|bound|full|render)-[A-F]-(?:P\d+|[HM]\d+)",
                name,
            ):
                raise ValueError("unreviewed dataset")
            row = dict(r)
            del row["name"]
            for k in ("trace", "metric"):
                row[k] = json.loads(row[k] or "{}")
            row["trace"].pop("source", None)
            row["trace"].pop("sources", None)
            data.setdefault(name, []).append(row)
    return data


def summarize(data):
    turns = [t for chat in data.values() for t in chat if t["version"] != "Contexto"]
    calls = [t for t in turns if t["calls"]]
    times = sorted(t["ms"] for t in calls if t["ms"] is not None)
    cost = sum(t["cost"] for t in turns)
    n = len(calls)
    if not all(t["calls"] == 1 for t in calls):
        raise ValueError("duplicate")
    return dict(
        sessions=len(data),
        turns=len(turns),
        calls=n,
        skipped=len(turns) - n,
        response_count=sum(bool(t["answer"]) for t in turns),
        incomplete=sum(not t["trace"].get("settled") for t in calls),
        provider_errors=sum(t["metric"].get("outcome") != "success" for t in calls),
        interruptions=dict(Counter(t["issue"] for t in turns if t["issue"])),
        vetoes=dict(
            Counter(
                t["trace"].get("veto") or t["trace"].get("guard")
                for t in turns
                if t["trace"].get("veto") or t["trace"].get("guard")
            )
        ),
        policy_replaced=sum(bool(t["trace"].get("policy_replaced")) for t in turns),
        cost_microbrl=cost,
        mean_microbrl=round(cost / n, 2) if n else 0,
        mean_session_microbrl=round(cost / len(data), 2) if data else 0,
        median_ms=median(times) if times else None,
        p95_ms=times[math.ceil(len(times) * 0.95) - 1] if times else None,
        **{k: sum(t["metric"].get(k) or 0 for t in calls) for k in METRICS},
    )


def aggregate(data):
    groups = {}
    for kind in GROUPS:
        for arm in "ABCDEF":
            label = kind + "-" + arm
            subset = {k: v for k, v in data.items() if k.startswith(label + "-")}
            if subset:
                groups[label] = summarize(subset)
    series = {}
    for case in "PMH":
        series[case] = summarize({k: v for k, v in data.items() if k.startswith("full-F-" + case)})
    return dict(
        total=summarize(data),
        groups=groups,
        delivery=series,
        dialogues={k: summarize({k: v}) for k, v in data.items() if "-P" not in k},
    )


if __name__ == "__main__":
    print(json.dumps(aggregate(read()), ensure_ascii=False, indent=2))
