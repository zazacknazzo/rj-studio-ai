import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Event
from time import time
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.generation import GeneratedReply
from rj_studio_ai.persistence import DeliveryState, SqliteConversationStore
from rj_studio_ai.providers.base import (
    InvalidWebhookSignature,
    OutboundOutcomeUnknown,
    OutboundPermanentError,
    ProviderWebhookRequest,
)
from rj_studio_ai.providers.ycloud import YCloudAdapter, YCloudAPI, YCloudSender
from rj_studio_ai.ycloud_live import YCloudSettings, create_ycloud_app

SECRET = "synthetic-y-signature-secret-for-tests"
OPERATOR = "synthetic-operator-credential-for-tests"
SENDER, CUSTOMER, WABA = "+15550001111", "+15550002222", "synthetic-waba"


def event(kind="whatsapp.inbound_message.received", identity="one", **changes):
    now = datetime.now(UTC).isoformat()
    inbound = kind == "whatsapp.inbound_message.received"
    item = {
        "id": identity,
        "wamid": "wamid." + identity,
        "wabaId": WABA,
        "from": CUSTOMER if inbound else SENDER,
        "to": SENDER if inbound else CUSTOMER,
        "type": "text",
        "text": {"body": "Olá, gostaria de saber os horários."},
        "sendTime": now,
        "status": "delivered",
    }
    item.update(changes)
    return {
        "id": "evt-" + identity + "-" + kind,
        "type": kind,
        "createTime": now,
        "whatsappInboundMessage" if inbound else "whatsappMessage": item,
    }


def wire(raw, stamp=None):
    body = json.dumps(raw).encode()
    stamp = str(int(time()) if stamp is None else stamp)
    signature = hmac.new(SECRET.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return ProviderWebhookRequest(
        "POST",
        "https://example.test/webhooks/ycloud",
        {"ycloud-signature": f"t={stamp},s={signature}"},
        b"",
        "application/json",
        body,
    )


def adapter():
    return YCloudAdapter(secret=SECRET, sender=SENDER, waba_id=WABA, participants=[CUSTOMER])


@pytest.mark.parametrize("change", ["body", "old", "future", "duplicate_timestamp", "wrong"])
def test_authentication_rejects_invalid_raw_bytes_and_time(change):
    request = wire(event(), stamp=int(time()) - 301 if change == "old" else None)
    if change == "body":
        request = replace(request, body=request.body + b" ")
    elif change == "future":
        request = wire(event(), stamp=int(time()) + 301)
    elif change == "duplicate_timestamp":
        request.headers["ycloud-signature"] += ",t=1"
    elif change == "wrong":
        request.headers["ycloud-signature"] = "t=1,s=bad"
    with pytest.raises(InvalidWebhookSignature):
        adapter().receive(request)


def test_scope_history_and_modality_cannot_become_customer_input():
    for changes in (
        {"from": "+15550003333"},
        {"wabaId": "wrong"},
        {"type": "image"},
        {"sendTime": (datetime.now(UTC) - timedelta(days=2)).isoformat()},
    ):
        assert not adapter().receive(wire(event(**changes))).events
    assert adapter().receive(wire(event())).events[0].provider_message_id == "wamid.one"


class Witness:
    def __init__(self):
        self.consumed = set()
        self.digests = []
        self.after_consume = lambda: None

    def consume(self, identity, digest):
        if identity in self.consumed:
            raise OutboundOutcomeUnknown("already_consumed")
        self.consumed.add(identity)
        self.digests.append(digest)
        self.after_consume()

    def command(self, *args, **kwargs):
        return {"active": True}


@pytest.mark.parametrize("outcome", ["timeout", "500", "malformed", "accepted"])
def test_submission_is_never_repeated_after_any_external_attempt(tmp_path, outcome):
    calls = []

    def exchange(request):
        calls.append(request)
        assert request.headers["X-API-Key"] == "synthetic-key"
        assert json.loads(request.content)["externalId"] == message.submission_key
        assert hashlib.sha256(request.content).hexdigest() == app.state.store.witness.digests[-1]
        if outcome == "timeout":
            raise httpx.ReadTimeout("synthetic")
        if outcome == "500":
            return httpx.Response(500)
        if outcome == "malformed":
            return httpx.Response(200, json={})
        return httpx.Response(200, json={"id": "receipt", "status": "sent"})

    api = YCloudAPI("synthetic-key", client=httpx.Client(transport=httpx.MockTransport(exchange)))
    # Activate with the normal account fixture, then substitute only the HTTP client.
    _, app, _, _ = composition(tmp_path)
    try:
        claim, message = owned_delivery(app)
        app.state.sender.api = api
        assert app.state.store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )
        sender = app.state.sender
        if outcome == "accepted":
            assert sender.send(message, timeout_seconds=1).provider_message_id == "receipt"
        else:
            with pytest.raises(OutboundOutcomeUnknown):
                sender.send(message, timeout_seconds=1)
        with pytest.raises(OutboundPermanentError):
            sender.send(message, timeout_seconds=1)
        assert len(calls) == 1
    finally:
        app.state.journal.close()
        app.state.lease.close()


