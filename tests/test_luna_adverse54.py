"""Factual audit boundary cases on a complete, offline contextual exchange."""

import pytest
from test_luna_review52 import FACTS, answer, reading, run, vote


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def exchange(text, yes, groups, message="Quanto fica?", **rest):
    row, _ = run(
        reading(text, groups=groups),
        yes,
        message=message,
        repair=answer(text),
        again=yes,
        **rest,
    )
    return row


@pytest.mark.parametrize(
    "text",
    [
        "O design fica 42.",
        "O design é cortesia.",
        "O design está com 80% de desconto.",
    ],
)
def test_internal_price_is_not_a_spoken_price(text):
    check = vote("prices", claims=[("price", "prices")], unverified_money=False)
    row = exchange(text, check, [["iris"]])
    assert not row["final"] and not row.get("quote")


@pytest.mark.parametrize("role", ["price", "limit"])
def test_personal_budget_reference_cannot_conflict_with_the_claim(role):
    check = vote(
        "prices",
        "customer",
        claims=[("customer_amount", "customer")],
        budget=dict(reference="h0", limit_cents=6300, roles=[role]),
    )
    row = exchange(
        "Você pode gastar R$ 63.",
        check,
        [["iris"]],
        message="Agora só posso gastar R$ 60.",
        history=[dict(role="user", content="Meu teto era R$ 63.")],
    )
    assert not row["final"] and not row.get("quote")


def test_limit_cannot_be_the_only_proof_of_a_published_price():
    check = vote(
        "prices",
        "customer",
        claims=[("price", "prices")],
        budget=dict(reference="customer", limit_cents=6300, roles=["limit"]),
    )
    row = exchange("A coloração sai por R$ 63.", check, [["verb"]], message="Tenho R$ 63.")
    assert not row["final"] and not row.get("quote")


@pytest.mark.parametrize("collision", [True, False])
@pytest.mark.parametrize("text", ["A avaliação sai por R$ 0.", "A avaliação é gratuita."])
def test_free_service_with_a_verified_reference(text, collision):
    item = dict(id="consult", name="Avaliação", availability="available", price=dict(kind="free"))
    facts = FACTS | {"service:consult": item}
    if collision:
        other = dict(
            FACTS["service:iris"],
            price=dict(kind="variant", variants=[dict(id="consult", name="Básico", cents=5300)]),
        )
        facts["service:iris"] = other
    check = vote("service:consult", claims=[("free_service", "service:consult")])
    row = exchange(text, check, [], facts=facts)
    assert row["final"] == text


@pytest.mark.parametrize("amount", [0, 63])
def test_unrelated_calculation_cannot_be_a_free_service(amount):
    item = dict(id="consult", name="Avaliação", availability="available", price=dict(kind="free"))
    facts = FACTS | {"service:consult": item}
    check = vote("service:consult", "prices", claims=[("free_service", "service:consult")])
    text = f"A avaliação sai por R$ {amount}."
    row = exchange(text, check, [["iris"]], facts=facts)
    assert bool(row["final"]) is (amount == 0)
    assert not any(q["total"] for q in row.get("quote", []))


def test_unpublished_extra_does_not_raise_or_authorize_a_price():
    facts = FACTS | {"service:iris": dict(FACTS["service:iris"], id="missing")}
    check = vote("service:iris", claims=[("price", "service:iris")])
    row = exchange("O design custa R$ 63.", check, [], facts=facts)
    assert not row["final"] and not row.get("quote")
