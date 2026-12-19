"""Regression oracles on shared manual drafts. Never treat the double as an evaluator."""

import json
from pathlib import Path

import pytest

pytest.importorskip("psycopg")
from replay_livia30 import CASES, turn  # noqa: E402

EVIDENCE = Path(__file__).resolve().parents[1] / "docs/evals/livia30"


def rows(filename):
    return json.loads((EVIDENCE / filename).read_text())["turns"]


@pytest.mark.parametrize("case", CASES, ids=[case[0] for case in CASES])
def test_frozen_pairs_run_the_finalizer(case):
    base, candidate = [
        next(r for r in rows(file) if r["id"] == case[0])
        for file in ("base.json", "candidate.json")
    ]
    assert base["burst"] == candidate["burst"] == case[2]
    assert base["prior"] == candidate["prior"] == case[1]
    request, _, result, bubbles, wait, pace = turn(case)
    assert request["store"] is False
    assert bubbles == candidate["bubbles"]
    assert result.handoff == candidate["handoff"] == (case[0] == "risco")
    if case[0] == "reacao":
        assert not bubbles
        return
    assert candidate["first_s"] == wait and candidate["end_s"] == wait + pace
    assert len(set(bubbles)) == len(bubbles)
    assert len(bubbles) == (2 if case[0] in {"rajada", "objecao", "foto"} else 1)
    # Same authored prose, except the trusted handoff and deliberate silence.
    assert " ".join(bubbles) == " ".join(base["bubbles"])
    if case[0] in ("condicao", "rajada"):
        assert "180,00" in bubbles[0] and "avaliação" in bubbles[0]
    if case[0] == "risco":
        assert "confirmado" not in bubbles[0] and "equipe" in bubbles[0]
