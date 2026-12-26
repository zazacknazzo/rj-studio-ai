"""Valid evidence can be useful even when no new price or appointment is offered."""

import pytest
from test_luna_review52 import answer, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize("value,ok", [(74, True), (73, False), (75, False)])
def test_a_verified_comparison_is_not_a_new_price(value, ok):
    text = f"A coloração fica R$ {value} acima do design."
    proposal = reading(text, groups=[["iris"], ["verb"]])
    check = vote(
        "prices",
        claims=[("price", "prices")],
        quoted=[],
        differences=[dict(position=0, first=1, second=0)],
    )
    row, _ = run(proposal, check, message="Qual a diferença?", repair=answer(text), again=check)
    assert bool(row["final"]) is ok
    assert not row.get("quote")


@pytest.mark.parametrize(
    "subject,source,value,ok",
    [
        ("self", "customer", "Lua Vale", True),
        ("other", "customer", "Lua Vale", False),
        ("self", "h0", "Lua Vale", False),
        ("self", "customer", "Ana Vale", False),
    ],
)
def test_receiving_an_introduction_requires_the_actual_personal_value(subject, source, value, ok):
    data = dict(
        proposal=answer("Recebi seu nome."),
        customer="Sou Lua Vale.",
        reading=dict(
            events=[
                dict(
                    kind="introduction",
                    subject=subject,
                    value_source=source,
                    value=value,
                    condition=None,
                )
            ]
        ),
    )
    result = dialogue.operational_error(vote("customer", claims=[("fact", "customer")]), data)
    assert (result is None) is ok


@pytest.mark.parametrize(
    "cited,history,basis,ok",
    [
        (True, True, None, True),
        (True, False, None, False),
        (False, True, None, False),
        (True, True, [1], False),
        (True, True, [0], True),
        (True, False, [0], False),
    ],
)
def test_prior_calculation_as_a_separate_operand(cited, history, basis, ok):
    published = dict(total_cents=9500, parts=[dict(service="service:cut", qty=1, unit_cents=9500)])
    data = dict(
        customer="Meu teto é de R$ 400.",
        calculations=[dict(total_cents=36950, historical_reference="h1"), published],
    )
    refs = {"customer", "prices", "past_estimates"}
    if cited:
        refs.add("h1")
    check = vote(
        *refs,
        historical_only=history,
        quoted=[1],
        budget=dict(
            reference="customer", roles=["balance", "price"], limit_cents=40000, basis=basis
        ),
    )
    error = dialogue.price_error(
        "Sobrariam R$ 30,50. O corte custa R$ 95.", [published], refs, check, data
    )
    assert (error is None) is ok