class Generator:
    def __init__(self):
        self.contexts = []

    def is_configured(self):
        return True

    def generate(self, message, *, context, remaining_budget):
        self.contexts.append(context)
        return GeneratedReply.from_reply_text("Resposta sintética com contexto.")


def API():
    sent = []

    def exchange(request):
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "phoneNumber": SENDER,
                            "wabaId": WABA,
                            "status": "CONNECTED",
                            "isOnBizApp": True,
                        }
                    ]
                },
            )
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"id": "out-" + str(len(sent)), "status": "sent"})

    api = YCloudAPI("synthetic-key", client=httpx.Client(transport=httpx.MockTransport(exchange)))
    api.sent = sent
    return api


def composition(
    tmp_path, *, settings_changes=None, witness=None, production_generator=False, budget_clock=None
):
    now = datetime.now(UTC)
    retired = tmp_path / "shared/b1/control/provider-retired"
    retired.parent.mkdir(parents=True)
    retired.write_text("synthetic predecessor paused and retired")
    settings = YCloudSettings(
        _env_file=None,
        ycloud_phone=SENDER,
        ycloud_waba_id=WABA,
        ycloud_participants=(CUSTOMER,),
        ycloud_webhook_secret=SECRET,
        ycloud_state=tmp_path / "state",
        ycloud_provider_root=tmp_path / "shared",
        ycloud_authorized_at=now - timedelta(seconds=1),
        ycloud_authorized_until=now + timedelta(minutes=59),
        waha_operator_token=OPERATOR,
        waha_journal_key="synthetic-journal-key-for-tests-only",
        salon_knowledge_versions_path=tmp_path / "intelligence.db",
        salon_knowledge_path=Path("knowledge/rj_studio.yaml").resolve(),
    )
    settings = settings.model_copy(update=settings_changes or {})
    generator, api = Generator(), API()
    app = create_ycloud_app(
        settings,
        witness=witness or Witness(),
        generator=None if production_generator else generator,
        api=api,
        budget_clock=budget_clock,
    )
    return settings, app, generator, api


def post(client, raw):
    request = wire(raw)
    return client.post(
        "/webhooks/ycloud",
        content=request.body,
        headers={**request.headers, "content-type": "application/json"},
    )


def process_ready(app):
    """Advance only the batching clock; exercise the unchanged production runner."""
    app.state.store.list_pending_generations(now=datetime.now(UTC) + timedelta(seconds=3))
    return app.state.processing.run_once()


def test_real_composition_dedup_memory_delivery_and_human_pause(tmp_path):
    settings, app, generator, api = composition(tmp_path)
    auth = {"Authorization": "Bearer " + OPERATOR}
    # Drive production runners deterministically without background timing.
    client = TestClient(app)
    outbound = OutboundDeliveryRunner(app.state.store, app.state.sender, 1, provider="ycloud")
    assert client.get("/ready").status_code == 401
    assert client.post("/ops/activate", headers=auth).status_code == 200
    inbound = event()
    assert post(client, inbound).status_code == 204
    assert post(client, inbound).status_code == 204
    process_ready(app)
    delivery = outbound.run_once()
    assert delivery.state.value == "accepted"
    assert len(api.sent) == 1 and api.sent[0]["externalId"]
    assert post(client, event("whatsapp.message.updated", identity="out-1")).status_code == 204
    assert post(client, event(identity="two")).status_code == 204
    process_ready(app)
    outbound.run_once()
    assert len(generator.contexts) == 2
    assert len(generator.contexts[1].history) >= 2
    assert generator.contexts[1].knowledge_version is not None
    assert post(client, event("whatsapp.smb.message.echoes", identity="manual")).status_code == 204
    assert post(client, event(identity="three")).status_code == 204
    process_ready(app)
    assert len(generator.contexts) == 2
    assert len(api.sent) == 2
    app.state.journal.close()
    app.state.lease.close()


