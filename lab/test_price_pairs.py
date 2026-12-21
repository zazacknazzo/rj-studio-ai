"""All services, labels and amounts are synthetic."""

from types import SimpleNamespace

import pytest
from price_pairs import mismatch

from rj_studio_ai.native_factual_guard import native_factual_violation
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact

BRUSH = (
    "Escova: cabelo curto, R$ 21,00; curto a médio, R$ 33,00; longo, R$ 44,00; "
    "longo a extra longo, R$ 55,00; extra longo, R$ 66,00."
)
CUT = "Corte feminino: R$ 122,00. Corte masculino: R$ 77,00."


def fact(statement, category="price", status="approved"):
    return SalonKnowledgeFact.model_validate(
        dict(
            id="synthetic-price",
            topic="Teste",
            category=category,
            status=status,
            fact_type="operational_commercial",
            statement=statement,
            source="synthetic",
            reviewed_at="2026-12-01",
            approved_by="synthetic" if status == "approved" else None,
        )
    )


CTX = SimpleNamespace(knowledge=(fact(BRUSH), fact(CUT)))


@pytest.mark.parametrize(
    "text",
    [
        "Se for extra longo, fica R$ 55.",
        "Para cabelo longo, fica R$ 55,00.",
        "Se o seu cabelo for curto a médio, custa R$ 21.",
        "Escova para cabelo extra longo: R$ 44,00.",
        "A escova pra longo a extra longo fica R$ 66,00.",
        "Pra cabelo curto, a escova fica em R$ 33.",
        "Corte feminino: R$ 77,00.",
        "O corte masculino custa R$ 122.",
        "O feminino fica 77 reais.",
        "R$ 77 para o corte feminino.",
        "Fica R$ 122 no masculino.",
        "Corte feminino: R$ 122. Masculino: R$ 122.",
        "Corte masculino: R$ 77,00; corte feminino: R$ 77,00.",
    ],
)
def test_in_table_amount_for_wrong_variant(text):
    assert native_factual_violation(text, CTX.knowledge, published=True) is None
    assert mismatch(text, CTX)


@pytest.mark.parametrize(
    "text",
    [
        "Se for longo a extra longo, fica R$ 55.",
        "Se for extra longo, fica R$ 66.",
        "Se for longo, fica R$ 44.",
        "Para cabelo curto a médio, fica R$ 33,00.",
        "O corte masculino custa R$ 77.",
        "Corte feminino: R$ 122,00. Corte masculino: R$ 77,00.",
        "O corte feminino e a escova juntos ficam R$ 188.",
        "Corte e escova para cabelo longo ficam R$ 55.",
        "Para cabelo curto, corte e escova ficam R$ 44.",
        "Para cabelo longo ou extra longo, fica R$ 55.",
        "Cabelo longo a extra longo fica entre R$ 44 e R$ 66.",
        "Cabelo curto: R$ 33 a R$ 66.",
        "O corte masculino fica a partir de R$ 122.",
        "Se for extra longo, o total fica R$ 55.",
        "Não custa R$ 55 para extra longo.",
        "O corte feminino não é R$ 77.",
        "O corte feminino custa R$ 77?",
        "O corte feminino custa R$ 77 com escova.",
        "Corte masculino, R$ 122 com os adicionais.",
        "A hidratação pra cabelo longo fica R$ 55.",
        "A referência é o cabelo longo. R$ 55.",
        "Fica R$ 55.",
        "Se for médio, fica R$ 55.",
        "Ainda não escolhi.",
    ],
)
def test_valid_pairs_and_abstentions(text):
    assert not mismatch(text, CTX)


@pytest.mark.parametrize(
    "facts",
    [
        (),
        (fact(BRUSH, status="pending"),),
        (fact(BRUSH, category="policy"),),
        (fact("Escova: extra longo, R$ 66,00."),),
        (fact("Escova: extra longo, a partir de R$ 66,00; longo, R$ 55,00."),),
        (fact("Escova: extra longo, R$ 66,00; extra longo, R$ 55,00."),),
        (fact(BRUSH), fact("Outro: extra longo, R$ 55,00; longo, R$ 22,00.")),
    ],
)
def test_no_unambiguous_current_table(facts):
    ctx = SimpleNamespace(knowledge=facts, recent_knowledge=(fact(BRUSH),))
    assert not mismatch("Se for extra longo, fica R$ 55.", ctx)


def test_suppress_only_negative_counteroffer_echo():
    from price_pairs import suppress_denied_echo

    from rj_studio_ai.native_factual_guard import native_factual_violation

    body = "Posso gastar uns 37. Podem fazer por isso?"
    denial = "Não consigo confirmar por R$ 37,00."
    assert (
        suppress_denied_echo(denial, body)
        == "Não consigo confirmar por esse valor que você sugeriu."
    )
    assert suppress_denied_echo(denial, body + " ou 39") == denial
    for reply in (
        "Faço por R$ 37,00.",
        "Não consigo confirmar por R$ 39.",
        denial + " Mas dá pra negociar.",
    ):
        assert suppress_denied_echo(reply, body) == reply
    assert (
        native_factual_violation(suppress_denied_echo("Custa R$ 71. " + denial, body), [])
        == "unsupported_monetary_amount"
    )
