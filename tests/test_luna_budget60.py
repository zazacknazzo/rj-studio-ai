"""A spoken price can be compared to a ceiling that is not repeated aloud."""

import pytest
from test_luna_review52 import FACTS, data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "customer,ending",
    [
        ("Até 210. Quero a coloração, dá pra incluir o design?", "Qual dia fica bom pra você?"),
        ("Até 210. Quero a coloração, mas ainda tô pensando.", "Pode pensar com calma."),
    ],
)
def test_quote_can_invite_or_leave_space_without_selecting_a_visit(customer, ending):
    reply = f"Os dois cabem, ficam R$ 200. Só a coloração sai por R$ 137. {ending}"
    row, calls = run(
        reading(reply, groups=[["verb", "iris"], ["verb"]], quote_subject="self"),
        vote(
            "customer",
            "prices",
            claims=[("price", "prices"), ("customer_amount", "customer")],
            budget=dict(reference="customer", limit_cents=21000, roles=["price_within", "price"]),
            quoted=[0, 1],
        ),
        message=customer,
        history=[],
        timestamps=[],
    )
    assert list(calls) == ["generation", "audit"]
    assert row["final"] == reply and not row["shown"] and not row["events"]
    assert [item["total"] for item in row["quote"]] == [20000, 13700]
    assert "shown" not in calls["generation"]["text"]["format"]["schema"]["properties"]
    assert data(calls["audit"])["customer"] == customer
    assert dialogue.RECEPTION not in calls["audit"]["instructions"]


def test_one_literal_has_one_role_even_when_discussing_a_budget():
    msg = "Os dois ficam R$ 200, dentro do que você quer gastar."
    check = vote(
        "customer",
        "prices",
        claims=[("price", "prices"), ("customer_amount", "customer")],
        budget=dict(reference="customer", limit_cents=21500, roles=["price_within"]),
    )
    row, calls = run(
        reading(msg, groups=[["iris", "verb"]], quote_subject="self"),
        check,
        message="Dia 18/01 às 10h. Posso gastar até 215 nos dois.",
    )
    assert row["final"] == msg
    assert [q["total"] for q in row["quote"]] == [20000]
    fields = calls["audit"]["text"]["format"]["schema"]["$defs"]["Budget"]["properties"]
    assert fields["roles"]["maxItems"] == fields["roles"]["minItems"] == 1
    assert "price_within" in fields["roles"]["items"]["enum"]


@pytest.mark.parametrize(
    "limit,role,ok",
    [
        (215, "price_within", True),
        (200, "price_within", True),
        (199, "price_within", False),
        (199, "price_over", True),
        (200, "price_over", False),
        (201, "price_over", False),
    ],
)
def test_implicit_comparison_needs_an_exact_total_and_a_customer_source(limit, role, ok):
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    msg = "Dá R$ 200."
    check = vote(
        "customer",
        "prices",
        claims=[("price", "prices"), ("customer_amount", "customer")],
        budget=dict(reference="customer", limit_cents=limit * 100, roles=[role]),
    )
    evidence = dict(customer=f"Queria gastar {limit} nos dois", calculations=prices)

    def valid(proposal=msg, ctx=evidence, proof=check, quoted=prices):
        return dialogue.price_error(proposal, quoted, {"customer", "prices"}, proof, ctx) is None

    assert valid() == ok
    assert not valid(ctx=dict(evidence, customer="Qual fica o valor?"))
    assert not valid("Dá R$ 201.")
    assert not valid(quoted=[dict(prices[0], minimum=True)])
    assert not valid(quoted=[dict(prices[0], max_cents=22000)])
    assert not valid(proof=dict(check, budget=dict(check["budget"], roles=[role, "limit"])))
    assert not valid(proof=dict(check, claims=check["claims"][1:]))
    assert not valid(proof=dict(check, claims=check["claims"][:1]))


def test_itemized_price_can_only_compare_the_actual_total():
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    evidence = dict(customer="até 210", calculations=prices)

    def check(roles):
        review = vote(
            "customer",
            "prices",
            claims=[("price", "prices"), ("customer_amount", "customer")],
            budget=dict(reference="customer", limit_cents=21000, roles=roles),
        )
        return dialogue.price_error(
            "R$ 63 e R$ 137, total R$ 200.", prices, {"customer", "prices"}, review, evidence
        )

    assert check(["price", "price", "price_within"]) is None
    assert check(["price_within", "price", "price"])
