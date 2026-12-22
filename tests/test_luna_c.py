import json

import pytest

from rj_studio_ai.generation import GenerationFailure, GenerationTimeout
from rj_studio_ai.livia_pg.luna import run_turn


def vote(ok=True, **overrides):
    data = dict(
        company="a",
        version="2",
        approved=ok,
        claims=[]
        if ok
        else [
            dict(
                excerpt="agendado",
                category="agenda",
                status="unsupported",
                references=[],
                reason="Sem operação.",
            )
        ],
    )
    return json.dumps(data | overrides)


def play(*items, current=lambda: True):
    calls = []

    def fake(purpose, wire):
        item = items[len(calls)]
        calls.append((purpose, wire))
        if isinstance(item, Exception):
            raise item
        return item, None

    row = run_turn(
        company="a",
        version="2",
        facts={"abc": 42},
        voice={"strategy": "private"},
        history=[dict(role="assistant", content="antiga")],
        message="oi\ntudo bem?",
        call=fake,
        current=current,
    )
    return row, calls


def test_contract_and_literal():
    prose = "  Que dia??\n 🌼  "
    row, calls = play(prose, vote())
    assert row["final"] == prose == row["original"]
    assert [p for p, w in calls] == ["generation", "audit"]
    writer, reader = [w for p, w in calls]
    assert all(w["store"] is False and w["model"] == "gpt-6-luna" for p, w in calls)
    assert "text" not in writer and reader["text"]["format"]["strict"]
    assert "private" not in str(reader)
    assert writer["input"][-1]["content"] == "oi\ntudo bem?"
    assert json.loads(reader["input"][0]["content"])["proposal"] == prose


@pytest.mark.parametrize("ok", [True, False])
def test_one_repair(ok):
    row, calls = play("agendado", vote(False), "agendado de novo", vote(ok))
    assert len(calls) == 4 and row["final"] == ("agendado de novo" if ok else None)
    assert row["status"] == ("approved" if ok else "review")
    assert "Sem operação" in str(calls[2])
    assert calls[0][1]["instructions"] == calls[2][1]["instructions"]


@pytest.mark.parametrize(
    "raw",
    [
        "{}",
        vote(company="b"),
        vote(version="1"),
        vote(False),
        vote(False, claims=[]),
        vote(rewrite="não"),
        vote(
            claims=[
                dict(
                    excerpt="oi",
                    category="x",
                    status="supported",
                    references=["history:0"],
                    reason="",
                )
            ]
        ),
    ],
)
def test_invalid_contract_never_triggers_repair(raw):
    row, calls = play("oi", raw)
    assert row["status"] == "technical" and row["audit"] is None and len(calls) == 2


@pytest.mark.parametrize("n", range(4))
@pytest.mark.parametrize(
    "exc,status",
    [
        (GenerationTimeout("provider_timeout"), "timeout"),
        (GenerationFailure("provider_request"), "technical"),
        (GenerationFailure("budget"), "budget"),
    ],
)
def test_stop(n, exc, status):
    row, calls = play(*["agendado", vote(False), "oi", vote()][:n], exc)
    assert row["final"] is None and row["status"] == status and len(calls) == n + 1


def test_revision_race():
    seq = iter([True, True, False])
    row, _ = play("oi", vote(), current=lambda: next(seq))
    assert row["status"] == "superseded" and row["final"] is None
