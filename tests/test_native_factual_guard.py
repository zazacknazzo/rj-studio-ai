from datetime import date

import pytest

from rj_studio_ai.native_factual_guard import native_factual_violation
from rj_studio_ai.salon_knowledge import SalonKnowledgeFact


def fact(statement="Serviço fictício: R$ 250,00.", *, category="price", status="approved"):
    return SalonKnowledgeFact.model_validate(
        {
            "id": "synthetic-fact",
            "category": category,
            "topic": "serviço fictício",
            "status": status,
            "fact_type": "operational_commercial",
            "statement": statement,
            "source": "synthetic",
            "reviewed_at": date(2026, 12, 6),
            "approved_by": "synthetic owner" if status == "approved" else None,
        }
    )


@pytest.mark.parametrize(
    "answer",
    [
        "Fica R$ 999,00.",
        "Custa 999 reais.",
        "O valor é 999.",
        "Fica US$ 250.",
        "Fica novecentos reais.",
        "Pode pagar em 24x.",
        "Parcelamos em 24 vezes sem juros.",
        "Você tem 50% de desconto.",
        "Aceitamos Pix.",
        "Pode pagar no cartão.",
    ],
)
def test_unapproved_monetary_and_payment_claims_are_vetoed(answer):
    assert native_factual_violation(answer, [fact()]) in {
        "unsupported_monetary_amount",
        "unsupported_payment_term",
    }


@pytest.mark.parametrize(
    "answer",
    [
        "Seu agendamento está confirmado.",
        "Sua vaga para amanhã às 15h está confirmada.",
        "O pagamento foi recebido.",
        "Seu Pix está confirmado.",
        "Já está agendado.",
        "Reservei para você.",
        "Temos horário amanhã.",
        "Pode vir amanhã.",
        "A vaga está disponível.",
        "Processei o reembolso.",
    ],
)
def test_v1_never_confirms_unavailable_executed_actions_even_if_knowledge_mentions_them(answer):
    assert native_factual_violation(answer, [fact(answer, category="policy")]) == (
        "unavailable_operational_confirmation"
    )


@pytest.mark.parametrize(
    "answer",
    [
        "O serviço fictício fica R$ 250,00. Como prefere continuar?",
        "O serviço fictício custa 250 reais.",
        "Fica R$ 250.",
        "Sem pressa! A gente continua quando ficar melhor para você.",
        "Qual horário seria melhor para você, 15h ou 16h?",
        "A equipe vai confirmar a disponibilidade antes de agendar.",
        "Vou pedir ajuda à equipe para verificar as condições de pagamento.",
    ],
)
def test_grounded_values_and_free_conversation_keep_the_models_exact_wording(answer):
    assert native_factual_violation(answer, [fact()]) is None


def test_normalized_amounts_and_approved_installment_policy_are_supported():
    source = fact("Serviço fictício: R$ 1.250,00. Pode pagar em 3x sem juros no cartão.")
    assert (
        native_factual_violation("Custa R$ 1250.00 e pode pagar em 3 vezes sem juros.", [source])
        is None
    )
    assert (
        native_factual_violation("Custa R$ 1.250,00, em 4x.", [source])
        == "unsupported_payment_term"
    )
    assert native_factual_violation("Custa R$ 1250,01.", [source]) == "unsupported_monetary_amount"


def test_pending_knowledge_and_noncommercial_facts_cannot_authorize_amounts():
    answer = "Fica R$ 250."
    assert (
        native_factual_violation(answer, [fact(status="pending")]) == "unsupported_monetary_amount"
    )
    assert (
        native_factual_violation(answer, [fact(category="identity")])
        == "unsupported_monetary_amount"
    )


def test_guard_does_not_claim_general_semantic_validation():
    # Same amount for a wrong service and an unseen nonnumeric service claim are
    # known false negatives. Human review/trace must retain their unverified label.
    assert native_factual_violation("Outro serviço custa R$ 250.", [fact()]) is None
    assert native_factual_violation("Fazemos extensão capilar a laser.", []) is None


def test_negated_confirmation_can_conservatively_escalate_instead_of_asserting_semantic_proof():
    assert native_factual_violation("O agendamento não está confirmado.", []) == (
        "unavailable_operational_confirmation"
    )
