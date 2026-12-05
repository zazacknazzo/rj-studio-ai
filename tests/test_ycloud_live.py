import hashlib
import hmac
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import time

import httpx
import pytest
from fastapi.testclient import TestClient

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.generation import GeneratedReply
from rj_studio_ai.providers.base import (
    InvalidWebhookSignature,
    OutboundOutcomeUnknown,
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

    def consume(self, identity, digest):
        if identity in self.consumed:
            raise OutboundOutcomeUnknown("already_consumed")
        self.consumed.add(identity)

    def command(self, *args, **kwargs):
        return {"active": True}


@pytest.mark.parametrize("outcome", ["timeout", "500", "malformed", "accepted"])
def test_submission_is_never_repeated_after_any_external_attempt(outcome):
    calls = []

    def exchange(request):
        calls.append(request)
        assert request.headers["X-API-Key"] == "synthetic-key"
        assert json.loads(request.content)["externalId"] == "synthetic-intent"
        if outcome == "timeout":
            raise httpx.ReadTimeout("synthetic")
        if outcome == "500":
            return httpx.Response(500)
        if outcome == "malformed":
            return httpx.Response(200, json={})
        return httpx.Response(200, json={"id": "receipt", "status": "sent"})

    api = YCloudAPI("synthetic-key", client=httpx.Client(transport=httpx.MockTransport(exchange)))
    sender = YCloudSender(api, eligible=lambda _: True, witness=Witness())
    message = OutboundMessage(
        SENDER, CUSTOMER, "Resposta de teste", submission_key="synthetic-intent"
    )
    if outcome == "accepted":
        assert sender.send(message, timeout_seconds=1).provider_message_id == "receipt"
    else:
        with pytest.raises(OutboundOutcomeUnknown):
            sender.send(message, timeout_seconds=1)
    with pytest.raises(OutboundOutcomeUnknown):
        sender.send(message, timeout_seconds=1)
    assert len(calls) == 1


class Generator:
    def __init__(self):
        self.contexts = []

    def is_configured(self):
        return True

    def generate(self, message, *, context, remaining_budget):
        self.contexts.append(context)
        return GeneratedReply.from_reply_text("Resposta sintética com contexto.")


class API:
    def __init__(self):
        self.sent = []

    def account(self, *args):
        return {"connected": True, "coexistence": True}

    def request(self, method, path, **kwargs):
        self.sent.append(kwargs["payload"])
        return httpx.Response(200, json={"id": "out-" + str(len(self.sent)), "status": "sent"})


def composition(tmp_path):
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
    generator, api = Generator(), API()
    app = create_ycloud_app(settings, witness=Witness(), generator=generator, api=api)
    return settings, app, generator, api


def post(client, raw):
    request = wire(raw)
    return client.post(
        "/webhooks/ycloud",
        content=request.body,
        headers={**request.headers, "content-type": "application/json"},
    )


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
    app.state.processing.run_once()
    delivery = outbound.run_once()
    assert delivery.state.value == "accepted"
    assert len(api.sent) == 1 and api.sent[0]["externalId"]
    assert post(client, event("whatsapp.message.updated", identity="out-1")).status_code == 204
    assert post(client, event(identity="two")).status_code == 204
    app.state.processing.run_once()
    outbound.run_once()
    assert len(generator.contexts) == 2
    assert len(generator.contexts[1].history) >= 2
    assert generator.contexts[1].knowledge_version is not None
    assert post(client, event("whatsapp.smb.message.echoes", identity="manual")).status_code == 204
    assert post(client, event(identity="three")).status_code == 204
    app.state.processing.run_once()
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
    app.state.processing.run_once()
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
    restarted.state.processing.run_once()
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
