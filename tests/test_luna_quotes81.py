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
