"""Share exact display values with both models, independent of how they phrase a quote."""

import json
from copy import deepcopy

import pytest

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg.money import currency_amounts


@pytest.mark.parametrize(
    "name,model", [("answer52", dialogue.Answer), ("audit52", dialogue.Verdict)]
)
def test_brl_is_a_projection_not_a_new_source_of_prices(name, model):
    groups = [
        dict(total_cents=n, parts=[], minimum=i == 1) for i, n in enumerate((17750, 121360, 0))
    ]
    facts = dict(prices=groups, phase="reply")
    before = deepcopy(facts)
    wire = dialogue.wire(name, model, "", facts)
    payload = json.loads(wire["input"][0]["content"])
    assert facts == before and payload["prices"] == groups
    assert payload["totals_brl"] == ["R$ 177,50", "R$ 1.213,60", "R$ 0,00"]
    assert all(
        currency_amounts(v) == [g["total_cents"]]
        for g, v in zip(groups, payload["totals_brl"], strict=True)
    )


def test_no_synthetic_total_for_a_partial_calculation():
    wire = dialogue.wire("answer52", dialogue.Answer, "", dict(prices=[dict(parts=[])]))
    assert "totals_brl" not in json.loads(wire["input"][0]["content"])
    assert currency_amounts("R$ 127.000") != [12700]
