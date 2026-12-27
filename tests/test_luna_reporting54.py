"""An unsent receipt and an incomplete slot attachment are different recoveries."""

import pytest
from test_luna_identity54 import Capture
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize("approved", [False, True])
def test_repair_can_preserve_a_verified_invitation_only_after_audit(approved):
    draft = "Quer que eu reserve o primeiro horário?"
    board = Capture()
    check = vote("agenda", claims=[("appointment_slot", "agenda")])
    row, calls = run(
        reading(draft, agenda=None),
        check,
        tools=board,
        repair=dict(message=draft, shown=["xy1"]),
        again=check if approved else vote("agenda", issue="Oferta incorreta."),
    )
    assert data(calls["correction"])["bind_offers"]
    assert data(calls["correction"])["draft"] == draft
    assert "bind_offers" not in data(calls["reaudit"])
    assert bool(row["final"]) == approved and not board.calls


@pytest.mark.parametrize("reported", [True, False])
def test_pending_report_uses_the_prior_receipt_without_writing(reported):
    class Existing(Capture):
        def run(self, method, *args):
            info = super().run(method, *args)
            if method == dialogue.agenda52.context:
                info["last_operation"] = dict(completed="book", receipt_reported=reported)
            return info

    board = Existing()
    row, calls = run(
        reading("Eu já reservei.", agenda=None),
        vote("agenda", claims=[("operation", "agenda")], booking_claim="book"),
        tools=board,
    )
    assert row["final"] and not board.calls
    assert ("precisa\nser comunicada" in calls["generation"]["instructions"]) != reported
    assert ("sem comunicação" in calls["audit"]["instructions"]) != reported


def test_conditional_team_request_can_be_clarified_without_creating_a_task():
    question = dict(
        kind="consultation",
        service="iris",
        value="Ela avalia?",
        condition="após o aceite",
        subject="self",
        when=None,
        field=None,
    )
    row, calls = run(
        reading("Vou enviar.", intake=None, events=[question]),
        vote("customer"),
        message="Se eu decidir, pode perguntar.",
        intake=True,
        repair=dict(message="Quer que eu aguarde?", shown=[]),
        again=vote("customer"),
    )
    assert row["final"] == "Quer que eu aguarde?"
    assert not row.get("consultation") and not row["events"]
    assert row["reading"]["events"][0]["condition"] == "após o aceite"
    for stage in ["audit", "correction", "reaudit"]:
        payload = data(calls[stage])
        assert payload["consultation_deferred"] and not payload.get("consultation")


@pytest.mark.parametrize("connected", [True, False])
def test_follow_up_requires_reception_and_a_new_customer_turn(connected):
    plan = reading("Posso ajudar.", **({"intake": None} if connected else {}))
    row, calls = run(plan, vote("customer"), intake=connected)
    for stage in ["generation", "audit"]:
        capabilities = data(calls[stage])["capabilities"]
        assert capabilities["can_check_technical_review_on_new_message"] == connected
        assert not capabilities["can_notify_customer"]
    assert row["final"] and not row.get("consultation")


@pytest.mark.parametrize("connected", [True, False])
def test_question_scope_is_explicit_in_the_author_contract_only_with_a_team(connected):
    plan = reading("Posso ajudar.", **({"intake": None} if connected else {}))
    _, calls = run(plan, vote("customer"), intake=connected)
    events = calls["generation"]["text"]["format"]["schema"]["properties"]["events"]
    assert ("consultation" in events.get("description", "")) == connected


@pytest.mark.parametrize("catalog", [True, False])
def test_technical_review_requires_a_published_service_in_both_model_contexts(catalog):
    reply = "O que você quer mudar no cabelo?"
    row, calls = run(
        reading(reply, intake=None),
        vote("customer"),
        intake=True,
        message="Vocês têm outro tratamento?",
        **({} if catalog else {"facts": {}}),
    )
    assert row["final"] == reply and not row.get("consultation")
    for stage in ("generation", "audit"):
        capability = data(calls[stage])["capabilities"]
        assert capability["can_request_technical_review"] is catalog
        assert capability["technical_review_scope"] == ("published_service" if catalog else None)
        assert ("service:ID" in calls[stage]["instructions"]) is catalog
