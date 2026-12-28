"""A customer's ceiling, a quoted alternative and a remaining amount have distinct proofs."""

import pytest
from test_luna_review52 import FACTS, data, reading, run, service, vote

from rj_studio_ai.livia_pg import dialogue

PRIOR = FACTS | {"basket_sources": [("2026-12-09 17:06", ["iris", "verb", "iris"])]}


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def review(roles, basis=None, *, limit=21500, quoted=None):
    return vote(
        "customer",
        "prices",
        claims=[("price", "prices"), ("customer_amount", "customer")],
        quoted=[0] if quoted is None else quoted,
        budget=dict(reference="customer", limit_cents=limit, roles=roles, basis=basis),
    )


@pytest.mark.parametrize(
    "proposal,ballot",
    [
        ("Para ficar dentro do que pensou, design e coloração saem por R$ 200.", review(["price"])),
        ("Com R$ 215 dá para fazer os dois por R$ 200.", review(["limit", "price_within"], [0])),
        ("Os dois ficam R$ 200. Sobram R$ 15.", review(["price", "balance"], [0])),
    ],
)
def test_only_the_quoted_alternative_is_saved_without_rewriting_the_answer(proposal, ballot):
    row, calls = run(
        reading(proposal, groups=[["iris", "verb"]], quote_subject="self"),
        ballot,
        facts=PRIOR,
        history=[
            dict(role="user", content="Quanto saem dois designs e a coloração?"),
            dict(role="assistant", content="Os três ficam R$ 263."),
        ],
        message="Ficou caro. Só tenho 215. E se tirar um design?",
    )
    assert list(calls) == ["generation", "audit"]
    assert [g["total_cents"] for g in data(calls["audit"])["prices"]] == [20000, 26300]
    assert row["final"] == proposal and not row["events"] and not row["shown"]
    assert [q["total"] for q in row["quote"]] == [20000]
    assert row["audit"]["budget"] == ballot["budget"]


@pytest.mark.parametrize(
    "limit,role,proposal",
    [
        (200, "price_within", "Com os dois dá certinho, R$ 200."),
        (190, "price_over", "Os dois passam um pouco, ficam R$ 200."),
    ],
)
def test_a_duplicate_index_can_only_point_to_the_alternative_actually_quoted(limit, role, proposal):
    ballot = review([role], basis=[1], limit=limit * 100, quoted=[1])
    row, _ = run(
        reading(proposal, groups=[["iris"], ["iris", "verb"]], quote_subject="self"),
        ballot,
        message=f"Queria gastar até R$ {limit}. Dá para fazer os dois?",
    )
    assert row["final"] == proposal
    assert [q["total"] for q in row["quote"]] == [20000]


@pytest.mark.parametrize("ballot", [review(["price"]), review(["price_within"], [0])])
def test_a_price_comparison_never_borrows_the_ceiling_from_a_different_turn(ballot):
    options = dialogue.calculate([["iris", "verb"], ["iris"]], FACTS)
    evidence = dict(
        customer="Agora só até 180.",
        h0=dict(role="user", content="Antes eu tinha 215."),
        calculations=options,
    )
    assert dialogue.price_error("R$ 200", options[:1], {"customer", "prices"}, ballot, evidence)


@pytest.mark.parametrize(
    "role,basis", [("price", None), ("price_within", [0]), ("price_within", None)]
)
@pytest.mark.parametrize(
    "source,message,eligible",
    [
        ("h0", "E tirando um design?", True),
        ("h0", "Ainda tenho R$ 215. E tirando um design?", True),
        ("h0", "Agora só tenho R$ 180.", False),
        ("h0", "Agora só 180.", False),
        ("customer", "Antes tinha R$ 215, agora só R$ 180.", False),
        ("customer", "Tinha 215, agora tenho 180.", False),
    ],
)
def test_a_quoted_reduction_needs_one_current_and_unambiguous_ceiling(
    role, basis, source, message, eligible
):
    proposal = "Cabe sim, os dois ficam R$ 200."
    ballot = review([role], basis)
    ballot["references"].append("h0")
    ballot["budget"]["reference"] = source
    ballot["claims"][1]["references"] = [source]
    row, _ = run(
        reading(proposal, groups=[["iris", "verb"]], quote_subject="self", refs=["customer", "h0"]),
        ballot,
        facts=PRIOR,
        history=[
            dict(role="user", content="Quero gastar até R$ 215."),
            dict(role="assistant", content="Com os dois designs são R$ 263."),
        ],
        message=message,
        repair=dict(message=proposal, shown=[]),
        again=ballot,
    )
    assert bool(row.get("final")) is eligible
    assert bool(row.get("quote")) is eligible


def test_an_intervening_user_correction_supersedes_the_cited_history_even_after_a_followup():
    options = dialogue.calculate([["iris", "verb"], ["iris"]], FACTS)
    evidence = dict(
        h9=dict(role="user", content="Meu limite é de R$ 215."),
        h10=dict(role="user", content="Na verdade só tenho R$ 180."),
        h11=dict(role="assistant", content="Podemos tirar o design."),
        customer="E agora?",
        calculations=options,
    )
    ballot = review(["price_within"], [0])
    ballot["budget"]["reference"] = "h9"
    ballot["claims"][1]["references"] = ["h9"]
    assert dialogue.price_error("R$ 200", options[:1], {"h9", "prices"}, ballot, evidence)
    claim = vote("h9", claims=[("customer_amount", "h9")])
    assert dialogue.price_error("Seu teto é R$ 215.", [], {"h9"}, claim, evidence)


