"""Calculator contract, synthetic catalogue only."""

import pytest

from rj_studio_ai.livia_pg.quote_proof import price_proof


def service(code, cents, kind="fixed"):
    return dict(id=code, availability="available", price=dict(kind=kind, cents=cents))


CAT = {
    "service:cut": service("cut", 10000),
    "service:color": service("color", 50000, "minimum"),
    "service:hand": service("hand", 4200),
    "service:foot": service("foot", 4800),
    "service:dry": dict(
        id="dry",
        availability="available",
        price=dict(
            kind="variant",
            variants=[
                dict(id="short", name="Curto", cents=5000),
                dict(id="long", name="Longo", cents=7000),
            ],
        ),
    ),
}


def test_arithmetic_not_an_intent_classifier():
    assert price_proof([], CAT, "R$ 700") == (None, None)
    proof, error = price_proof([["cut", "cut", "long"]], CAT, "Fica R$ 33.")
    assert error and proof["groups"][0]["brl"] == "R$ 270"
    assert proof["groups"][0]["parts"][0]["qty"] == 2
    other, error = price_proof([["cut", "cut", "long"]], CAT, "Fica R$270,00.")
    assert not error and other == proof


@pytest.mark.parametrize(
    "group, reply, minimum",
    [
        (["cut", "long", "hand", "foot"], "R$ 260.", False),
        (["cut", "dry", "color"], "A partir de R$ 650.", True),
        (["cut", "long", "color"], "A partir de R$ 670.", True),
        (["dry"], "A partir de R$50!", True),
        (["hand", "foot"] * 2, "R$ 180 ao todo", False),
    ],
)
def test_total(group, reply, minimum):
    proof, error = price_proof([group], CAT, reply)
    assert not error and proof["groups"][0]["minimum"] is minimum


def test_distinct_quotes_and_budget():
    groups = [["cut", "long"], ["hand", "foot"]]
    text = "Pra você fica R$ 170 e pra ela R$ 90."
    proof, error = price_proof(groups, CAT, text)
    assert not error and [g["total_cents"] for g in proof["groups"]] == [17000, 9000]
    assert price_proof(groups, CAT, "R$ 260")[1]
    text += " Dentro dos R$ 300."
    assert price_proof(groups, CAT, text)[1]
    assert not price_proof(groups, CAT | {"customer": "tenho 300"}, text)[1]
    assert not price_proof(groups, CAT | {"history:1": "tenho R$300"}, text)[1]
    assert price_proof(groups, CAT | {"existing_request": {"price": "300"}}, text)[1]


@pytest.mark.parametrize("value", [None, True, "10000", 10000.0, 0, -3])
def test_reject_invalid_price(value):
    proof, error = price_proof([["cut"]], {"service:cut": service("cut", value)}, "R$ 100")
    assert proof is None and error


def test_centavos_and_invalid_currency_not_prefix_matches():
    sources = {"service:sty": service("sty", 105080)}
    assert not price_proof([["sty"]], sources, "R$ 1.050,80")[1]
    for text in ("100", "R$100.00", "R$ 100,123", "R$ 1000", "R$ 100 e R$ 80", "R$ 100x"):
        assert price_proof([["cut"]], CAT, text)[1]


def test_missing_ambiguous_inactive_or_unavailable():
    for group in ([], ["fake"], ["service:cut"], ["hand", "fake"]):
        assert price_proof([group], CAT, "R$100")[1]
    assert price_proof([["long"]], CAT | {"service:long": service("long", 7000)}, "R$70")[1]
    for change in (dict(availability="consult"), dict(status="inactive"), dict(id="other")):
        assert price_proof([["cut"]], {"service:cut": CAT["service:cut"] | change}, "R$100")[1]


def test_only_a_real_component_may_accompany_a_matching_total():
    proof, error = price_proof(
        [["cut", "long"]], CAT, "A escova sai R$ 70. Com o corte fica R$ 170."
    )
    assert proof["groups"][0]["total_cents"] == 17000 and not error
    assert price_proof([["cut", "long"]], CAT, "R$ 50, no total dá R$ 170.")[1]
    assert price_proof([["cut", "long"]], CAT, "Só R$ 70.")[1]


def test_a_private_basket_does_not_force_a_spoken_price():
    assert price_proof([["cut"]], CAT, "Que dia fica bom pra você?") == (None, None)


def test_difference_has_to_match_the_total_and_a_customer_number():
    sources = CAT | {"customer": "só posso gastar 150"}
    proof, error = price_proof([["cut", "long"]], sources, "R$ 170, passa R$ 20 do limite.")
    assert error is None
    assert proof["differences"] == [dict(total_cents=17000, customer_cents=15000, delta_cents=2000)]
    assert price_proof([["cut", "long"]], sources, "R$ 170, passa R$ 21 do limite.")[1]
    assert price_proof([["cut", "long"]], CAT, "R$ 170, passa R$ 20 do limite.")[1]
    assert price_proof([["cut", "long"]], sources, "O total é R$ 20.")[1]


def test_nested_variant_names_are_not_interchangeable():
    cat = {
        "service:brush": dict(
            id="brush",
            availability="available",
            price=dict(
                kind="variant",
                variants=[
                    dict(id="exact", name="Longo", cents=7000),
                    dict(id="range", name="Longo a extra longo", cents=8000),
                    dict(id="extra", name="Extra longo", cents=9000),
                ],
            ),
        ),
        **CAT,
    }
    basket = ["cut", "hand", "foot"]
    talk = cat | dict(customer="corte e escova no cabelo LONGO, mão e pé pra minha mãe")
    proof, error = price_proof([basket + ["range"]], talk, "R$ 270")
    assert error and "literal_match" in error
    part = proof["groups"][0]["parts"][-1]
    assert part["variant"] == "Longo a extra longo"
    assert part["literal_match"] == dict(id="exact", name="Longo", cents=7000)
    assert not price_proof([basket + ["exact"]], talk, "R$ 260")[1]
    for label, code, price in [
        ("Extra longo", "extra", "R$ 90"),
        ("Longo a extra longo", "range", "R$ 80"),
    ]:
        context = cat | dict(customer=label)
        assert price_proof([["exact"]], context, "R$ 70")[1]
        assert not price_proof([[code]], context, price)[1]
    multiple = cat | dict(customer="uma no longo e outra no extra longo")
    assert not price_proof([["exact", "extra"]], multiple, "R$ 160")[1]
    history = cat | {"history:0": "cabelo longo", "customer": "e separado?"}
    assert price_proof([["range"]], history, "R$ 80")[1]
    assert not price_proof([["exact"]], history, "R$ 70")[1]
    changed = history | {"customer": "agora é extra longo"}
    assert not price_proof([["extra"]], changed, "R$ 90")[1]
    assert not price_proof([["range"]], history | {"history:2": "extra longo"}, "R$ 80")[1]
    assert not price_proof([["range"]], cat | {"assistant": "longo"}, "R$ 80")[1]
