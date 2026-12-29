"""Calendar numerals cannot create, replace or attest a personal ceiling."""

import pytest
from test_luna_review52 import FACTS, vote

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg.money import source_amounts


@pytest.mark.parametrize(
    "text",
    [
        "Tem pra dia 13 de janeiro às 15h?",
        "Dia 31 das 9 às 11.",
        "13 de março de 2027 às 15 h 30.",
        "Vaga em fevereiro de 2027?",
        "13/01/2027 às 15:30.",
        "2027-01-13 às 9h30.",
        "13-01-2027 às 15 horas.",
        "Dia 8 às 16: 45.",
    ],
)
def test_calendar_literals_are_not_budget_sources(text):
    assert source_amounts(text) == set()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Dia 13 às 15h. Tenho 13.", {1300}),
        ("Tenho 15,50 para 13 de janeiro às 15.", {1550}),
        ("Pra 13 de março de 2027. Só consigo cento e cinquenta.", {15000}),
        ("Dia 13. Antes tinha 200, agora 160.", {20000, 16000}),
        ("Dia 13, R$ 13,50.", {1350}),
        ("Por dia 13,50.", {1350}),
        ("Dia 13 de janeiro, 17 reais e 50 centavos.", {1750}),
        ("13 reais no dia 13.", {1300}),
        ("R$ 2.027 em janeiro de 2027.", {202700}),
        ("Meu teto é 2027.", {202700}),
        ("Tenho 13 de saldo e só posso ir dia 12.", {1300}),
        ("Dias úteis, até 15.", {1500}),
        ("Tenho R$ 13,5 para dia 13.", set()),
    ],
)
def test_money_is_preserved_even_when_its_value_matches_a_calendar_number(text, expected):
    assert source_amounts(text) == expected


@pytest.mark.parametrize(
    "total,current,ok",
    [
        ("137", "Dia 13 de janeiro às 15h?", True),
        ("137,01", "Dia 13 de janeiro às 15h?", False),
        ("137", "Dia 13 de janeiro às 15h. Agora só tenho 120.", False),
        ("137", "Dia 13 de janeiro às 15h. Meu teto mudou para R$ 120.", False),
    ],
)
def test_calendar_followup_does_not_supersede_personal_evidence_but_a_new_limit_does(
    total, current, ok
):
    prices = dialogue.calculate([["verb"]], FACTS)
    evidence = dict(
        h0=dict(role="user", content="Posso gastar até R$ 150."),
        customer=current,
        calculations=prices,
    )
    check = vote(
        "h0",
        "prices",
        claims=[("price", "prices"), ("customer_amount", "h0")],
        budget=dict(reference="h0", limit_cents=15000, roles=["price_within"]),
    )
    error = dialogue.price_error(
        f"Cabe, fica R$ {total}.", prices, {"h0", "prices"}, check, evidence
    )
    assert (error is None) == ok


def test_date_with_previous_budget_can_accompany_a_new_price_only_quote():
    prices = dialogue.calculate([["verb"]], FACTS)
    evidence = dict(
        h0=dict(role="user", content="Tenho R$ 150 para gastar."),
        customer="Tem pra dia 13 de janeiro às 15h?",
        calculations=prices,
    )
    check = vote(
        "prices",
        claims=[("price", "prices")],
        budget=dict(reference="customer", limit_cents=15000, roles=["price"]),
    )
    assert dialogue.price_error("R$ 137.", prices, {"prices"}, check, evidence) is None
    assert dialogue.price_error("R$ 150.", prices, {"prices"}, check, evidence)
    assert dialogue.price_error("R$ 13.", prices, {"prices"}, check, evidence)