def test_opt_out_and_paused_restart_preserve_evidence(tmp_path):
    settings, app, generator, api = composition(tmp_path)
    client = TestClient(app)
    auth = {"Authorization": "Bearer " + OPERATOR}
    client.post("/ops/activate", headers=auth)
    assert post(client, event(text={"body": "Pare de me enviar mensagens"})).status_code == 204
    process_ready(app)
    assert not generator.contexts and not api.sent
    # Release both lifetime resources explicitly because no lifespan was started.
    app.state.journal.close()
    app.state.lease.close()
    del client, app
    restarted = create_ycloud_app(settings, witness=Witness(), generator=Generator(), api=API())
    reopened = TestClient(restarted)
    assert reopened.get("/ready", headers=auth).json()["paused"]
    assert reopened.post("/ops/activate", headers=auth).status_code == 200
    assert post(reopened, event(identity="after-restart")).status_code == 204
    process_ready(restarted)
    assert not restarted.state.sender.api.sent
    restarted.state.journal.close()
    restarted.state.lease.close()


def test_provider_lease_refuses_another_live_runtime(tmp_path):
    settings, app, _, _ = composition(tmp_path)
    try:
        with pytest.raises(ValueError, match="another_provider_owns_egress"):
            create_ycloud_app(settings, witness=Witness(), generator=Generator(), api=API())
    finally:
        app.state.journal.close()
        app.state.lease.close()


def owned_delivery(app):
    client = TestClient(app)
    assert (
        client.post("/ops/activate", headers={"Authorization": "Bearer " + OPERATOR}).status_code
        == 200
    )
    assert post(client, event()).status_code == 204
    process_ready(app)
    claim = app.state.store.claim_next_delivery(provider="ycloud")
    assert claim is not None
    message = OutboundMessage(
        claim.provider_channel_id,
        claim.recipient_address,
        claim.body,
        submission_key=claim.submission_key,
    )
    return claim, message


def test_generic_store_cannot_authorize_ycloud(tmp_path):
    _, app, _, api = composition(tmp_path)
    try:
        claim, message = owned_delivery(app)
        assert not SqliteConversationStore.authorize_delivery_submission(
            app.state.store,
            delivery_id=claim.delivery_id,
            owner_token=claim.owner_token,
            message=message,
        )
        assert not api.sent
    finally:
        app.state.journal.close()
        app.state.lease.close()


def test_direct_sender_cannot_bypass_durable_authorization(tmp_path):
    _, app, _, api = composition(tmp_path)
    try:
        _, message = owned_delivery(app)
        with pytest.raises(OutboundPermanentError):
            app.state.sender.send(message, timeout_seconds=1)
        assert not api.sent
    finally:
        app.state.journal.close()
        app.state.lease.close()


def test_public_api_cannot_submit_without_the_gate():
    calls = []

    def exchange(request):
        calls.append(request)
        return httpx.Response(200, json={"id": "bypass"})

    api = YCloudAPI("synthetic", client=httpx.Client(transport=httpx.MockTransport(exchange)))
    with pytest.raises(OutboundPermanentError):
        api.request("POST", "whatsapp/messages/sendDirectly", payload={})
    assert not calls


@pytest.mark.parametrize("phase", ["authorization", "transport"])
@pytest.mark.parametrize(
    "change",
    [
        {"sender_address": "+15550009999"},
        {"recipient_address": "+15550009999"},
        {"body": "Conteúdo substituído"},
        {"submission_key": "another-intent"},
        {"submission_key": None},
    ],
)
def test_authorization_binds_every_message_field(tmp_path, phase, change):
    _, app, _, api = composition(tmp_path)
    try:
        claim, message = owned_delivery(app)
        altered = replace(message, **change)
        store = app.state.store
        if phase == "authorization":
            assert not store.authorize_delivery_submission(
                delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=altered
            )
        else:
            assert store.authorize_delivery_submission(
                delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
            )
        with pytest.raises(OutboundPermanentError):
            app.state.sender.send(altered, timeout_seconds=1)
        assert not api.sent and not store.witness.consumed
    finally:
        app.state.journal.close()
        app.state.lease.close()


