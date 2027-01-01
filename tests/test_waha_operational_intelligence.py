from datetime import UTC, datetime, timedelta

import pytest
from test_waha_b1 import envelope, settings
from test_waha_b1 import request as webhook_request

from rj_studio_ai.domain import DeliveryStatusReceived, HumanMessageObserved
from rj_studio_ai.operational_intelligence import FragmentBatchingMixin, VersionedContext
from rj_studio_ai.persistence import DeliveryState
from rj_studio_ai.providers.waha import is_waha_opt_out
from rj_studio_ai.waha_live import _change_core_pause, build_waha_pipeline
from rj_studio_ai.waha_safety import WahaConversationStore


class BatchedStore(FragmentBatchingMixin, WahaConversationStore):
    pass


@pytest.fixture
def batching(tmp_path):
    configured = settings(tmp_path).model_copy(update={"waha_operational_events": True})
    parts = build_waha_pipeline(configured, store_factory=BatchedStore)
    parts[1].change("resume")
    try:
        yield parts
    finally:
        parts[1].close()


def test_fragments_have_one_durable_leader_without_rewriting_original_messages(batching):
    adapter, journal, store, *_ = batching
    now = datetime.now(UTC)
    original_events = []
    for i, body in enumerate(("oi", "quero progressiva", "meu cabelo é longo")):
        event = adapter.receive(webhook_request(envelope(body, "PART" + str(i)))).events[0]
        original_events.append(event)
        store.record_webhook_events((event,), now=now, require_message_provenance=True)
    assert store.list_pending_generations(now=now) == []
    pending = store.list_pending_generations(now=now + timedelta(seconds=3))
    assert len(pending) == 1
    inbound = store.load_recoverable_inbound_message(
        inbound_message_id=pending[0].inbound_message_id
    )
    claim = store.claim_generation(inbound)
    assert claim.inbound_body == "oi\nquero progressiva\nmeu cabelo é longo"
    with store._connect() as c:
        assert [r[0] for r in c.execute("SELECT body FROM messages ORDER BY id")] == [
            "oi",
            "quero progressiva",
            "meu cabelo é longo",
        ]
        assert (
            c.execute(
                "SELECT COUNT(*) FROM message_processing WHERE state='suppressed'"
            ).fetchone()[0]
            == 2
        )
    # A replay adds neither a Message nor an additional leader.
    event = original_events[0]
    store.record_webhook_events((event,), now=now, require_message_provenance=True)
    with store._connect() as c:
        assert (
            c.execute("SELECT COUNT(DISTINCT leader_id) FROM waha_message_batches").fetchone()[0]
            == 1
        )


def test_manual_echo_is_an_observation_and_pauses_conversation(batching):
    adapter, journal, store, *_ = batching
    journal.change("resume")
    inbound = envelope("oi", "IN")
    event = adapter.receive(webhook_request(inbound)).events[0]
    store.record_webhook_events((event,), require_message_provenance=True)
    raw = envelope("resposta manual não vai ao modelo", "HUMAN")
    raw["event"] = "message.any"
    raw["id"] = "evt_manual"
    raw["payload"].update(
        fromMe=True, to=event.customer_address, id="true_" + event.customer_address + "_HUMAN"
    )
    raw["payload"]["from"] = adapter.secondary
    echo = adapter.receive(webhook_request(raw)).events[0]
    assert isinstance(echo, HumanMessageObserved)
    store.record_webhook_events((echo,), require_message_provenance=True)
    with store._connect() as c:
        opaque = c.execute("SELECT opaque_id FROM conversation_operation_ids").fetchone()[0]
        assert c.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1
    assert store.get_automation_state(opaque)["paused"]
    store.record_webhook_events((echo,), require_message_provenance=True)
    assert store.get_automation_state(opaque)["revision"] == 1


def test_ack_is_delivery_evidence_never_customer_input(batching):
    adapter, *_ = batching
    raw = envelope("ignored", "ACK")
    recipient = raw["payload"]["from"]
    raw["event"] = "message.ack"
    raw["payload"].update(fromMe=True, to=recipient, id="true_" + recipient + "_ACK", ack=2)
    raw["payload"]["from"] = adapter.secondary
    event = adapter.receive(webhook_request(raw)).events[0]
    assert isinstance(event, DeliveryStatusReceived)
    assert event.status.value == "delivered"


