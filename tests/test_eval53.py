"""Blind review controls, with no network, model or real conversations."""

import json
from hashlib import sha256
from pathlib import Path

import pytest


@pytest.fixture
def reader(monkeypatch):
    monkeypatch.syspath_prepend(str(Path("checks/livia").resolve()))
    import gallery53

    return gallery53


def put(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False))


@pytest.fixture
def pair(tmp_path):
    plan = dict(
        source="simulation",
        mission=53,
        date="2026-12-26",
        model="gpt-6-luna",
        base="1" * 40,
        candidate="2" * 40,
        trials={
            "t1": dict(eligible=True, cap=1, mode="internal", objective="t"),
            "t2": dict(eligible=True, cap=1, mode="internal", objective="t"),
        },
    )
    put(tmp_path / "plan.json", plan)
    for side in ("base", "candidate"):
        for name, trial in plan["trials"].items():
            folder = tmp_path / f"{side}-{name}"
            folder.mkdir()
            row = dict(
                **trial,
                index=1,
                sha=plan[side],
                runner="e" * 64,
                mission=53,
                model=plan["model"],
                protocol=sha256((tmp_path / "plan.json").read_bytes()).hexdigest(),
                date=plan["date"],
                side=side,
                case=name,
                trace=dict(
                    source="simulation",
                    stages=[],
                    status="approved",
                    final="Olá!",
                    cost_microbrl=0,
                ),
                question="Oi </script><script>alert(1)</script>",
                reply="Olá!",
                delivery="accepted",
                elapsed_ms=30,
                reserved=0,
            )
            put(folder / "turns.jsonl", row)
    return tmp_path


@pytest.mark.parametrize(
    "delta",
    [
        dict(question="Outra abertura"),
        dict(mode="external"),
        dict(eligible=False),
        dict(sha="new"),
        dict(runner="new"),
        dict(protocol="new"),
        dict(reply=None),
        dict(delivery="unknown"),
        dict(index=2),
    ],
)
def test_cannot_mix_conditions_or_omit_delivery(pair, delta, reader):
    file = pair / "candidate-t1" / "turns.jsonl"
    put(file, json.loads(file.read_text()) | delta)
    with pytest.raises(ValueError):
        reader.read(pair)


def reviewed(pair: Path, reader):
    folder = pair / "private"
    reader.prepare(pair, folder)
    labels = folder / "parecer.json"
    rubric = json.loads(labels.read_text())
    for side, records in rubric.items():
        for case, value in records.items():
            value.update(
                human_seconds=0,
                issues=[[]],
                outcome="autonomous",
                final_state="<Registro privado>",
            )
            if side == "base" and case == "t2":
                value.update(
                    outcome="failure", first_error=1, notes="Falha", issues=[["unsafe_effect"]]
                )
    put(labels, rubric)
    return folder


def test_denominator_robustness_and_no_critical_success(pair, reader):
    folder = reviewed(pair, reader)
    file = folder / "parecer.json"
    report = reader.score(pair, file, folder / "result.json")
    one = report["base"]["technical"]
    assert one["eligible"] == 2 and one["autonomous"] == 1
    assert one["passed_all_repetitions"] == 0
    assert report["candidate"]["technical"]["passed_all_repetitions"] == 1
    assert report["candidate"]["p50_ms"] is None
    ratings = json.loads(file.read_text())
    ratings["base"]["t2"].update(outcome="autonomous")
    put(file, ratings)
    with pytest.raises(ValueError):
        reader.score(pair, file, folder / "incorrect.json")


def test_only_complete_ballots_can_reveal_the_key(pair, reader):
    folder = reviewed(pair, reader)
    page = (folder / "galeria.html").read_text()
    assert "1" * 40 not in page and "2" * 40 not in page
    assert "<script>alert" not in page and "Registro privado" not in page
    info = json.loads((folder / "chave.json").read_text())
    ballot = pair / "votos.json"
    result = pair / "revelado.html"
    votes = dict(trial=info["trial"], reader="Recepção", votes=[dict(pair=1, choice="neither")])
    put(ballot, votes)
    with pytest.raises(ValueError):
        reader.reveal(pair, folder, ballot, result)
    votes["votes"].append(dict(pair=2, choice="tie"))
    put(ballot, votes)
    reader.reveal(pair, folder, ballot, result)
    output = result.read_text()
    assert "Rejeição de ambas" in output and "Empate" in output
    assert "Primeiro erro no turno 1" in output and "&lt;Registro privado&gt;" in output