@pytest.mark.parametrize(
    "proposal",
    ["Seu orçamento é R$ 200.", "Ultrapassa seu orçamento, fica R$ 200."],
)
def test_an_unrelated_calculation_is_not_evidence_for_an_implicit_comparison(proposal):
    options = dialogue.calculate([["iris", "verb"], ["iris"]], FACTS)
    ctx = dict(customer="Até R$ 215.", calculations=options)
    assert dialogue.price_error(
        proposal, options[:1], {"customer", "prices"}, review(["price"]), ctx
    )


@pytest.mark.parametrize(
    "proposal,ballot",
    [
        ("R$ 199,99", review(["price"])),
        ("R$ 215", review(["price"])),
        ("R$ 200", review(["price"], limit=21501)),
        ("R$ 200", review(["price"], quoted=[1])),
        ("R$ 200", review(["price"], quoted=[])),
        ("R$ 200", review(["price"], [0])),
        ("R$ 200", review(["price"], limit=20000)),
        ("R$ 200", review(["price"], limit=18000)),
        ("R$ 200", review(["price"]) | dict(unverified_money=True)),
        ("R$ 200", review(["price"]) | dict(claims=review(["price"])["claims"][1:])),
        ("R$ 200", review(["price"]) | dict(quoted=None)),
        ("R$ 200", review(["price_within"], [1])),
        ("R$ 200", review(["price_within"], [0, 0])),
        ("R$ 200", review(["price_within"], [-1])),
        ("R$ 200", review(["price_over"], [0])),
        ("R$ 215 e R$ 200,01", review(["limit", "price_within"], [0])),
        ("R$ 214 e R$ 200", review(["limit", "price_within"], [0])),
        ("R$ 200 e R$ 14,99", review(["price", "balance"], [0])),
        ("R$ 200 e R$ 15", review(["price", "shortfall"], [0])),
        ("R$ 200 e R$ 15", review(["price", "balance"], [0, 0])),
    ],
)
def test_a_ceiling_or_duplicate_annotation_never_supplies_missing_evidence(proposal, ballot):
    # The hidden option costs exactly the same; an index still selects a specific basket.
    facts = FACTS | {"service:other": service("other", "Penteado", 20000)}
    options = dialogue.calculate([["iris", "verb"], ["other"]], facts)
    limit = ballot["budget"]["limit_cents"]
    evidence = dict(customer=f"Tenho {limit // 100} reais.", calculations=options)
    assert dialogue.price_error(proposal, options[:1], {"customer", "prices"}, ballot, evidence)


@pytest.mark.parametrize("change", [dict(minimum=True), dict(max_cents=25000)])
@pytest.mark.parametrize("ballot", [review(["price"]), review(["price_within"], [0])])
def test_implicit_ceiling_cannot_use_a_floor_or_range(change, ballot):
    computed = dialogue.calculate([["iris", "verb"]], FACTS)
    computed[0].update(change)
    evidence = dict(customer="Até 215.", calculations=computed)
    assert dialogue.price_error("R$ 200", computed, {"customer", "prices"}, ballot, evidence)


def test_fixed_unit_cited_directly_is_independent_of_a_redundant_budget_envelope():
    proposal = "O design custa R$ 63."
    ballot = vote(
        "service:iris",
        claims=[("price", "service:iris")],
        budget=dict(reference="customer", limit_cents=0, roles=["price"]),
    )
    row, calls = run(reading(proposal), ballot, message="Vocês fazem design?")
    assert list(calls) == ["generation", "audit"]
    assert row["final"] == proposal and [q["total"] for q in row["quote"]] == [6300]


@pytest.mark.parametrize("source", ["customer", "h0"])
@pytest.mark.parametrize("key", ["service:iris", "prices"])
def test_redundant_budget_cannot_turn_a_customer_ceiling_into_a_catalog_price(source, key):
    ballot = vote(
        key,
        claims=[("price", key)],
        budget=dict(reference="customer", limit_cents=0, roles=["price"]),
    )
    options = dialogue.calculate([["iris"]], FACTS)
    evidence = dict(FACTS, calculations=options if key == "prices" else [])
    if source == "customer":
        evidence["customer"] = "Meu teto é R$ 60."
    else:
        evidence.update(customer="Ainda cabe?", h0=dict(role="user", content="Só tenho R$ 60."))
    assert dialogue.price_error("Seu teto é R$ 63.", options, {key}, ballot, evidence)


@pytest.mark.parametrize(
    "change",
    [
        dict(status="inactive"),
        dict(availability="consult"),
        dict(personal=True),
        dict(price=dict(kind="minimum", cents=6300)),
        dict(price=dict(kind="fixed", cents=6301)),
        dict(id="other"),
    ],
)
def test_an_amount_match_cannot_supply_a_fresh_catalog_price(change):
    key = "service:iris"
    ballot = vote(
        key,
        claims=[("price", key)],
        budget=dict(reference="customer", limit_cents=6300, roles=["price"]),
    )
    original = dialogue.calculate([["iris"]], FACTS)
    evidence = {key: FACTS[key] | change, "customer": "Quanto custa?"}
    assert dialogue.price_error("R$ 63", original, {key}, ballot, evidence)
