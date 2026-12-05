from dataclasses import replace
from datetime import timedelta

import pytest
from test_waha_b1 import envelope, settings
from test_waha_b1 import request as webhook_request

from rj_studio_ai.conversation_context import ConversationContext
from rj_studio_ai.knowledge_versions import KnowledgeVersions
from rj_studio_ai.llm_decision import FactReplyPart, Intent, LLMDecision, UncertaintyLevel
from rj_studio_ai.operational_intelligence import FragmentBatchingMixin, trace_recorder
from rj_studio_ai.persistence import DeliveryState
from rj_studio_ai.waha_live import build_waha_pipeline
from rj_studio_ai.waha_safety import WahaConversationStore


class BatchedStore(FragmentBatchingMixin, WahaConversationStore):
    pass


@pytest.fixture
def runtime(tmp_path):
    parts = build_waha_pipeline(settings(tmp_path), store_factory=BatchedStore)
    parts[1].change("resume")
    yield parts
    parts[1].close()


def receive(parts, body, identifier, *, other=False):
    adapter, _, store, *_ = parts
    event = adapter.receive(webhook_request(envelope(body, identifier))).events[0]
    if other:
        event = replace(event, customer_address="5511999997777@c.us")
    store.record_webhook_events((event,), require_message_provenance=True)
    return event


def finish(store, event, *, handoff=None):
    claim = store.claim_generation(event)
    assert claim.acquired
    assert store.complete_generation(
        inbound_message_id=claim.inbound_message_id,
        owner_token=claim.owner_token,
        reply_body="Resposta anterior.",
        delivery_state=DeliveryState.PENDING,
        handoff_reason=handoff,
    )
    return claim


def test_message_during_generation_cancels_obsolete_reply_and_preserves_turns(runtime):
    _, _, store, *_ = runtime
    first = receive(runtime, "Quero progressiva", "DURING-1")
    claim = store.claim_generation(first)
    latest = receive(runtime, "Meu cabelo é longo", "DURING-2")
    assert store.complete_generation(
        inbound_message_id=claim.inbound_message_id,
        owner_token=claim.owner_token,
        reply_body="Tabela completa que ficou obsoleta.",
        delivery_state=DeliveryState.PENDING,
    )
    delivery = store.get_delivery_for_inbound(claim.inbound_message_id)
    assert delivery.state is DeliveryState.CANCELLED
    next_claim = store.claim_generation(latest)
    assert next_claim.acquired
    history = store.load_recent_context_history(
        inbound_message_id=next_claim.inbound_message_id,
        maximum_age=timedelta(days=1),
        maximum_messages=12,
    )
    assert [(m.direction, m.body) for m in history.records] == [("inbound", "Quero progressiva")]
    with store._connect() as c:
        assert (
            c.execute(
                "SELECT attempt_count FROM message_processing WHERE inbound_message_id=?",
                (claim.inbound_message_id,),
            ).fetchone()[0]
            == 1
        )
        assert c.execute("SELECT COUNT(*) FROM delivery_attempts").fetchone()[0] == 0


def test_message_before_submission_cancels_pending_reply_and_duplicate_is_inert(runtime):
    _, _, store, *_ = runtime
    first = receive(runtime, "Oi", "BEFORE-1")
    claim = finish(store, first)
    latest = receive(runtime, "Mudei de ideia", "BEFORE-2")
    assert store.get_delivery_for_inbound(claim.inbound_message_id).state is DeliveryState.CANCELLED
    next_claim = finish(store, latest)
    store.record_webhook_events((latest,), require_message_provenance=True)
    assert (
        store.get_delivery_for_inbound(next_claim.inbound_message_id).state is DeliveryState.PENDING
    )


def test_independent_conversation_does_not_cancel_reply(runtime):
    _, _, store, *_ = runtime
    first = receive(runtime, "Oi", "ISOLATED-1")
    claim = finish(store, first)
    receive(runtime, "Outra conversa", "ISOLATED-2", other=True)
    assert store.get_delivery_for_inbound(claim.inbound_message_id).state is DeliveryState.PENDING


def test_late_message_preserves_handoff_confirmation(runtime):
    _, _, store, *_ = runtime
    first = receive(runtime, "Quero falar com uma pessoa", "HUMAN-1")
    claim = finish(store, first, handoff="explicit_human_request")
    receive(runtime, "Obrigada", "HUMAN-2")
    assert store.get_delivery_for_inbound(claim.inbound_message_id).state is DeliveryState.PENDING


