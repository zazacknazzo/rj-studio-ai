"""Provider-neutral turn formation at the strict YCloud production seam."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from test_waha_b1 import envelope, settings
from test_waha_b1 import request as waha_request
from test_waha_operational_intelligence import BatchedStore
from test_ycloud_live import (
    OPERATOR,
    Generator,
    adapter,
    composition,
    event,
    process_ready,
    wire,
)

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.persistence import DeliveryState
from rj_studio_ai.waha_live import build_waha_pipeline
from rj_studio_ai.ycloud_live import create_ycloud_app

AUTH = {"Authorization": "Bearer " + OPERATOR}
FRAGMENTS = ("Oii, tudo bem?", "Queria uma progressiva", "Meu cabelo é longo", "Tenho luzes")


@pytest.fixture
def runtime(tmp_path):
    settings, app, generator, api = composition(tmp_path)
    assert TestClient(app).post("/ops/activate", headers=AUTH).status_code == 200
    yield settings, app, generator, api
    app.state.journal.close()
    app.state.lease.close()


def receive(app, body, identifier, *, at=None, customer=None):
    raw = event(identity=identifier, text={"body": body})
    if at is not None:
        # Canonical source times match receipt under the explicit test clock.
        source_time = at.isoformat()
        raw["createTime"] = source_time
        raw["whatsappInboundMessage"]["sendTime"] = source_time
    bridge = adapter()
    if at is not None:
        bridge.clock = lambda: at.timestamp()
    canonical = bridge.receive(wire(raw)).events[0]
    if customer:
        canonical = replace(canonical, customer_address=customer)
    app.state.store.record_webhook_events((canonical,), now=at, require_message_provenance=True)
    return canonical


def finish(app, inbound):
    claim = app.state.store.claim_generation(inbound)
    assert claim.acquired
    assert app.state.store.complete_generation(
        inbound_message_id=claim.inbound_message_id,
        owner_token=claim.owner_token,
        reply_body="Resposta sintética anterior.",
        delivery_state=DeliveryState.PENDING,
    )
    return claim


def outbound_message(claim):
    return OutboundMessage(
        claim.provider_channel_id,
        claim.recipient_address,
        claim.body,
        submission_key=claim.submission_key,
    )


@pytest.mark.parametrize("parts", [FRAGMENTS, FRAGMENTS + ("Na verdade, só o corte.",)])
def test_ycloud_batches_real_composition_once_and_preserves_originals(runtime, parts):
    _, app, generator, api = runtime
    now = datetime.now(UTC)
    originals = [receive(app, body, f"part-{i}", at=now) for i, body in enumerate(parts)]
    store = app.state.store
    assert store.list_pending_generations(now=now + timedelta(seconds=0.6)) == []
    assert not generator.contexts and not api.sent
    observed = []
    generate = generator.generate

    def capture(message, **kwargs):
        observed.append(message.body)
        return generate(message, **kwargs)

    generator.generate = capture
    assert process_ready(app) is not None
    delivery = OutboundDeliveryRunner(store, app.state.sender, 1, provider="ycloud").run_once()
    assert delivery.state is DeliveryState.ACCEPTED
    assert observed == ["\n".join(parts)]
    assert len(generator.contexts) == len(api.sent) == 1
    store.record_webhook_events(tuple(originals), require_message_provenance=True)
    assert process_ready(app) is None
    with store._connect() as c:
        assert [
            r[0] for r in c.execute("SELECT body FROM messages WHERE direction='inbound'")
        ] == list(parts)
        assert (
            c.execute("SELECT COUNT(DISTINCT leader_id) FROM waha_message_batches").fetchone()[0]
            == 1
        )
        assert (
            c.execute(
                "SELECT COUNT(*) FROM message_processing WHERE state='suppressed'"
            ).fetchone()[0]
            == len(parts) - 1
        )


def test_maximum_wait_bounds_fragments_and_restart_preserves_batch_without_replay(runtime):
    settings, app, _, api = runtime
    now = datetime.now(UTC)
    for i, body in enumerate(FRAGMENTS):
        receive(app, body, f"bounded-{i}", at=now + timedelta(seconds=i * 0.9))
    pending = app.state.store.list_pending_generations(now=now + timedelta(seconds=3))
    assert len(pending) == 1  # Last fragment has had only 300ms of quiet.
    leader = pending[0].inbound_message_id
    app.state.journal.close()
    app.state.lease.close()
    generator = Generator()
    reopened = create_ycloud_app(
        settings, witness=app.state.store.witness, generator=generator, api=api
    )
    try:
        assert not reopened.state.store.active()
        assert TestClient(reopened).post("/ops/activate", headers=AUTH).status_code == 200
        assert reopened.state.store.list_pending_generations() == []
        with reopened.state.store._connect() as c:
            members = c.execute(
                "SELECT m.body FROM waha_message_batches b JOIN messages m ON m.id=b.member_id "
                "WHERE b.leader_id=? ORDER BY b.position",
                (leader,),
            ).fetchall()
        assert [row[0] for row in members] == list(FRAGMENTS)
        receive(reopened, "Podemos continuar?", "after-restart", at=now + timedelta(seconds=4))
        reopened.state.store.list_pending_generations(now=now + timedelta(seconds=7))
        assert reopened.state.processing.run_once() is not None
        assert [turn.body for turn in generator.contexts[0].history] == list(FRAGMENTS)
    finally:
        reopened.state.journal.close()
        reopened.state.lease.close()


def test_concurrent_pollers_form_one_durable_batch(runtime):
    _, app, _, _ = runtime
    now = datetime.now(UTC)
    for i, body in enumerate(FRAGMENTS):
        receive(app, body, f"concurrent-{i}", at=now)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda _: app.state.store.list_pending_generations(now=now + timedelta(seconds=3)),
                range(2),
            )
        )
    assert all(len(result) == 1 for result in results)
    assert results[0][0].inbound_message_id == results[1][0].inbound_message_id
    with app.state.store._connect() as c:
        assert c.execute("SELECT COUNT(*) FROM waha_message_batches").fetchone()[0] == len(
            FRAGMENTS
        )


def test_arrival_during_generation_cancels_only_unsent_reply_and_keeps_context(runtime):
    _, app, _, api = runtime
    first = receive(app, "Quero progressiva", "generating-first")
    store = app.state.store
    claim = store.claim_generation(first)
    latest = receive(app, "Meu cabelo é longo e tenho luzes", "generating-latest")
    assert store.complete_generation(
        inbound_message_id=claim.inbound_message_id,
        owner_token=claim.owner_token,
        reply_body="Resposta superada ainda não enviada.",
        delivery_state=DeliveryState.PENDING,
    )
    cancelled = store.get_delivery_for_inbound(claim.inbound_message_id)
    assert cancelled.state is DeliveryState.CANCELLED and cancelled.first_submission_at is None
    assert not api.sent
    next_claim = store.claim_generation(latest)
    assert next_claim.acquired
    history = store.load_recent_context_history(
        inbound_message_id=next_claim.inbound_message_id,
        maximum_age=timedelta(days=1),
        maximum_messages=12,
    )
    assert [(r.direction, r.body) for r in history.records] == [("inbound", first.body)]


@pytest.mark.parametrize("submitted", [False, True])
def test_new_arrival_preserves_submission_authority_and_never_retries_unknown(runtime, submitted):
    _, app, _, api = runtime
    first = receive(app, "Quero progressiva", "claim-first")
    generated = finish(app, first)
    store = app.state.store
    claim = store.claim_next_delivery(provider="ycloud")
    message = outbound_message(claim)
    if submitted:
        assert store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )
    receive(app, "Meu cabelo é longo", "claim-latest")
    if not submitted:
        assert store.get_delivery(claim.delivery_id).state is DeliveryState.CANCELLED
        assert not store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )
        with store._connect() as c:
            row = c.execute(
                "SELECT outcome,submission_started_at FROM delivery_attempts"
            ).fetchone()
        assert tuple(row) == ("failed", None)
        assert not api.sent and not store.witness.consumed
    else:
        assert store.get_delivery(claim.delivery_id).state is DeliveryState.SENDING
        # An ambiguous result after the marker is durable and cannot be superseded.
        assert store.finalize_delivery(
            delivery_id=claim.delivery_id,
            owner_token=claim.owner_token,
            outcome=DeliveryState.UNKNOWN,
            safe_error_code="synthetic_ambiguous",
        )
        receive(app, "Outro detalhe", "claim-after-unknown")
        assert (
            store.get_delivery_for_inbound(generated.inbound_message_id).state
            is DeliveryState.UNKNOWN
        )
        assert process_ready(app) is None
        assert store.claim_next_delivery(provider="ycloud") is None


def test_later_turn_after_acceptance_does_not_cancel_prior_reply(runtime):
    _, app, _, _ = runtime
    first = receive(app, "Olá", "accepted-first")
    generated = finish(app, first)
    result = OutboundDeliveryRunner(
        app.state.store, app.state.sender, 1, provider="ycloud"
    ).run_once()
    assert result.state is DeliveryState.ACCEPTED
    receive(app, "Meu cabelo é longo", "accepted-next")
    assert (
        app.state.store.get_delivery_for_inbound(generated.inbound_message_id).state
        is DeliveryState.ACCEPTED
    )
    assert process_ready(app) is not None


def test_same_canonical_fragments_have_provider_parity_in_shared_component(runtime, tmp_path):
    _, app, _, _ = runtime
    now = datetime.now(UTC)
    parts = build_waha_pipeline(settings(tmp_path / "waha"), store_factory=BatchedStore)
    parts[1].change("resume")
    try:
        waha_adapter, _, store, *_ = parts
        for i, body in enumerate(FRAGMENTS):
            receive(app, body, f"parity-{i}", at=now)
            canonical = waha_adapter.receive(waha_request(envelope(body, f"parity-{i}"))).events[0]
            store.record_webhook_events((canonical,), now=now, require_message_provenance=True)
        bodies = []
        for selected in (app.state.store, store):
            pending = selected.list_pending_generations(now=now + timedelta(seconds=3))
            assert len(pending) == 1
            message = selected.load_recoverable_inbound_message(
                inbound_message_id=pending[0].inbound_message_id
            )
            bodies.append(selected.claim_generation(message).inbound_body)
        assert bodies == ["\n".join(FRAGMENTS)] * 2
    finally:
        parts[1].close()


@pytest.mark.parametrize("position", ["old", "inside", "equal", "later"])
def test_suppressed_event_needs_proof_it_follows_the_entire_turn(runtime, position):
    from test_ycloud_live import post

    _, app, generator, api = runtime
    client = TestClient(app)
    first = event(identity="question", text={"body": "Pode me ajudar?"})
    post(client, first).raise_for_status()
    last = first
    if position != "old":
        last = event(identity="detail", text={"body": "Tenho outra dúvida."})
        post(client, last).raise_for_status()
    assert process_ready(app) is not None
    delayed = event(identity="delayed", text={"body": "Uma correção."})
    if position == "old":
        # A current signature on a message older than the admission cutoff.
        source = datetime.fromisoformat(first["createTime"]) - timedelta(minutes=10)
        delayed["createTime"] = source.isoformat()
    else:
        client.post("/ops/pause", headers=AUTH).raise_for_status()
        source = datetime.fromisoformat(last["createTime"])
        if position == "inside":
            source -= timedelta(microseconds=1)
        if position == "later":
            source = datetime.fromisoformat(delayed["createTime"])
    delayed["whatsappInboundMessage"]["sendTime"] = source.isoformat()
    for _ in range(2):
        post(client, delayed).raise_for_status()
    with app.state.store._connect() as db:
        assert db.execute(
            "SELECT p.state FROM message_processing p JOIN messages m "
            "ON m.id=p.inbound_message_id WHERE m.provider_message_id='wamid.delayed'"
        ).fetchall() == [("suppressed",)]
        expected = "cancelled" if position == "later" else "pending"
        assert db.execute(
            "SELECT state,attempt_count,first_submission_at FROM outbound_deliveries"
        ).fetchall() == [(expected, 0, None)]
        assert db.execute("SELECT count(*) FROM waha_message_batches").fetchone() == (
            1 if position == "old" else 2,
        )
    assert len(generator.contexts) == 1 and not api.sent


def test_unproven_or_unrelated_suppressed_messages_cannot_cancel(runtime):
    _, app, _, api = runtime
    store = app.state.store
    first = receive(app, "Posso perguntar?", "current")
    generated = finish(app, first)
    TestClient(app).post("/ops/pause", headers=AUTH).raise_for_status()
    raw = event(identity="missing-source")
    message = adapter().receive(wire(raw)).events[0]
    missing = replace(message, metadata=replace(message.metadata, message_occurred_at=None))
    store.record_webhook_events((missing,), require_message_provenance=True)
    receive(app, "Outro assunto", "different", customer="+15550001000")
    assert (
        store.get_delivery_for_inbound(generated.inbound_message_id).state is DeliveryState.PENDING
    )
    assert not api.sent
