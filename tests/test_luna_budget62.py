"""A previous ceiling is neither an offered price nor a comparison in the new quote."""

import pytest
from test_luna_review52 import FACTS, answer, data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


def price_vote(*, personal=False, **changes):
    claims = [("price", "prices")]
    if personal:
        claims.append(("customer_amount", "customer"))
    return vote(
        "prices",
        claims=claims,
        quoted=[0],
        budget=dict(reference="customer", limit_cents=15000, roles=["price"], basis=None) | changes,
    )


@pytest.mark.parametrize("limit", [12000, 15000])
def test_new_composition_can_be_quoted_independently_of_a_prior_ceiling(monkeypatch, limit):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    reply = "Só a coloração fica R$ 137."
    check = price_vote(limit_cents=limit)
    row, calls = run(
        reading(reply, groups=[["verb"]], quote_subject="self"),
        check,
        history=[
            dict(
                role="user",
                content=(
                    "Quinta 14/01/2027 entre 11h e 14h30. "
                    f"Posso gastar até R$ {limit // 100} nos dois."
                ),
            ),
            dict(role="assistant", content="Design e coloração saem por R$ 200."),
        ],
        message="E se eu tirar o design e fizer só a coloração às 13h?",
        facts=FACTS | {"basket_sources": [("2026-12-09 17:06", ["iris", "verb"])]},
        repair=answer(reply),
        again=check,
    )
    assert list(calls) == ["generation", "audit"]
    assert [p["total_cents"] for p in data(calls["audit"])["prices"]] == [13700, 20000]
    assert row["final"] == reply and row["audit"]["budget"] == check["budget"]
    assert [q["total"] for q in row["quote"]] == [13700]


@pytest.mark.parametrize(
    "change",
    [
        dict(proposal="R$ 137,01"),
        dict(proposal="R$ 150"),
        dict(proposal="R$ 200"),
        dict(proposal="R$ 137, sobram R$ 13"),
        dict(ballot=price_vote(limit_cents=14999)),
        dict(ballot=price_vote(basis=[0])),
        dict(ballot=price_vote(roles=["price_within"])),
        dict(ballot=price_vote(roles=["limit"])),
        dict(ballot=price_vote() | dict(quoted=[1])),
        dict(ballot=price_vote() | dict(quoted=None)),
        dict(ballot=price_vote() | dict(claims=[])),
        dict(ballot=price_vote() | dict(unverified_money=True)),
        dict(ballot=price_vote(personal=True)),
        dict(ballot=price_vote(reference="h9")),
        dict(group=dict(minimum=True)),
        dict(group=dict(max_cents=17000)),
        dict(current="Agora só tenho R$ 125."),
        dict(later="Corrigindo, até R$ 123."),
        dict(previous="Tenho R$ 150 ou R$ 180."),
    ],
)
def test_prior_ceiling_cannot_substitute_for_quote_or_comparison_evidence(change):
    options = dialogue.calculate([["verb"], ["iris", "verb"]], FACTS)
    options[0].update(change.get("group", {}))
    evidence = dict(
        h0=dict(role="user", content=change.get("previous", "Tenho R$ 150.")),
        h1=dict(role="user", content=change.get("later", "Só à tarde.")),
        customer=change.get("current", "Quanto dá só a coloração?"),
        calculations=options,
    )
    assert dialogue.price_error(
        change.get("proposal", "R$ 137"),
        options[:1],
        {"prices", "customer"},
        change.get("ballot", price_vote()),
        evidence,
    )


@pytest.mark.parametrize(
    "limit,role", [(218, "price_within"), (200, "price_within"), (188, "price_over")]
)
def test_a_typed_comparison_can_itself_identify_the_customer_ceiling(limit, role):
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    msg = "Os dois ficam R$ 200."
    review = vote(
        "customer",
        "h0",
        "prices",
        claims=[("price", "prices")],
        budget=dict(reference="h0", limit_cents=limit * 100, roles=[role]),
    )
    history = dict(
        h0=dict(role="user", content=f"Separei {limit} reais."),
        customer="Tem para dia 7?",
        calculations=prices,
    )

    def valid(proposal=msg, ballot=review, **context):
        return (
            dialogue.price_error(
                proposal, prices, {"customer", "h0", "prices"}, ballot, dict(history, **context)
            )
            is None
        )

    assert valid()
    assert not valid(proposal="Dois por R$ 199.")
    assert not valid(ballot=dict(review, references=["customer", "prices"]))
    assert not valid(
        ballot=dict(
            review,
            budget=dict(
                review["budget"], roles=["price_over" if role == "price_within" else "price_within"]
            ),
        )
    )
    assert not valid(h0=dict(role="assistant", content=f"R$ {limit}"))
    assert not valid(h0=dict(role="user", content=f"{limit}"))
    assert not valid(h0=dict(role="user", content=f"R$ {limit} ou R$ 260?"))
    assert not valid(customer="Na verdade só tenho 130 reais.")
