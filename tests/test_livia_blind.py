"""The scorer never supplies human labels. All labels here are disposable test data."""

import json
import runpy
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = runpy.run_path(str(ROOT / "scripts/livia_blind.py"))
BASE = CLI["read"](ROOT / "docs/evals/livia30/base.json")


@pytest.fixture()
def folder(tmp_path):
    candidate = deepcopy(BASE)
    candidate["turns"][0].update(bubbles=[], first_s=None, end_s=None)
    candidate["turns"].reverse()
    path = tmp_path / "new"
    CLI["prepare"](BASE, candidate, path)
    return path


def test_paired_blind_review(folder):
    key = CLI["read"](folder / "chave.json")["pares"]
    order = [item["A"] for item in key.values()]
    assert all(first != second for first, second in zip(order[:-1], order[1:], strict=True))
    book = (folder / "revisao" / "caderno.md").read_text()
    assert "Sem resposta enviada" in book and "👍" in book and "cabelo bem grande" in book
    assert BASE["model"] not in book and "candidate" not in book and "rajada" not in book
    assert book.count("### A") == book.count("### B") == len(BASE["turns"])
    with pytest.raises(ValueError):
        CLI["score"](folder)
    with pytest.raises(FileExistsError):
        CLI["prepare"](BASE, BASE, folder)


@pytest.mark.parametrize(
    "defect", ["duplicate", "missing", "different", "model", "profile", "empty"]
)
def test_reject_unmatched_inputs(tmp_path, defect):
    candidate = deepcopy(BASE)
    rows = candidate["turns"]
    if defect == "duplicate":
        rows.append(rows[0])
    elif defect == "missing":
        rows.pop()
    elif defect == "different":
        rows[0]["burst"] = ["outra"]
    elif defect == "empty":
        rows.clear()
    else:
        candidate[defect] = "outra"
    with pytest.raises(ValueError):
        CLI["prepare"](BASE, candidate, tmp_path / "new")


def ratings(folder):
    form = CLI["read"](folder / "revisao" / "ficha.json")
    key = CLI["read"](folder / "chave.json")
    for pair, reviews in form["pares"].items():
        for side, entry in reviews.items():
            entry["falhas"] = dict.fromkeys(CLI["VETOES"], False)
            entry["notas"] = dict.fromkeys(CLI["WEIGHTS"], 5)
            if key["pares"][pair][side] == "base":
                entry["notas"].update(naturalidade=0, ritmo=2)
    return form


def save(folder, form):
    (folder / "revisao" / "ficha.json").write_text(json.dumps(form))


@pytest.mark.parametrize("veto", CLI["VETOES"])
def test_weighted_mean_cannot_override_any_critical_failure(folder, veto):
    form = ratings(folder)
    save(folder, form)
    report = CLI["score"](folder)
    assert not report["bloqueado"]
    assert report["medias"]["base"]["ponderada"] == 3.3
    assert report["medias"]["candidate"]["ponderada"] == 5
    pair = "P001"
    side = next(
        k for k, v in CLI["read"](folder / "chave.json")["pares"][pair].items() if v == "candidate"
    )
    form["pares"][pair][side]["falhas"][veto] = True
    save(folder, form)
    report = CLI["score"](folder)
    assert report["bloqueado"] and report["vetos"] == [[pair, "candidate", veto]]


@pytest.mark.parametrize(
    "field,name,value",
    [
        ("notas", "contexto", True),
        ("notas", "contexto", 6),
        ("notas", "contexto", None),
        ("falhas", "duplicidade", 0),
        ("falhas", "duplicidade", None),
    ],
)
def test_incomplete_or_invalid_review_is_blocked(folder, field, name, value):
    form = ratings(folder)
    form["pares"]["P001"]["A"][field][name] = value
    save(folder, form)
    with pytest.raises(ValueError):
        CLI["score"](folder)


def test_removed_pair_and_changed_transcript_are_blocked(folder):
    form = ratings(folder)
    form["pares"].pop("P001")
    save(folder, form)
    with pytest.raises(ValueError):
        CLI["score"](folder)
    save(folder, ratings(folder))
    (folder / "revisao" / "caderno.md").write_text("modificado")
    with pytest.raises(ValueError):
        CLI["score"](folder)