def invalidate_submission(app, claim, change):
    store = app.state.store
    if change == "global_pause":
        app.state.journal.change("pause")
    elif change == "opt_out":
        app.state.journal.change("revoke", participant=CUSTOMER)
    elif change == "authorization_expired":
        store.settings.ycloud_authorized_until = datetime.now(UTC) - timedelta(seconds=1)
    elif change == "handoff":
        store.record_webhook_events(
            adapter().receive(wire(event("whatsapp.smb.message.echoes", identity="manual"))).events,
            require_message_provenance=True,
        )
    elif change in {"revision", "conversation_pause"}:
        opaque = store.automation_identifier(claim.inbound_message_id)
        control = store.get_automation_state(opaque)
        control = store.change_automation(
            opaque, "pause", uuid4().hex, control["revision"], "synthetic-operator"
        )
        if change == "revision":
            store.change_automation(
                opaque, "resume", uuid4().hex, control["revision"], "synthetic-operator"
            )
    elif change == "state":
        assert store.finalize_delivery(
            delivery_id=claim.delivery_id,
            owner_token=claim.owner_token,
            outcome=DeliveryState.UNKNOWN,
            safe_error_code="synthetic_unknown",
        )
    else:
        updates = {
            "owner": "UPDATE outbound_deliveries SET owner_token='stale'",
            "lease": "UPDATE outbound_deliveries SET lease_expires_at='2000-01-01T00:00:00+00:00'",
            "status_conflict": "UPDATE outbound_deliveries SET status_conflict=1",
            "window": "UPDATE inbound_event_receipts SET "
            "message_occurred_at='2000-01-01T00:00:00+00:00',"
            "occurred_at='2000-01-01T00:00:00+00:00'",
            "provenance": "DELETE FROM inbound_event_receipts",
        }
        with store._connect() as c:
            assert c.execute(updates[change]).rowcount >= 1


@pytest.mark.parametrize("phase", ["before_witness", "after_witness"])
@pytest.mark.parametrize(
    "change",
    [
        "global_pause",
        "opt_out",
        "authorization_expired",
        "handoff",
        "owner",
        "lease",
        "state",
        "revision",
        "conversation_pause",
        "status_conflict",
        "window",
        "provenance",
    ],
)
def test_transport_rechecks_policy_and_owner_before_http(tmp_path, phase, change):
    _, app, _, api = composition(tmp_path)
    try:
        claim, message = owned_delivery(app)
        store = app.state.store
        assert store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )
        if phase == "before_witness":
            invalidate_submission(app, claim, change)
        else:
            store.witness.after_consume = lambda: invalidate_submission(app, claim, change)
        with pytest.raises(OutboundPermanentError):
            app.state.sender.send(message, timeout_seconds=1)
        assert not api.sent
        assert len(store.witness.consumed) == (phase == "after_witness")
        with pytest.raises(OutboundPermanentError):
            app.state.sender.send(message, timeout_seconds=1)
    finally:
        app.state.journal.close()
        app.state.lease.close()


