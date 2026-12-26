"""Price differences and personal budgets require distinct, independently bound evidence."""

import pytest
from test_luna_review52 import FACTS, answer, data, reading, run, service, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def compare(value, *, source=None, subject="self", citation=True):
    amounts = f"Você economiza R$ {value} e o design sai por R$ 63."
    source = source if source is not None else [["iris", "verb"]]
    facts = dict(
        FACTS,
        basket_sources=[("2026-12-09 17:05", group) for group in source],
        **{"service:other": service("other", "Corte", 13700)},
    )
    plan = reading(amounts, quote_subject=subject, groups=[["iris"]])
    check = vote(
        "prices",
        "customer",
        claims=[("price", "prices")],
        quoted=[0],
        differences=[dict(position=0, first=1, second=0)] if citation else None,
    )
    return run(
        plan,
        check,
        message="E tirando a coloração, quanto eu poupo?",
        history=[
            dict(role="user", content="Quanto é design e coloração juntos?"),
            dict(role="assistant", content="Juntos ficam R$ 200."),
        ],
        facts=facts,
        repair=answer(amounts),
        again=check,
    )


def test_single_remaining_group_has_an_independent_comparison_without_requoting_removed_item():
    row, calls = compare(137)
    assert list(calls) == ["generation", "audit"]
    assert [p["total_cents"] for p in data(calls["audit"])["prices"]] == [6300, 20000]
    assert "differences" in calls["audit"]["text"]["format"]["schema"]["properties"]
    assert row["status"] == "approved"
    assert [q["total"] for q in row["quote"]] == [6300]
    assert row["reading"]["groups"] == [["iris"]]


@pytest.mark.parametrize(
    "value,options",
    [
        (136, {}),
        (137, {"source": []}),
        (137, {"source": [["verb"]]}),
        (137, {"source": [["iris", "verb"], ["iris", "other"]]}),
        (137, {"subject": "mixed"}),
        (137, {"citation": False}),
    ],
)
def test_difference_proof_cannot_guess_by_amount_or_invent_source(value, options):
    row, _ = compare(value, **options)
    assert not row.get("final") and not row.get("quote")


def test_a_bound_commercial_price_needs_no_personal_budget_to_justify_it():
    check = vote(
        "prices",
        claims=[("price", "prices")],
        budget=dict(reference="h0", limit_cents=20000, roles=["price"]),
    )
    row, _ = run(reading("Os dois saem por R$ 200.", groups=[["iris", "verb"]]), check)
    assert row["status"] == "approved"
    assert [q["total"] for q in row["quote"]] == [20000]
    assert row["audit"]["budget"]["reference"] == "h0"


@pytest.mark.parametrize(
    "proposal,roles,personal,basis,unverified",
    [
        ("Sai por R$ 199.", ["price"], False, None, False),
        ("O preço é R$ 200.", ["price"], True, None, False),
        ("R$ 200, sobram R$ 1.", ["price", "balance"], False, None, False),
        ("R$ 200.", ["price"], False, [0], False),
        ("R$ 200.", ["price"], False, None, True),
        ("R$ 200.", ["price", "price"], False, None, False),
    ],
)
def test_spurious_limit_cannot_supply_a_price_or_a_personal_claim(
    proposal, roles, personal, basis, unverified
):
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    claims = [("price", "prices")]
    if personal:
        claims.append(("customer_amount", "customer"))
    check = vote(
        "prices",
        claims=claims,
        unverified_money=unverified,
        budget=dict(reference="customer", limit_cents=20100, roles=roles, basis=basis),
    )
    evidence = dict(customer="Qual o total?", calculations=prices)
    assert dialogue.price_error(proposal, prices, {"prices"}, check, evidence)


@pytest.mark.parametrize(
    "change",
    [
        {"status": "inactive"},
        {"availability": "consult"},
        {"personal": True},
        {"price": {"kind": "minimum", "cents": 13700}},
        {"price": {"kind": "range", "cents": 13700, "max_cents": 16000}},
    ],
)
def test_nonfixed_or_private_reference_is_never_promoted_to_a_comparison(change):
    context = dict(FACTS, baskets={"@0": ["verb", "iris"]})
    context["service:verb"] = FACTS["service:verb"] | change
    plan = dialogue.Reading.model_validate(
        reading("Você poupa R$ 137.", groups=[["iris"]], quote_subject="self")
    )
    prices, _ = dialogue.calculations(plan, context)
    assert prices == dialogue.calculate([["iris"]], context)


def test_a_comparison_counts_repeated_units_even_when_the_remaining_price_is_unchanged():
    context = dict(FACTS, baskets={"@0": ["iris", "verb", "verb"]})
    plan = dialogue.Reading.model_validate(
        reading("A diferença é R$ 274.", groups=[["iris"]], quote_subject="self")
    )
    prices, _ = dialogue.calculations(plan, context)
    assert [p["total_cents"] for p in prices] == [6300, 33700]
    plan.groups = [["iris", "iris"]]
    prices, _ = dialogue.calculations(plan, context)
    assert len(prices) == 1


def test_a_false_limit_cannot_validate_a_price_only_claim_without_its_calculation():
    quote = dialogue.calculate([["verb"]], FACTS)
    check = vote(
        "prices",
        claims=[("price", "prices")],
        budget=dict(reference="customer", limit_cents=13700, roles=["price"]),
    )
    evidence = dict(customer="Qual o total?", calculations=dialogue.calculate([["iris"]], FACTS))
    assert dialogue.price_error("Custa R$ 137.", quote, {"prices"}, check, evidence)
