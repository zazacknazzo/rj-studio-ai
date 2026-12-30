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


def test_formatted_totals_are_not_an_independent_citation():
    facts = dict(phase="reply", prices=[dict(total_cents=6300, parts=[])])
    schema = dialogue.wire("audit52", dialogue.Verdict, "", facts)["text"]["format"]["schema"]
    for obj in [schema, schema["$defs"]["Claim"]]:
        sources = obj["properties"]["references"]["items"]["enum"]
        assert "prices" in sources and "totals_brl" not in sources


def test_strictness_comes_from_the_customer_even_when_they_follow_up():
    from test_luna_review52 import FACTS, vote

    prices = dialogue.calculate([["iris"]], FACTS)
    facts = dict(
        customer="O design cabe?",
        timeline={"h0": "earlier"},
        h0=dict(role="user", content="Queria gastar menos de R$ 63."),
        calculations=prices,
    )
    phrase = "O design custa R$ 63. Não fica abaixo desse valor."
    review = vote(
        "h0",
        "prices",
        "customer",
        claims=[("price", "prices")],
        budget=dict(roles=["price_over"], reference="h0", limit_cents=6300, ceiling="strict"),
    )
    context = dict(facts, phase="reply", prices=prices, proposal=dict(message=phrase, shown=[]))
    spec = dialogue.wire("audit52", dialogue.Verdict, "", context)["text"]["format"]["schema"]
    assert "ceiling" in spec["$defs"]["Budget"]["required"]

    def error(f):
        return dialogue.price_error(phrase, prices, set(review["references"]), review, f)

    assert not error(facts)
    assert error(facts | dict(customer="Meu teto mudou para R$ 80."))
    assert error(facts | dict(h0=dict(role="assistant", content="R$ 63")))
    assert error(facts | dict(h0=dict(role="user", content="R$ 63 ou R$ 64?")))
    review["budget"]["ceiling"] = "inclusive"
    assert error(facts)


def test_redundant_budget_on_a_simple_price_still_requires_the_exact_quote():
    from test_luna_review52 import FACTS, vote

    prices = dialogue.calculate([["iris"]], FACTS)
    facts = dict(customer="Tenho R$ 120. Qual o valor do design?", calculations=prices)
    review = vote(
        "customer",
        "prices",
        claims=[("price", "prices")],
        budget=dict(roles=["price"], reference="customer", limit_cents=12000, ceiling=None),
    )

    def error(phrase):
        return dialogue.price_error(phrase, prices, set(review["references"]), review, facts)

    assert not error("O design fica R$ 63.")
    assert error("O design fica R$ 120.")
    assert error("O design fica R$ 63,01.")
    review["budget"]["limit_cents"] = 11999
    assert error("O design fica R$ 63.")