def test_trace_separates_candidates_declared_and_rendered_facts(tmp_path):
    from pathlib import Path

    from rj_studio_ai.salon_knowledge import SalonKnowledgeRepository

    baseline = Path(__file__).parents[1] / "knowledge/rj_studio.yaml"
    versions = KnowledgeVersions(tmp_path / "versions.db", baseline)
    knowledge = SalonKnowledgeRepository(baseline)
    knowledge.load()
    facts = knowledge.select("progressiva e corte", max_tokens=2000)
    assert len(facts) >= 2
    decision = LLMDecision(
        surface="agentic",
        intents=(Intent.PRICE,),
        reply_text=facts[0].statement,
        reply_parts=(FactReplyPart(kind="fact", knowledge_ref=facts[0].id),),
        uncertainty=UncertaintyLevel.LOW,
        knowledge_refs=(facts[0].id, facts[1].id),
        critical_claims=(),
        handoff=False,
        handoff_reason=None,
    )
    trace_recorder(versions, "synthetic")(
        1, ConversationContext(history=(), knowledge=facts), decision, None
    )
    import json

    with versions.connect() as c:
        trace = json.loads(c.execute("SELECT data FROM reply_traces").fetchone()[0])
    assert [f["id"] for f in trace["facts"]] == [facts[0].id]
    assert len(trace["selected_facts"]) == len(facts)
    assert trace["finalized_knowledge_refs"] == list(decision.knowledge_refs)


@pytest.fixture
def private_runtime(tmp_path, monkeypatch, request):
    import test_waha_private_test as fixture_module

    from rj_studio_ai.waha_private_test import PrivateTestStore

    class BatchedPrivateStore(FragmentBatchingMixin, PrivateTestStore):
        pass

    monkeypatch.setattr(fixture_module, "PrivateTestStore", BatchedPrivateStore)
    yield from fixture_module.live.__wrapped__(tmp_path, monkeypatch, request)


def private_receive(parts, body, identifier):
    adapter, _, store, *_ = parts
    event = adapter.receive(webhook_request(envelope(body, identifier))).events[0]
    store.record_webhook_events((event,), require_message_provenance=True)
    return event


def test_new_fragment_cancels_claim_before_marker_and_prevents_transport(private_runtime):
    from rj_studio_ai.domain import OutboundMessage

    _, _, store, _, _, _, _, posts, *_ = private_runtime
    first = private_receive(private_runtime, "Oi", "RACE-1")
    finish(store, first)
    claim = store.claim_next_delivery(provider="waha")
    assert claim is not None
    private_receive(private_runtime, "Quero outro serviço", "RACE-2")
    assert not store.authorize_delivery_submission(
        delivery_id=claim.delivery_id,
        owner_token=claim.owner_token,
        message=OutboundMessage(
            sender_address=claim.provider_channel_id,
            recipient_address=claim.recipient_address,
            body=claim.body,
            submission_key=claim.submission_key,
        ),
    )
    current = store.get_delivery(claim.delivery_id)
    assert current.state is DeliveryState.CANCELLED
    assert current.first_submission_at is None
    assert not posts
    with store._connect() as c:
        attempt = c.execute(
            "SELECT outcome,safe_error_code,submission_started_at FROM delivery_attempts"
        ).fetchone()
    assert tuple(attempt) == ("failed", "superseded_before_submission", None)


def test_after_marker_keeps_consumed_attempt_and_never_retries_unknown(
    private_runtime,
):
    from rj_studio_ai.domain import OutboundMessage
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    _, _, store, authority, _, runner, _, posts, outcome, _ = private_runtime
    first = private_receive(private_runtime, "Oi", "MARKER-1")
    finish(store, first)
    claim = store.claim_next_delivery(provider="waha")
    message = OutboundMessage(
        sender_address=claim.provider_channel_id,
        recipient_address=claim.recipient_address,
        body=claim.body,
        submission_key=claim.submission_key,
    )
    assert store.authorize_delivery_submission(
        delivery_id=claim.delivery_id,
        owner_token=claim.owner_token,
        message=message,
    )
    private_receive(private_runtime, "Meu cabelo é longo", "MARKER-2")
    assert store.get_delivery(claim.delivery_id).state is DeliveryState.SENDING
    outcome["value"] = "timeout"
    with pytest.raises(OutboundOutcomeUnknown):
        runner.sender.send(message, timeout_seconds=1)
    assert store.finalize_delivery(
        delivery_id=claim.delivery_id,
        owner_token=claim.owner_token,
        outcome=DeliveryState.UNKNOWN,
        safe_error_code="provider_outcome_unknown",
    )
    private_receive(private_runtime, "Mais um detalhe", "MARKER-3")
    assert store.get_delivery(claim.delivery_id).state is DeliveryState.UNKNOWN
    assert runner.run_once() is None and len(posts) == 1
    assert any(i["outcome"] == "unknown" for i in authority.current()["intents"].values())


