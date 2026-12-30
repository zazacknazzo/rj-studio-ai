"""Only referenced catalog calculations enter the private card. No reply rewriting."""

import pytest
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, data, run, service, vote

from rj_studio_ai.livia_pg import dialogue, free_quotes

pytestmark = pytest.mark.usefixtures("protocol")
protocol = free_protocol
FACTS = {
    "service:luzes": service("luzes", "Luzes", 38000),
    "service:s81": service("s81", "Manicure", 4000),
}
PAIR = ["luzes", "s81"]
TOTAL = "1xluzes+1xs81=42000"
HAIR = "1xluzes=38000"
NAILS = "1xs81=4000"
TEXT = "As luzes ficam R$ 380,00 e a manicure, R$ 40,00 — R$ 420,00 no total."
QUOTES = [
    dict(ref=HAIR, excerpt="R$ 380,00"),
    dict(ref=NAILS, excerpt="R$ 40,00"),
    dict(ref=TOTAL, excerpt="R$ 420,00"),
]


def combo(quoted, quotes, **changes):
    return run(
        PLAN | dict(groups=[PAIR], quote_subject="self"),
        vote("customer"),
        facts=FACTS,
        message="E quanto sai esse combo?",
        repair=answer(TEXT) | dict(quoted=quoted),
        again=OK | dict(quotes=quotes, quote_subject="self") | changes,
    )


def test_amounts_belong_to_the_selected_calculation_not_a_second_number():
    refs = [TOTAL, HAIR, NAILS]
    row, calls = combo(refs, QUOTES)
    assert row["final"] == row["original"] == TEXT
    assert row["reply_review"]["quotes"] == QUOTES
    assert [group["total"] for group in row["quote"]] == [38000, 4000, 42000]
    for wire in (calls["correction"], calls["reaudit"]):
        assert [item["ref"] for item in data(wire)["prices"]] == refs
    assert "quoted" not in data(calls["reaudit"])["proposal"]
    spec = calls["reaudit"]["text"]["format"]["schema"]["$defs"]["Quotation"]
    assert spec["required"] == ["ref", "excerpt"]
    assert set(spec["properties"]) == {"ref", "excerpt"}
    assert spec["properties"]["ref"]["enum"] == refs


@pytest.mark.parametrize("change", [dict(ref="absent"), dict(cents=38000), dict(cents=None)])
def test_an_invalid_reference_or_mismatched_legacy_vote_is_still_rejected(change):
    row, _ = combo([TOTAL], [QUOTES[-1] | change])
    assert row["status"] == "review" and row["validation"] == "quote_mismatch"
    assert row["final"] is None and not row.get("quote")


def test_attribution_needs_independent_witnesses_and_a_visible_excerpt():
    row, _ = combo([TOTAL], QUOTES)
    assert [group["total"] for group in row["quote"]] == [42000]
    row, _ = combo([TOTAL], [dict(ref=TOTAL, excerpt="não consta")])
    assert row["final"] == TEXT and not row.get("quote")
    row, _ = combo([TOTAL], QUOTES, approved=False, issue="veto")
    assert row["final"] is None and not row.get("quote")


@pytest.mark.parametrize(
    "change",
    [
        dict(visit="owner"),
        dict(historical_reference="older"),
        dict(minimum=True),
        dict(max_cents=49000),
        dict(total_cents=41000),
    ],
)
def test_scoped_or_inexact_groups_do_not_create_standalone_offers(change):
    (price,) = dialogue.calculate([PAIR], FACTS)
    assert len(free_quotes.estimates([price | change], FACTS)) == 1


