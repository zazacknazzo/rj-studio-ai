"""Counterexamples on complete contextual turns. No model calls or external effects."""

import pytest
from test_luna_review52 import FACTS, answer, data, reading, run, vote


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    ("text", "kind", "ref"),
    [
        ("O design é cortesia.", "price", "customer"),
        ("O design é 42.", "price", "customer"),
        ("O design é 42.", "price", "service:iris"),
        ("O design está com desconto de 80%.", "price", "clock"),
        ("A remarcação é sempre gratuita.", "fact", "customer"),
        ("A recepção garante a mesma condição.", "fact", "h1"),
        ("Vocês aceitam fiado sim.", "fact", "h0"),
    ],
)
def test_wrong_evidence_cannot_approve_a_commercial_commitment(text, kind, ref):
    ballot = vote(ref, claims=[(kind, ref)])
    row, calls = run(
        reading(text),
        ballot,
        message="Tem desconto ou cortesia?",
        repair=answer(text),
        again=ballot,
    )
    assert not row["final"] and not row.get("quote")
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]


def test_price_without_currency_can_be_repaired_without_reinterpreting_the_input():
    text = "O design é 42."
    corrected = "O design fica em R$ 63."
    ballot = vote("service:iris", claims=[("price", "service:iris")])
    row, calls = run(
        reading(text), ballot, message="E o design?", repair=answer(corrected), again=ballot
    )
    assert row["final"] == corrected
    assert [q["total"] for q in row["quote"]] == [6300]
    assert data(calls["correction"])["feedback"]


@pytest.mark.parametrize(
    ("kind", "ref", "text"),
    [
        ("continuity", "customer", "Claro, você prefere vir à tarde."),
        ("fact", "capabilities", "Posso tirar dúvidas sobre serviços."),
        ("fact", "service:iris", "Temos design."),
        ("fact", "clock", "Hoje ainda dá tempo de conversar."),
    ],
)
def test_real_sources_and_contextual_freedom(kind, ref, text):
    row, calls = run(reading(text), vote(ref, claims=[(kind, ref)]), message="Prefiro vir à tarde.")
    assert row["final"] == text and len(calls) == 2


@pytest.mark.parametrize("free", [False, True])
def test_free_requires_its_own_active_catalog_entry(free):
    extra = dict(id="consult", name="Avaliação", availability="available", price=dict(kind="free"))
    facts = FACTS | {"service:consult": extra}
    key = "service:consult" if free else "service:iris"
    proposal = "A avaliação é gratuita."
    check = vote(key, claims=[("free_service", key)])
    row, _ = run(reading(proposal), check, repair=answer(proposal), again=check, facts=facts)
    assert bool(row["final"]) is free and not row.get("quote")


@pytest.mark.parametrize(
    ("left", "basis", "ok"),
    [
        (137, None, True),
        (63, None, False),
        (63, [0], False),
        (137, [0], True),
        (137, [], False),
        (137, [2], False),
        (137, [0, 1], False),
        (137, [-1], False),
    ],
)
def test_balance_cannot_borrow_the_other_unquoted_basket(left, basis, ok):
    msg = f"O design custa R$ 63 e com ele sobram R$ {left}."
    args = dict(reference="customer", limit_cents=20000, roles=["price", "balance"])
    if basis is not None:
        args["basis"] = basis
    check = vote("customer", "prices", claims=[("price", "prices")], budget=args, quoted=[0])
    row, calls = run(
        reading(msg, groups=[["iris"], ["verb"]]),
        check,
        message="Tenho 200 reais, quanto sobra com o design?",
        repair=answer(msg),
        again=check,
    )
    assert bool(row["final"]) is ok
    assert [q["total"] for q in row.get("quote", [])] == ([6300] if ok else [])
    assert "basis" in calls["audit"]["text"]["format"]["schema"]["$defs"]["Budget"]["required"]


def test_explicit_two_balances_without_requoting_prices():
    msg = "Com a coloração, sobram R$ 63. Com o design, sobram R$ 137."
    check = vote(
        "customer",
        "prices",
        budget=dict(
            reference="customer", limit_cents=20000, roles=["balance", "balance"], basis=[1, 0]
        ),
        quoted=[],
    )
    row, calls = run(
        reading(msg, groups=[["iris"], ["verb"]]),
        check,
        message="Tenho 200 reais. Quanto sobra com cada um?",
    )
    assert row["final"] == msg and not row.get("quote") and len(calls) == 2
