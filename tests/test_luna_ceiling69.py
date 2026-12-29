"""Interpretation belongs to the second reader. Only numbers come from the server."""

import pytest
from test_luna_review52 import FACTS, vote

from rj_studio_ai.livia_pg import dialogue


def check(source, ceiling="strict", role="price_within", cents=20000, **changes):
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    budget = dict(reference="customer", limit_cents=cents, roles=[role], ceiling=ceiling)
    review = vote("customer", "prices", claims=[("price", "prices")], budget=budget) | changes
    return dialogue.price_error(
        "Ficam R$ 200.",
        prices,
        {"prices", "customer"},
        review,
        dict(customer=source, calculations=prices),
    )


def test_exact_ceiling_has_an_explicit_meaning():
    assert not check("Consigo por até duzentos?", "inclusive")
    assert check("Sai por menos de duzentos?")
    assert not check("Queria abaixo de duzentos e dez", cents=21000)
    assert not check("Tenho só 190", "inclusive", "price_over", 19000)
    assert check("Queria abaixo de duzentos e dez", cents=21000, references=["prices"])
    assert check("Dá pra gastar 200?", None)


@pytest.mark.parametrize(
    "source",
    [
        "Só tenho cento e setenta.",
        "Tenho 190 ou 200?",
        "É pra 20/02.",
        "US$ 200",
        "Dura 200 minutos?",
        "É caro?",
        "Quero uma estimativa.",
    ],
)
def test_wrong_ambiguous_absent_or_non_monetary_source_cannot_prove_a_comparison(source):
    assert check(source, "inclusive")