def test_legacy_and_alternate_compositions_are_closed(tmp_path):
    _, app, _, api = composition(tmp_path)
    try:
        store = app.state.store
        client = TestClient(app)
        client.post("/ops/activate", headers={"Authorization": "Bearer " + OPERATOR})
        incoming = adapter().receive(wire(event())).events[0]
        store.record_webhook_events((incoming,), require_message_provenance=True)
        generation = store.claim_generation(incoming)
        assert store.complete_generation(
            inbound_message_id=generation.inbound_message_id,
            owner_token=generation.owner_token,
            reply_body="Synthetic legacy reply",
            delivery_state=DeliveryState.ACCEPTED_LEGACY,
        )
        delivery = store.get_delivery_for_inbound(generation.inbound_message_id)
        message = OutboundMessage(
            SENDER, CUSTOMER, "Synthetic legacy reply", submission_key=delivery.submission_key
        )
        assert not store.authorize_legacy_reply(delivery_id=delivery.delivery_id)
        assert not SqliteConversationStore.authorize_legacy_reply(
            store, delivery_id=delivery.delivery_id
        )
        generic = SqliteConversationStore(tmp_path / "generic.db")
        with pytest.raises(ValueError, match="guarded_composition"):
            YCloudSender(api, store=generic)
        with pytest.raises(OutboundPermanentError, match="strict_store"):
            api.submit(message, store=generic, timeout=1)
        with pytest.raises(ValueError, match="same strict store"):
            OutboundDeliveryRunner(generic, app.state.sender, 1, provider="ycloud")
        with pytest.raises(ValueError, match="guarded sender"):
            OutboundDeliveryRunner(store, object(), 1, provider="ycloud")
        with pytest.raises(ValueError, match="YCloud delivery provider"):
            OutboundDeliveryRunner(store, app.state.sender, 1, provider="twilio")
        assert not api.sent
    finally:
        app.state.journal.close()
        app.state.lease.close()


def test_restart_discards_authorized_permit_and_preserves_attempt(tmp_path):
    settings, app, _, api = composition(tmp_path)
    claim, message = owned_delivery(app)
    assert app.state.store.authorize_delivery_submission(
        delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
    )
    witness = app.state.store.witness
    app.state.journal.close()
    app.state.lease.close()
    restarted = create_ycloud_app(settings, witness=witness, generator=Generator(), api=api)
    try:
        assert not restarted.state.store.active()
        assert restarted.state.store.get_delivery(claim.delivery_id).first_submission_at is not None
        with pytest.raises(OutboundPermanentError):
            restarted.state.sender.send(message, timeout_seconds=1)
        assert not api.sent and not witness.consumed
    finally:
        restarted.state.journal.close()
        restarted.state.lease.close()


def test_unknown_delivery_is_not_recovered_or_retried(tmp_path):
    _, app, _, api = composition(tmp_path)
    try:
        client = TestClient(app)
        client.post("/ops/activate", headers={"Authorization": "Bearer " + OPERATOR})
        post(client, event())
        process_ready(app)
        calls = []

        def exchange(request):
            calls.append(request)
            return httpx.Response(500)

        api.client = httpx.Client(transport=httpx.MockTransport(exchange))
        runner = OutboundDeliveryRunner(app.state.store, app.state.sender, 1)
        outcome = runner.run_once()
        assert outcome.state is DeliveryState.UNKNOWN
        assert runner.run_once() is None
        assert process_ready(app) is None
        assert len(calls) == 1
    finally:
        app.state.journal.close()
        app.state.lease.close()


def test_pause_can_commit_while_witness_is_answering(tmp_path):
    _, app, _, api = composition(tmp_path)
    answering, finish = Event(), Event()
    try:
        claim, message = owned_delivery(app)
        store = app.state.store
        assert store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )

        def delay():
            answering.set()
            assert finish.wait(3)

        store.witness.after_consume = delay
        with ThreadPoolExecutor(max_workers=1) as threads:
            sending = threads.submit(app.state.sender.send, message, timeout_seconds=1)
            try:
                assert answering.wait(3)
                app.state.journal.change("pause")
            finally:
                finish.set()
            with pytest.raises(OutboundPermanentError):
                sending.result(timeout=3)
        assert not api.sent
    finally:
        finish.set()
        app.state.journal.close()
        app.state.lease.close()


def test_witness_ambiguity_never_reaches_http_or_recreates_permit(tmp_path):
    _, app, _, api = composition(tmp_path)
    try:
        claim, message = owned_delivery(app)
        store = app.state.store
        assert store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )

        def ambiguous():
            raise OutboundOutcomeUnknown("synthetic_lost_witness_response")

        store.witness.after_consume = ambiguous
        with pytest.raises(OutboundOutcomeUnknown):
            app.state.sender.send(message, timeout_seconds=1)
        assert not store.authorize_delivery_submission(
            delivery_id=claim.delivery_id, owner_token=claim.owner_token, message=message
        )
        with pytest.raises(OutboundPermanentError):
            app.state.sender.send(message, timeout_seconds=1)
        assert not api.sent
    finally:
        app.state.journal.close()
        app.state.lease.close()
