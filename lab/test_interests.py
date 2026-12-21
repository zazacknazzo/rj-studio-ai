import json
from pathlib import Path

import pytest
from interests import project
from turn_context import DAY


def view(*parts):
    return project([(str(i), i, text) for i, text in enumerate(parts)], 100)


CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "docs/evals/livia35/v51/memory45.json").read_text()
)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_independent_microdialogues(case):
    v = view(*case["turns"])
    assert list(v.confirmed) == case["confirmed"]
    assert list(v.optional) == case["optional"]
    assert v.price is case["price"]
    assert list(v.targets) == case["price_targets"]
    assert v.priority == case["priority"]


@pytest.mark.parametrize(
    "parts",
    [
        ("quero fazer luzes e corte, talvez escova",),
        ("eu queria fazer luzes, cortar e quem sabe uma escova",),
        ("quero luzes", "e corte", "se der uma escova"),
        ("quero luzes e corte. Talvez escova também!",),
    ],
)
def test_same_interest_different_forms(parts):
    v = view(*parts)
    assert v.confirmed == ("luzes", "corte") and v.optional == ("escova",)
    assert v.priority == "luzes" and v.price is False and not v.booking


def test_projection_bounds():
    assert not project([("other", 101, "quero escova")], 100).notes
    assert not project([("old", 0, "quero luzes")], 14 * DAY).notes
    assert not view("quero escova", *(["ok"] * 32)).notes
    assert not view("quero corte", "esquece tudo").notes
    assert not view("quero marcar? é só uma dúvida").confirmed
    assert view("quero fazer luzes", "mas tenho progressiva", "fiz há 2 meses").confirmed == (
        "luzes",
    )
