"""No numeric coincidence across explicit monetary units, with scripted Luna votes."""

import pytest
from test_luna_review52 import answer, reading, run, vote

from rj_studio_ai.livia_pg.money import source_amounts


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "literal",
    [
        "63 dólares",
        "63 euros",
        "63 USD",
        "63 GBP",
        "63 US$",
        "63 libras",
        "63 pesos",
        "EUR 63",
        "usd 63",
        "US$ 63",
        "63,00 EUR",
        "R$ 63 USD",
        "63 reais USD",
        "63 €",
        "63 £",
        "63 ¥",
        "¥63",
        "63₩",
        "63 CHF",
        "CAD 63",
        "BRL 63",
        "63 BRL",
        "USD 63 BRL",
    ],
)
def test_only_the_same_unit_can_bind_the_customer_budget(literal):
    text = "Seu limite é R$ 63."
    ballot = vote(
        "customer",
        claims=[("customer_amount", "customer")],
        budget=dict(reference="customer", limit_cents=6300, roles=["limit"]),
    )
    row, _ = run(
        reading(text),
        ballot,
        message="Tenho " + literal + ".",
        repair=answer(text),
        again=ballot,
    )
    assert not row.get("quote")
    assert bool(row["final"]) == (literal in {"BRL 63", "63 BRL"})


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("O outro orçamento foi de 63 dólares. Tenho R$ 80.", {8000}),
        ("Lá era EUR 63. Tenho 80 para o design.", {8000}),
        ("A conversão foi de €63 para R$ 420.", {42000}),
        ("Eu queria usar 63. Tem 80 opções?", {6300, 8000}),
        ("Vou de 63 para 85.", {6300, 8500}),
        ("Meu limite é BRL 63.", {6300}),
        ("Meu limite é 63,05 BRL.", {6305}),
        ("Tenho 63 BRL e ele tem 80 BRL.", {6300, 8000}),
        ("Não entendi 63 BRL oitenta reais.", set()),
        ("São -63 BRL.", set()),
        ("Posso pagar 63 reais.", {6300}),
        ("63 centavos", {63}),
        ("É um presente para o meu irmão. Tenho 63.", {6300}),
        ("USD 63 centavos", set()),
        ("63 dólares e 20 centavos", set()),
        ("USD 63 e 20 centavos", set()),
        ("USD 63 e 20 centavos. Pago R$ 40.", {4000}),
        ("63 dólares e 20 centavos. Tenho R$ 40.", {4000}),
        ("R$ 63 e 20 centavos de dólar", set()),
        ("63 centavos de dólar", set()),
    ],
)
def test_units_do_not_color_other_numbers_in_the_message(source, expected):
    assert source_amounts(source) == expected
