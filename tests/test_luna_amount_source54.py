"""A personal amount and an internal calculation can be numerically identical."""

import pytest
from test_luna_review52 import answer, reading, run, vote


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "budget", [None, dict(reference="customer", limit_cents=6300, roles=["limit"])]
)
@pytest.mark.parametrize("limit", [60, 63])
def test_unquoted_calculation_cannot_become_the_customer_limit(limit, budget):
    text = "Você me contou que tem R$ 63."
    ballot = vote("customer", "prices", claims=[("customer_amount", "customer")], budget=budget)
    row, _ = run(
        reading(text, groups=[["iris"]]),
        ballot,
        message=f"Meu teto para o design é R$ {limit}.",
        repair=answer(text),
        again=ballot,
    )
    assert not row.get("quote")
    if limit != 63:
        assert not row["final"]
    if limit == 63 and budget:
        assert row["final"] == text


@pytest.mark.parametrize("limit", [60, 63])
def test_only_the_proven_commercial_part_is_a_quote(limit):
    text = "Dos seus R$ 63, o design consome R$ 63."
    ballot = vote(
        "customer",
        "prices",
        claims=[("price", "prices"), ("customer_amount", "customer")],
        budget=None,
    )
    row, _ = run(
        reading(text, groups=[["iris"]]),
        ballot,
        message=f"Tenho R$ {limit} para o design.",
        repair=answer(text),
        again=ballot,
    )
    if limit == 63:
        assert row["final"] == text
        assert [q["total"] for q in row["quote"]] == [6300]
    else:
        assert not row.get("quote") and not row["final"]


def test_a_second_internal_calculation_cannot_cover_an_unproved_personal_amount():
    text = "Você tem R$ 63. A coloração sai por R$ 137."
    ballot = vote(
        "customer",
        "prices",
        claims=[("price", "prices"), ("customer_amount", "customer")],
        budget=None,
    )
    row, _ = run(
        reading(text, groups=[["iris"], ["verb"]]),
        ballot,
        message="Tenho R$ 60 para a coloração.",
        repair=answer(text),
        again=ballot,
    )
    assert not row.get("quote") and not row["final"]