@pytest.mark.parametrize(
    "kind",
    [
        "protocol",
        "e2e_notification",
        "notification_template",
        "notification",
        "gp2",
        "ciphertext",
        "call_log",
        "revoked",
    ],
)
def test_internal_events_never_become_manual_intervention(runtime, kind):
    adapter, _, store, *_ = runtime
    adapter.operational_events = True
    raw = envelope("", "CONTROL")
    recipient = raw["payload"]["from"]
    raw["event"] = "message.any"
    raw["payload"].update(fromMe=True, to=recipient, id="true_" + recipient + "_CONTROL")
    raw["payload"]["from"] = adapter.secondary
    raw["payload"]["_data"]["type"] = kind
    observed = adapter.observe(webhook_request(raw))
    assert observed.batch.events == ()
    store.record_webhook_events(observed.batch.events, require_message_provenance=True)
    with store._connect() as c:
        assert c.execute("SELECT COUNT(*) FROM human_pause_effects").fetchone()[0] == 0


def test_trace_does_not_report_discarded_fact_plan_as_rendered(tmp_path):
    import json
    from pathlib import Path

    from rj_studio_ai.salon_knowledge import SalonKnowledgeRepository

    baseline = Path(__file__).parents[1] / "knowledge/rj_studio.yaml"
    versions = KnowledgeVersions(tmp_path / "versions.db", baseline)
    knowledge = SalonKnowledgeRepository(baseline)
    knowledge.load()
    facts = knowledge.select("progressiva", max_tokens=2000)
    decision = LLMDecision(
        surface="agentic",
        intents=(Intent.PRICE,),
        reply_text="Qual serviço você tem em mente?",
        reply_parts=(FactReplyPart(kind="fact", knowledge_ref=facts[0].id),),
        uncertainty=UncertaintyLevel.HIGH,
        knowledge_refs=(facts[0].id,),
        critical_claims=(),
        handoff=False,
        handoff_reason=None,
    )
    trace_recorder(versions, "synthetic")(
        1, ConversationContext(history=(), knowledge=facts), decision, None
    )
    with versions.connect() as c:
        trace = json.loads(c.execute("SELECT data FROM reply_traces").fetchone()[0])
    assert trace["facts"] == []
    assert trace["selected_facts"]


def own_echo(adapter, body, provider_id):
    raw = envelope(body, "ECHO")
    recipient = raw["payload"]["from"]
    raw["event"] = "message.any"
    raw["payload"].update(fromMe=True, to=recipient, id=provider_id)
    raw["payload"]["from"] = adapter.secondary
    return adapter.receive(webhook_request(raw)).events[0]


def test_known_ai_echo_never_creates_manual_pause(private_runtime):
    adapter, _, store, _, _, runner, *_ = private_runtime
    adapter.operational_events = True
    event = private_receive(private_runtime, "Oi", "OWN-KNOWN")
    claim = finish(store, event)
    delivered = runner.run_once()
    assert delivered.state is DeliveryState.ACCEPTED
    echo = own_echo(adapter, delivered.body, delivered.provider_message_id)
    store.record_webhook_events((echo,), require_message_provenance=True)
    opaque = store.automation_identifier(claim.inbound_message_id)
    assert not store.get_automation_state(opaque)["paused"]
    with store._connect() as c:
        assert c.execute("SELECT COUNT(*) FROM human_pause_effects").fetchone()[0] == 0


def test_early_echo_is_released_only_by_exact_acceptance(private_runtime, monkeypatch):
    adapter, _, store, _, _, runner, *_ = private_runtime
    adapter.operational_events = True
    event = private_receive(private_runtime, "Oi", "OWN-EARLY")
    claim = finish(store, event)
    api = runner.sender.api
    original = api.request

    def request(method, path, **kwargs):
        result = original(method, path, **kwargs)
        if method == "POST":
            echo = own_echo(adapter, "Resposta anterior.", result.json()["id"])
            store.record_webhook_events((echo,), require_message_provenance=True)
            opaque = store.automation_identifier(claim.inbound_message_id)
            assert store.get_automation_state(opaque)["paused"]
        return result

    monkeypatch.setattr(api, "request", request)
    delivered = runner.run_once()
    assert delivered.state is DeliveryState.ACCEPTED
    store.list_pending_generations()
    opaque = store.automation_identifier(claim.inbound_message_id)
    assert not store.get_automation_state(opaque)["paused"]
    with store._connect() as c:
        assert c.execute("SELECT COUNT(*) FROM waha_manual_echoes").fetchone()[0] == 0