def test_own_protocol_event_is_not_a_human_response_or_pause(batching):
    adapter, journal, store, *_ = batching
    raw = envelope("", "PROTOCOL")
    customer = raw["payload"]["from"]
    raw["event"] = "message.any"
    raw["payload"].update(fromMe=True, to=customer, id="true_" + customer + "_PROTOCOL")
    raw["payload"]["from"] = adapter.secondary
    raw["payload"]["_data"]["type"] = "protocol"
    result = adapter.observe(webhook_request(raw))
    assert result.batch.events == ()
    assert not result.disconnected
    store.record_webhook_events(result.batch.events, require_message_provenance=True)
    with store._connect() as c:
        assert c.execute("SELECT COUNT(*) FROM human_pause_effects").fetchone()[0] == 0


@pytest.mark.parametrize(
    "body",
    [
        "não quero mais receber mensagens",
        "Pare de me enviar mensagens!",
        "Por favor, me tire da lista.",
        "PARE\nObrigada",
        "Bom dia\r\n NÃO QUERO MAIS RECEBER MENSAGENS. \r\nObrigada.",
        "Por favor,\u00a0  pare de enviar mensagens!\u2028Grata.",
        "Oi\nSTOP!\n",
        "Não quero mais\nreceber mensagens.",
        "Cancelar mensagens, por favor!",
        "Não quero mais\nreceber mensagens.\nObrigada.",
        "Oi.\nPor favor,\nme tire\ndessa lista!\nObrigada",
        "Não\nquero\nmais\nreceber\nsuas\nmensagens\npor\nfavor\nGrata!",
        "Já respondi que não\nSTOP\nObrigada",
        "Já falei que não\nPare de me enviar mensagens!",
        "Para o atendimento não\nPor favor,\nme tire dessa lista.",
        "Não quero\nPARE!",
        "Não quero\nSTOP",
        "Não\nSTOP",
        "Não\nPor favor, STOP",
        "Não\nPor favor, não quero mais receber mensagens.",
        "Não\nPor favor,\nnão quero mais\nreceber mensagens.",
        "Obrigada\nPor favor, não quero\nreceber mensagens.",
        "Não\nNão quero mais\nreceber mensagens",
    ],
)
def test_natural_opt_out_is_recognized(body):
    assert is_waha_opt_out(body)


@pytest.mark.parametrize(
    "body",
    [
        "não quero agendar agora",
        "Parece bom.\nPreciso cancelar minha visita.",
        "Não quero parar\npode seguir",
        "Qual é o comando PARE?\nQuero remarcar.",
        "Oi\nQuero sair mais cedo",
        "Não quero\nparar",
        "Não\nquero\nparar\nObrigada.",
        "Não quero\ncancelar mensagens.",
        "Por favor, não\npare de me enviar mensagens",
        "Peço que não\npare de me enviar mensagens",
        "Peço que\nnão\npare de me enviar mensagens",
        "Peço que você não\npare de me enviar mensagens",
        "Espero que não\nme tire dessa lista",
        "Quero que você não\npare",
        "Peço que não\npor favor,\npare",
        "Por favor, não\nme tire dessa lista",
        "Não quero\npor favor,\ncancelar mensagens",
        "Eu não gostaria\nde\nsair",
        "Não\npare",
        "Não vou\ncancelar mensagens.",
    ],
)
def test_natural_opt_out_preserves_negation_and_changes_to_a_visit(body):
    assert not is_waha_opt_out(body)


def test_natural_opt_out_survives_every_wrapping_of_a_complete_request():
    from itertools import product

    words = [
        "Por",
        "favor,",
        "não",
        "quero",
        "mais",
        "receber",
        "suas",
        "mensagens",
        "por",
        "favor",
    ]
    for breaks in product((" ", "\n"), repeat=len(words) - 1):
        middle = words[0] + "".join(sep + word for sep, word in zip(breaks, words[1:], strict=True))
        for prefix in ("Já falei que não", "Não"):
            assert is_waha_opt_out(f"{prefix}\n{middle}.\nObrigada.")


def test_global_resume_does_not_release_human_conversation_pause(batching):
    adapter, journal, store, *_ = batching
    event = adapter.receive(webhook_request(envelope("oi", "PRESERVE"))).events[0]
    store.record_webhook_events((event,), require_message_provenance=True)
    with store._connect() as c:
        opaque = c.execute("SELECT opaque_id FROM conversation_operation_ids").fetchone()[0]
    state = store.get_automation_state(opaque)
    from uuid import uuid4

    store.change_automation(opaque, "pause", uuid4().hex, state["revision"], "human-operator")
    _change_core_pause(store, "pause")
    _change_core_pause(store, "resume")
    assert store.get_automation_state(opaque)["paused"]


