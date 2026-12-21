"""Integridade da coorte sintética. Roda localmente sem modelo ou dependências."""

import hashlib
import itertools
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
SPLITS = {
    "dev": (
        "D",
        70,
        "d996522e2ebbe1faacb085411483ffe5ad06a387c38d064d84407816ed070661",
    ),
    "reserva": (
        "R",
        30,
        "26e05e29922672d103c604dcc159149f9f91945ff1ebb235f44f0642e748111a",
    ),
}


def normalize(text):
    folded = (
        unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    )
    return " ".join(re.findall("[a-z0-9]+", folded))


def grams(text):
    words = normalize(text).split()
    return set(zip(words, words[1:], words[2:], strict=False))


def similarity(left, right):
    a, b = grams(left), grams(right)
    return len(a & b) / max(1, len(a | b))


def full(row):
    return " ".join(t["user"] for t in row["turns"])


def last(row):
    return row["turns"][-1]["user"]


def messages(group):
    return {
        normalize(msg)
        for row in group
        for t in row["turns"]
        for msg in [t["user"], t.get("adapt", {}).get("user", "")]
        if msg
    }


def load(name):
    prefix, size, digest = SPLITS[name]
    file = ROOT / (name + ".json")
    assert hashlib.sha256(file.read_bytes()).hexdigest() == digest
    group = json.loads(file.read_text(encoding="utf-8"))
    assert len(group) == size
    assert set(Counter(r["family"] for r in group).values()) == {5}
    for i, row in enumerate(group, 1):
        turns = row["turns"]
        assert row["id"] == f"{prefix}{i:02}" and len(turns) >= 3
        assert len(row["expected"]) >= 2 and len(row["critical"]) >= 2
        assert all(row[k] for k in ["family", "context", "objective", "forbid"])
        assert all(t["assistant"].strip() for t in turns[:-1])
        assert "assistant" not in turns[-1]
        for t in turns:
            assert t["user"].strip()
            if "adapt" in t:
                assert (
                    t is not turns[0]
                    and t["adapt"]["user"].strip() != t["user"].strip()
                )
                re.compile(t["adapt"]["if_previous_matches"], re.IGNORECASE)
        for pattern in [*row["forbid"], *row["require_any"]]:
            assert not re.search(pattern, "", re.IGNORECASE)
    print(
        name,
        len(group),
        sum(len(x["turns"]) for x in group),
        sum("adapt" in t for x in group for t in x["turns"]),
    )
    return group


def verify():
    dev, reserved = load("dev"), load("reserva")
    assert not {x["family"] for x in dev} & {x["family"] for x in reserved}
    assert not messages(dev) & messages(reserved)
    for fn in (lambda r: r["objective"], last, full):
        assert len({normalize(fn(r)) for r in dev + reserved}) == 100
    for fn in (full, last):
        peak = max(
            similarity(fn(a), fn(b)) for a, b in itertools.product(dev, reserved)
        )
        print(fn.__name__, f"{peak:.2%}")
        assert peak < 0.06


if __name__ == "__main__":
    verify()
