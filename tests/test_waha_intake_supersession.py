"""Intake effects cannot outlive a clarification silently cancelled before send."""

from datetime import timedelta

import pytest
from test_waha_b1 import envelope
from test_waha_b1 import request as webhook_request

from rj_studio_ai.appointment_intake import intake_handoff_reason, plan_appointment_intake
from rj_studio_ai.evaluation.suite import fixture_decision
from rj_studio_ai.operational_intelligence import FragmentBatchingMixin
from rj_studio_ai.persistence import DeliveryState


@pytest.fixture
def private_runtime(tmp_path, monkeypatch, request):
    import test_waha_private_test as fixture_module

    from rj_studio_ai.waha_private_test import PrivateTestStore

    class BatchedPrivateStore(FragmentBatchingMixin, PrivateTestStore):
        pass

    monkeypatch.setattr(fixture_module, "PrivateTestStore", BatchedPrivateStore)
    yield from fixture_module.live.__wrapped__(tmp_path, monkeypatch, request)


def test_fragmented_input_keeps_intake_question_ordered_without_spending_unseen_questions(
    private_runtime,
):
    adapter, _, store, _, _, sender, _, posts, *_ = private_runtime

    def receive(body, identifier):
        event = adapter.receive(webhook_request(envelope(body, identifier))).events[0]
        store.record_webhook_events((event,), require_message_provenance=True)
        return event

    first = receive("Quero agendar", "INTAKE-FIRST")
    claim = store.claim_generation(first)
    assert claim.acquired
    decision = fixture_decision(
        intents=["appointment_interest"],
        appointment_preferences=None,
        reply_parts=[{"kind": "phrase", "phrase": "help"}],
    )
    update = plan_appointment_intake(decision, customer_message=first.body, prior=None)
    assert update.clarification_count == 1
    assert update.awaiting_field == "desired_service"
    later = receive("Também queria tirar uma dúvida", "INTAKE-DURING")
    question = "Qual serviço você gostaria de agendar?"
    assert store.complete_generation(
        inbound_message_id=claim.inbound_message_id,
        owner_token=claim.owner_token,
        reply_body=question,
        appointment_intake=update,
        delivery_state=DeliveryState.PENDING,
    )
    receive("Ainda estou pensando", "INTAKE-AFTER")
    receive("Me ajuda a escolher", "INTAKE-LATEST")
    delivery = store.get_delivery_for_inbound(claim.inbound_message_id)
    # Until compensation is transactional, intake keeps the ordered question;
    # this does not claim that supersession cancels all types of ordinary reply.
    assert delivery.state is DeliveryState.PENDING
    intake = store.get_appointment_intake(inbound_message_id=claim.inbound_message_id)
    assert intake.clarification_count == 1
    assert intake.awaiting_field == "desired_service"
    assert not intake.recovery_offered
    next_claim = store.claim_generation(later)
    assert not next_claim.acquired and next_claim.blocked_by_predecessor
    with store._connect() as c:
        assert c.execute("SELECT COUNT(*) FROM delivery_attempts").fetchone()[0] == 0
    assert posts == []

    # MockTransport acceptance only, not real WhatsApp delivery or client review.
    accepted = sender.run_once()
    assert accepted.state is DeliveryState.ACCEPTED
    assert len(posts) == 1 and posts[0]["text"] == question
    next_claim = store.claim_generation(later)
    assert next_claim.acquired
    history = store.load_recent_context_history(
        inbound_message_id=next_claim.inbound_message_id,
        maximum_age=timedelta(days=1),
        maximum_messages=12,
    )
    assert ("outbound", question) in [(r.direction, r.body) for r in history.records]
    prior = store.get_appointment_intake(inbound_message_id=next_claim.inbound_message_id)
    next_update = plan_appointment_intake(decision, customer_message=later.body, prior=prior)
    assert next_update.clarification_count == 2
    assert next_update.awaiting_field == "desired_service"
    assert intake_handoff_reason(next_update) is None
