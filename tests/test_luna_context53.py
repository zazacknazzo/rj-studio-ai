"""D33. Contrast meanings without lexical routing in the contextual engine."""

import pytest
from test_luna_review52 import answer, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "reply",
    ["Os lugares que faltam são 12.", "Ficam 14 no grupo.", "O valor é 180,25 g."],
)
def test_plain_counts_never_become_quotes(reply):
    row, _ = run(reading(reply), vote("customer"))
    assert row["final"] == reply and not row.get("quote")


def test_explicit_unbound_monetary_claim_needs_proof():
    reply = "Consigo fazer por sessenta."
    denied = vote("customer", unverified_money=True)
    row, wires = run(
        reading(reply),
        denied,
        repair=answer("Vou conferir."),
        again=vote("customer", unverified_money=False),
    )
    assert row["final"] == "Vou conferir." and not row.get("quote")
    assert "unverified_money" in wires["audit"]["text"]["format"]["schema"]["required"]


def test_explicit_brl_cannot_be_waived_by_a_vote():
    yes = vote("customer", unverified_money=False)
    for reply in ("R$ 75.", "Setenta e cinco reais."):
        row, _ = run(reading(reply), yes, repair=answer(reply), again=yes)
        assert not row["final"]


def test_message_is_not_reinterpreted_by_the_legacy_money_reader(monkeypatch):
    from rj_studio_ai.livia_pg import money

    class NotAllowed:
        def search(self, text):
            pytest.fail("Legacy prose classifier consulted")

    monkeypatch.setattr(money, "_PRICE", NotAllowed())
    assert dialogue.customer_amounts({"customer": "Tenho 125 para duas pessoas."}, "customer") == {
        12500
    }
    row, _ = run(reading("São 3 opções."), vote("customer"))
    assert row["final"]


def test_calendar_identity_is_bound_once_and_never_retyped():
    wire = dialogue.wire("reading52", dialogue.Internal, dialogue.AUTHOR, {"timeline": {}})
    schema = wire["text"]["format"]["schema"]
    assert "name" not in schema["$defs"]["Request"]["properties"]
    assert "name" not in schema["$defs"]["Request"]["required"]


def test_specific_denial_dominates_an_inconsistent_favorable_general_vote():
    event = dict(
        kind="consultation",
        service="iris",
        subject="self",
        value="Disponibilizam teste?",
        field=None,
        condition=None,
        when=None,
    )
    plan = reading("Deixei a pergunta na fila.", intake=None, events=[event])
    row, calls = run(
        plan,
        vote("consultation", consultation_authorized=False, claims=[("operation", "consultation")]),
        message="Quanto custa o design?",
        intake=True,
        repair=answer("O design custa R$ 63."),
        again=vote("service:iris", claims=[("price", "service:iris")]),
    )
    assert row["final"] == "O design custa R$ 63." and not row.get("consultation")
    assert row["effects_denied"] and not row.get("internal_question")
    assert len(calls) == 4


@pytest.mark.parametrize("source", ["R$ 45 mil", "R$ 45,50 mil", "45 mil reais", "45 mil"])
def test_mixed_numeric_scale_never_proves_a_partial_price_or_budget(source):
    from rj_studio_ai.livia_pg.money import currency_amounts, source_amounts

    assert not source_amounts(source)
    assert currency_amounts(source) is None
    assert currency_amounts("Quarenta e cinco mil reais.") == [4500000]
    assert currency_amounts("R$ 45.000,00") == [4500000]
