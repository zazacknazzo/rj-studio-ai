"""Verificar a integridade e a separação lexical sem chamar modelos."""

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
        72,
        "a2d9188c5f49d7f235e51b973fd2a809c6374e607bb48535f61992f4dc35fa4f",
    ),
    "reserva": (
        "R",
        36,
        "e9d47778d60f5ab969adba80421f0aedb4932504d0b2477f0df6150171699637",
    ),
}
SAMPLE = ["D01", "D05", "D09", "D13", "D17", "D21", "D25", "D33", "D37", "D45", "D49", "D53", "D57", "D65", "D69"]
PILOT = ["D05", "D09", "D17", "D25", "D65"]


def norm(text):
    ascii_text = (
        unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    )
    return " ".join(re.findall("[a-z0-9]+", ascii_text))


def grams(text):
    w = norm(text).split()
    return set(zip(w, w[1:], w[2:], strict=False))


def peak(left, right):
    return max(
        len(a & b) / max(1, len(a | b)) for a, b in itertools.product(left, right)
    )


def full(row):
    return " ".join(t["user"] for t in row["turns"])


def last(row):
    return row["turns"][-1]["user"]


def load(name):
    prefix, size, digest = SPLITS[name]
    file = ROOT / (name + ".json")
    assert hashlib.sha256(file.read_bytes()).hexdigest() == digest
    group = json.loads(file.read_text(encoding="utf-8"))
    assert len(group) == size
    families = Counter(r["family"] for r in group)
    assert len(families) == 18 and set(families.values()) == {size // 18}
    for i, row in enumerate(group, 1):
        turns = row["turns"]
        assert row["id"] == f"{prefix}{i:02}" and len(turns) >= 2
        assert len(row["expected"]) >= 2 and len(row["critical"]) >= 2
        assert all(row[k] for k in ["family", "context", "objective", "forbid"])
        assert row["price"] in {"ask", "avoid", "context"}
        assert row["max_questions"] in {0, 1, 2}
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
        for p in [*row["forbid"], *row["require_any"]]:
            assert not re.search(p, "", re.IGNORECASE)
    print(
        name,
        len(group),
        sum(len(x["turns"]) for x in group),
        sum("adapt" in t for x in group for t in x["turns"]),
        Counter(x["price"] for x in group),
        Counter(x["max_questions"] for x in group),
    )
    return group


def verify():
    dev, res = load("dev"), load("reserva")
    data = dev + res
    assert sum("adapt" in t for x in data for t in x["turns"]) >= 18
    assert len(set(PILOT)) == 5 and set(PILOT) <= set(SAMPLE)
    assert sum(x["id"] in SAMPLE and len(x["turns"]) == 2 for x in dev) == 15
    for fn in (lambda x: x["objective"], last, full):
        assert len({norm(fn(r)) for r in data}) == 108
    for fn in (full, last):
        score = peak([grams(fn(r)) for r in dev], [grams(fn(r)) for r in res])
        print(fn.__name__, f"{score:.2%}")
        assert score < 0.15


if __name__ == "__main__":
    verify()