def test_units_are_public_fixed_and_not_duplicated():
    prices = dialogue.calculate([PAIR, ["s81"]], FACTS)
    assert list(free_quotes.estimates(prices, FACTS)) == [TOTAL, NAILS, HAIR]
    for change in (
        dict(personal=True),
        dict(status="inactive"),
        dict(price=dict(kind="minimum", cents=38000)),
        dict(price=dict(kind="fixed", cents=37000)),
        dict(availability="consult"),
    ):
        facts = FACTS | {"service:luzes": FACTS["service:luzes"] | change}
        assert list(free_quotes.estimates(prices, facts)) == [TOTAL, NAILS]
    multiple = dialogue.calculate([PAIR + ["s81"]], FACTS)
    assert len(free_quotes.estimates(multiple, FACTS)) == 1


@pytest.mark.parametrize(
    "text,excerpt",
    [
        ("Tenho manicure às 9h15", "manicure"),
        ("Tem pedicure dia 13/01", "pedicure"),
        ("Para corte feminino às 14h30", "Para corte feminino"),
        ("Posso mover os dois serviços", "os dois serviços"),
        ("Manicure por quarenta reais", "quarenta reais"),
        ("O código é 40.", "40"),
        ("São 40 minutos.", "40 minutos"),
        ("Chegue às 10:40", "10:40"),
        ("Dia 04/04/2040", "40"),
        ("Na 40ª posição", "40ª"),
        ("Custa R$ 400,00", "R$ 40"),
        ("Custa R$ 40,01", "R$ 40"),
        ("Custa R$ 40,001", "R$ 40,00"),
        ("Custa R$ 40.000", "R$ 40"),
        ("Custa R$ 40,00", "40"),
        ("Custa R$ 40,00", "R$ 40"),
        ("Custa R$ 40,00", "R$ 41,00"),
        ("Custa 140 reais", "40 reais"),
        ("Custa 1,40 reais", "40 reais"),
        ("Custa R$ 380,00", "R$ 380,00"),
    ],
)
def test_unproven_amount_never_changes_the_message_or_advances_the_card(text, excerpt):
    row, _ = run(
        PLAN | dict(groups=[PAIR], quote_subject="self"),
        vote("customer"),
        facts=FACTS,
        repair=answer(text) | dict(quoted=[NAILS]),
        again=OK | dict(quotes=[dict(ref=NAILS, excerpt=excerpt)], quote_subject="self"),
    )
    assert row["final"] == row["original"] == text
    assert row["status"] == "approved" and not row.get("quote")


@pytest.mark.parametrize(
    "cents,excerpt",
    [
        (4000, "R$ 40"),
        (4000, "R$40,00"),
        (4000, "40 reais"),
        (4000, "A manicure custa R$ 40,00."),
        (100, "1 real"),
        (4015, "R$ 40,15"),
        (123459, "R$ 1.234,59"),
        (123459, "R$ 1234,59"),
        (123459, "R$\u00a01.234,59"),
    ],
)
def test_exact_numeric_currency_receipt(cents, excerpt):
    from rj_studio_ai.livia_pg.free_reply import Quotation

    message = f"  {excerpt} 😊"
    quote = Quotation(ref="price", excerpt=excerpt)
    assert free_quotes.witnessed(message, quote, dict(total_cents=cents))
    assert not free_quotes.witnessed(message, quote, dict(total_cents=cents + 1))


def test_total_and_components_are_distinct_witnesses_even_in_one_message():
    row, _ = combo(
        [TOTAL, HAIR, NAILS],
        [
            dict(ref=TOTAL, excerpt="R$ 380,00"),
            dict(ref=HAIR, excerpt="R$ 420,00"),
            dict(ref=NAILS, excerpt="R$ 40,00"),
        ],
    )
    assert row["final"] == TEXT and [item["total"] for item in row["quote"]] == [4000]


def test_total_followed_by_a_breakdown_in_the_same_message():
    from rj_studio_ai.livia_pg.free_reply import Quotation

    text = "O combo fica R$ 420,00: R$ 380,00 pelas luzes e R$ 40,00 pela manicure."
    quote = Quotation(ref=TOTAL, excerpt="O combo fica R$ 420,00")
    assert free_quotes.witnessed(text, quote, dict(total_cents=42000))
