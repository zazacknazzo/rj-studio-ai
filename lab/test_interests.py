import json
from pathlib import Path

import pytest
from interests import project
from turn_context import DAY


def view(*parts):
    return project([(str(i), i, text) for i, text in enumerate(parts)], 100)


CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "docs/evals/livia35/v51/memory45.json").read_text()
)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_independent_microdialogues(case):
    v = view(*case["turns"])
    assert list(v.confirmed) == case["confirmed"]
    assert list(v.optional) == case["optional"]
    assert v.price is case["price"]
    assert list(v.targets) == case["price_targets"]
    assert v.priority == case["priority"]


@pytest.mark.parametrize(
    "parts",
    [
        ("quero fazer luzes e corte, talvez escova",),
        ("eu queria fazer luzes, cortar e quem sabe uma escova",),
        ("quero luzes", "e corte", "se der uma escova"),
        ("quero luzes e corte. Talvez escova também!",),
    ],
)
def test_same_interest_different_forms(parts):
    v = view(*parts)
    assert v.confirmed == ("luzes", "corte") and v.optional == ("escova",)
    assert v.priority == "luzes" and v.price is False and not v.booking


def test_projection_bounds():
    assert not project([("other", 101, "quero escova")], 100).notes
    assert not project([("old", 0, "quero luzes")], 14 * DAY).notes
    assert not view("quero escova", *(["ok"] * 32)).notes
    assert not view("quero corte", "esquece tudo").notes
    assert not view("quero marcar? é só uma dúvida").confirmed
    assert view("quero fazer luzes", "mas tenho progressiva", "fiz há 2 meses").confirmed == (
        "luzes",
    )


def test_topic_is_not_purchase_and_scope_is_local():
    v = view("Quero fazer mechas e corte", "quanto fica sem o corte?")
    assert v.targets == ("mechas",) and v.confirmed == ("mechas", "corte")
    assert view("Quero uma escova progressiva", "qual o valor?").targets == ("progressiva",)
    assert not view("Quero saber o valor das mechas").confirmed
    assert view("Quero corte e manicure", "quero só saber como funciona a manicure").confirmed == (
        "corte",
        "manicure",
    )
    assert view("Quero corte", "não quero corte na sexta").confirmed == ("corte",)
    assert view("Quero mechas", "não desisti das mechas").confirmed == ("mechas",)
    assert "foto" not in view("A foto vai ficar pra noite", "esquece tudo").notes


@pytest.mark.parametrize(
    "question", ["E pra fazer luzes, fica quanto?", "Escova dá quanto?", "e no total?"]
)
def test_colloquial(question):
    assert view(question).price is True


@pytest.mark.parametrize(
    "question",
    [
        "E o corte, demora quanto tempo?",
        "Não quero saber quanto custa",
        "demora em média quanto tempo?",
    ],
)
def test_new_predicate(question):
    assert view("Quanto custa a mecha?", question).price is False


def test_published_minimum_is_not_a_fixed_quote():
    from types import SimpleNamespace

    from veto import risk

    fact = SimpleNamespace(
        category=SimpleNamespace(value="price"), status="approved", statement="A partir de R$ 321."
    )
    ctx = SimpleNamespace(knowledge=(fact,))
    text = "As opções partem de R$ 321."
    assert risk(text, ctx, {}) == "missing_floor"
    assert risk(text, ctx, {}, contextual=True) is None
    assert risk("Fica R$ 321.", ctx, {}, contextual=True) == "missing_floor"


def test_requested_amount_and_variation_are_not_purchase():
    assert view("Queria um corte", "Que quantia eu levo?").targets == ("corte",)
    assert view("Não quero saber quanto fica, só quero conversar").price is False
    v = view("Quanto custam as mechas?", "e o que deixa mais caro?")
    assert v.targets == ("mechas",) and not v.confirmed


def test_deferred_member_does_not_drive_followup():
    state = view("Quero mechas e corte", "Vamos cortar, as mechas eu vou pensar ainda")
    assert state.confirmed == ("corte",)
    assert state.optional == ("mechas",) and state.priority == "corte"