def test_reviewed_handoff_release_keeps_manual_pause_and_suppressed_inbounds(batching):
    from uuid import uuid4

    adapter, _, store, *_ = batching

    def receive(identifier):
        event = adapter.receive(webhook_request(envelope("falar com a equipe", identifier))).events[
            0
        ]
        store.record_webhook_events((event,), require_message_provenance=True)
        return event

    claim = store.claim_generation(receive("HANDOFF-START"))
    assert store.complete_generation(
        inbound_message_id=claim.inbound_message_id,
        owner_token=claim.owner_token,
        reply_body="Vou chamar a equipe.",
        delivery_state=DeliveryState.PENDING,
        handoff_reason="explicit_human_request",
    )
    suppressed = store.claim_generation(receive("HANDOFF-SUPPRESSED"))
    assert not suppressed.acquired
    opaque = store.automation_identifier(claim.inbound_message_id)
    state = store.get_automation_state(opaque)
    store.change_automation(opaque, "pause", uuid4().hex, state["revision"], "operator")
    state = store.get_automation_state(opaque)
    for revision, episode in (
        (state["revision"] - 1, state["handoff_episode"]),
        (state["revision"], "0" * 64),
    ):
        with pytest.raises(ValueError, match="episode_conflict"):
            store.release_operational_handoff(opaque, revision, episode)
    result = store.release_operational_handoff(opaque, state["revision"], state["handoff_episode"])
    assert result["paused"] and not result["handoff_active"]
    assert result["handoff_episode"] is None
    assert not store.claim_generation(receive("HANDOFF-STILL-PAUSED")).acquired
    with store._connect() as c:
        assert (
            c.execute(
                "SELECT state FROM message_processing WHERE inbound_message_id=?",
                (suppressed.inbound_message_id,),
            ).fetchone()[0]
            == "suppressed"
        )


def test_versioned_context_pins_personality_and_approved_price_detail(tmp_path):
    configured = settings(tmp_path).model_copy(
        update={"salon_knowledge_versions_path": tmp_path / "versions.db"}
    )
    adapter, journal, store, knowledge, _, context, _ = build_waha_pipeline(configured)
    try:
        assert isinstance(context, VersionedContext)
        event = adapter.receive(
            webhook_request(envelope("Quanto é progressiva para cabelo longo?", "CTX"))
        ).events[0]
        store.record_webhook_events((event,), require_message_provenance=True)
        lifecycle = store.get_generation(
            provider="waha", provider_message_id=event.provider_message_id
        )
        snapshot = context.build(
            inbound_message_id=lifecycle.inbound_message_id, current_body=event.body
        )
        assert snapshot.knowledge_version == snapshot.personality_version == 1
        assert "objeções" in snapshot.personality_instructions
        assert "250,00" in next(
            f.statement for f in snapshot.knowledge if f.id == "precos-progressiva"
        )
        assert "270,00" not in next(
            f.statement for f in snapshot.knowledge if f.id == "precos-progressiva"
        )
    finally:
        journal.close()


def test_natural_opt_out_across_events_only_matches_a_new_instruction():
    from itertools import product

    from rj_studio_ai.providers.waha import continued_opt_out

    assert not continued_opt_out(["PARE"], "Amanhã às 10")
    assert not continued_opt_out(["Não quero", "mais"], "receber por e-mail")
    assert not continued_opt_out(
        ["Peço", "que", "não", "por", "favor", "pare de"], "me enviar mensagens"
    )
    assert not continued_opt_out(["Não vou", "cancelar"], "mensagens.")
    assert continued_opt_out(["Olá\nNão quero", "mais"], "receber\nsuas mensagens.\nObrigada!")
    words = [
        "Por",
        "favor,",
        "não",
        "quero",
        "mais",
        "receber",
        "suas",
        "mensagens",
        "por",
        "favor.",
    ]
    for split in product((True, False), repeat=len(words) - 1):
        parts = [words[0]]
        for new, word in zip(split, words[1:], strict=True):
            if new:
                parts.append(word)
            else:
                parts[-1] += " " + word
        assert any(
            is_waha_opt_out(part) or continued_opt_out(parts[:i], part)
            for i, part in enumerate(parts)
        )
