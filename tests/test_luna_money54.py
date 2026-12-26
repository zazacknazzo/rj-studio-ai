"""D33: simulated author and permissive reviewer. No network access."""

import pytest
from test_luna_review52 import FACTS, answer, data, reading, run, vote

from rj_studio_ai.livia_pg.money import currency_amounts, source_amounts


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "text",
    [
        "O design sai por R$ 63 milhões.",
        "O design sai por R$ 63 e 120 centavos.",
        "O design sai por R$ 63 e 5 mil centavos.",
        "O design sai por R$ 63,00 e 199 centavos.",
    ],
)
def test_incomplete_brl_amount(text):
    approval = vote("prices", claims=[("price", "prices")])
    row, _ = run(
        reading(text, groups=[["iris"]]),
        approval,
        message="Quanto fica o design?",
        repair=answer(text),
        again=approval,
    )
    assert row["final"] is None and not row.get("quote")


@pytest.mark.parametrize(
    "literal",
    [
        "63 milhões de reais",
        "63 bilhões",
        "R$ 63,00 milhões",
        "R$ 63 e 001 centavos",
        "63 reais e 2,5 centavos",
        "R$ 63 e 1.200 centavos",
        "63 centavos",
        "63,50 centavos",
        "R$ 63 centavos",
        "63 milhões",
        "R$ 63,00 e cinco centavos",
        "R$ 63 e cento e vinte centavos",
    ],
)
def test_partial_source_does_not_bind_a_budget(literal):
    assert 6300 not in source_amounts(literal)
    text = "Seu limite é R$ 63."
    approval = vote(
        "customer",
        claims=[("customer_amount", "customer")],
        budget=dict(reference="customer", limit_cents=6300, roles=["limit"]),
    )
    row, _ = run(
        reading(text),
        approval,
        message=literal,
        repair=answer(text),
        again=approval,
    )
    assert row["final"] is None and not row.get("quote")


@pytest.mark.parametrize(
    ("literal", "cents"),
    [
        ("R$ 63", 6300),
        ("R$ 63,01", 6301),
        ("63 reais e 5 centavos", 6305),
        ("R$ 63 e 05 centavos", 6305),
        ("Sessenta e três reais e um centavo", 6301),
        ("Sessenta e três mil reais", 6300000),
        ("R$ 63.000,00", 6300000),
        ("63 centavos", 63),
        ("Um centavo", 1),
    ],
)
def test_explicit_amount_from_calculation_survives_verification(literal, cents):
    assert currency_amounts(literal) == [cents]
    assert source_amounts(literal) == {cents}
    item = dict(FACTS["service:iris"], price=dict(kind="fixed", cents=cents))
    text = f"O design sai por {literal}."
    row, calls = run(
        reading(text, groups=[["iris"]]),
        vote("prices", claims=[("price", "prices")]),
        facts={"service:iris": item},
        message="E o design?",
    )
    assert list(calls) == ["generation", "audit"]
    assert row["final"] == text and row["quote"][0]["total"] == cents


def test_separate_count_with_scale_does_not_invalidate_a_price():
    assert currency_amounts("Há 63 milhões de tons. O serviço custa R$ 70.") == [7000]
    assert source_amounts("Há 63 milhões de tons. Posso pagar 70.") == {7000}


def test_unsafe_unit_can_be_repaired_once_without_changing_the_service():
    check = vote("prices", claims=[("price", "prices")])
    fixed = "O design sai por R$ 63."
    row, calls = run(
        reading("O design sai por 63 centavos.", groups=[["iris"]]),
        check,
        message="E o design?",
        repair=answer(fixed),
        again=check,
    )
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert data(calls["audit"])["prices"] == data(calls["reaudit"])["prices"]
    assert row["final"] == fixed and row["quote"][0]["total"] == 6300
