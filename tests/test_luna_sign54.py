"""Signed values must not prove a positive price or budget in the contextual path."""

import pytest
from test_luna_review52 import FACTS, answer, reading, run, vote

from rj_studio_ai.livia_pg.money import currency_amounts, source_amounts


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "literal",
    [
        "-63 reais",
        "−63 reais",
        "-R$ 63",
        "− R$ 63",
        "R$ -63",
        "-sessenta e três reais",
        "−63 centavos",
        "-63 centavos",
        "− 63 reais",
        "-63,00 reais",
        "-63,50 reais",
        "-R$63,50",
        "-BRL 63",
        "R$ 63 e -01 centavo",
        "63,5 reais",
        "R$ 63 e 0,5 centavo",
    ],
)
def test_an_invalid_or_negative_balance_proves_no_positive_limit(literal):
    check = vote(
        "customer",
        claims=[("customer_amount", "customer")],
        budget=dict(reference="customer", limit_cents=6300, roles=["limit"]),
    )
    text = "Seu limite é R$ 63."
    row, _ = run(
        reading(text),
        check,
        message=f"Estou com saldo de {literal}.",
        repair=answer(text),
        again=check,
    )
    assert not row["final"] and not row.get("quote")
    assert not source_amounts(literal)


@pytest.mark.parametrize("text", ["O design sai por -R$ 63.", "O design custa −63 reais."])
def test_a_signed_price_can_be_repaired_without_generating_another_basket(text):
    check = vote("prices", claims=[("price", "prices")])
    fixed = "O design custa R$ 63."
    row, calls = run(
        reading(text, groups=[["iris"]]),
        check,
        message="Quanto custa o design?",
        repair=answer(fixed),
        again=check,
    )
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert row["final"] == fixed and row["quote"][0]["total"] == 6300


@pytest.mark.parametrize(
    "text",
    ["R$ 63-R$ 137", "R$ 63–R$ 137", "R$ 63 - R$ 137", "63 reais - 137 reais", "R$ 63–137 reais"],
)
def test_published_range_can_still_be_quoted(text):
    item = dict(FACTS["service:iris"], price=dict(kind="range", cents=6300, max_cents=13700))
    check = vote("prices", claims=[("price", "prices")])
    reply = f"Design: {text}."
    row, calls = run(
        reading(reply, groups=[["iris"]]),
        check,
        facts={"service:iris": item},
        message="Qual é a faixa?",
    )
    assert len(calls) == 2 and row["final"] == reply
    assert row["quote"][0]["maximum"] == 13700
    assert currency_amounts(text) == [6300, 13700]


@pytest.mark.parametrize(
    "text",
    [
        "Design - R$ 63",
        "Design – R$ 63",
        "Design: R$ 63",
        "- R$ 63 pelo design",
        "Meu saldo é R$ 63,00.",
    ],
)
def test_an_ordinary_separator_does_not_invalidate_a_price(text):
    assert currency_amounts(text) == [6300]
    assert source_amounts(text) == {6300}
