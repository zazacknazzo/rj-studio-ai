"""Synthetic dual-channel proof. No HTTP client reaches a network adapter."""

import hashlib
import hmac
import json
import os
from datetime import UTC, datetime, timedelta
from time import time

import httpx
import pytest
import test_ycloud_continuous as policy
import test_ycloud_live as live
from fastapi.testclient import TestClient

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.livia_local.company_store import Settings, configuration
from rj_studio_ai.providers.ycloud import YCloudAPI

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.fixture
def pair(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import gateway
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.store import PgStore
    from rj_studio_ai.livia_pg.studio import (
        IntegrationSettings,
        Published,
        integrations,
        migrate_studio,
    )

    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    stores = {}
    channels = {}
    now = datetime.now(UTC)
    build = gateway.create_ycloud_app
    models = {}

    def offline(settings, **kwargs):
        def exchange(request):
            if request.method == "GET":
                return httpx.Response(
                    200,
                    json={
                        "items": [
                            {
                                "phoneNumber": settings.ycloud_phone,
                                "wabaId": settings.ycloud_waba_id,
                                "status": "CONNECTED",
                                "isOnBizApp": True,
                            }
                        ]
                    },
                )
            api.sent.append(json.loads(request.content))
            return httpx.Response(200, json={"id": f"receipt-{len(api.sent)}", "status": "sent"})

        api = YCloudAPI("synthetic", client=httpx.Client(transport=httpx.MockTransport(exchange)))
        api.sent = []
        return build(settings, api=api, witness=live.Witness(), **kwargs)

    monkeypatch.setattr(gateway, "create_ycloud_app", offline)
    monkeypatch.setattr(
        "rj_studio_ai.waha_live.generator_from_settings",
        lambda settings: models.setdefault(settings.ycloud_phone, policy.Model()),
    )
    try:
        for i, key in enumerate("ABC", 1):
            folder = root / key
            folder.mkdir(mode=0o700)
            retired = folder / "provider/b1/control/provider-retired"
            retired.parent.mkdir(parents=True)
            retired.write_text("synthetic predecessor retired")
            data = {
                "ycloud_phone": f"+1555100000{i}",
                "ycloud_waba_id": "waba-" + key,
                "ycloud_participants": [live.CUSTOMER],
                "ycloud_webhook_secret": live.SECRET + key,
                "ycloud_api_key": "synthetic-" + key,
                "openai_api_key": "synthetic-" + key,
                "ycloud_witness_url": f"https://{key}.invalid",
                "ycloud_witness_runtime_key": "synthetic-runtime-" + key,
                "ycloud_witness_operator_key": "synthetic-operator-" + key,
                "ycloud_authorized_at": (now - timedelta(seconds=1)).isoformat(),
                "ycloud_authorized_until": (now + timedelta(minutes=29)).isoformat(),
                "waha_operator_token": live.OPERATOR + key,
                "waha_journal_key": "synthetic-journal-key-for-tests-only-" + key,
            }
            if key == "C":
                data["openai_api_key"] = ""
            config = folder / "channel.json"
            config.write_text(json.dumps(data))
            config.chmod(0o600)
            dsn = provision_db(folder, "studio", migrate_studio)
            store = stores[key] = PgStore(
                dsn, folder / "local", key, "simulation-" + key, Settings(**configuration()[key])
            )
            store.profile = Published(store, "Empresa " + key, True)
            store.running = True
            integrations(
                store, IntegrationSettings(model=True, whatsapp=True, audio=False, revision=1)
            )
        app = gateway.create_gateway(root, stores)
        channels = app.state.channels
        yield app, stores, models
    finally:
        for channel in channels.values():
            channel.state.store.close()
            channel.state.journal.close()
            channel.state.lease.close()
        for store in stores.values():
            store.close()
        with owner() as db:
            for key in "ABC":
                for role in ("studio", "channel"):
                    if not (root / key / ("db-" + role)).exists():
                        continue
                    ident = psycopg.sql.Identifier(credentials(root / key, role)[0])
                    db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
                    db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))


def test_two_channels_same_participant_and_replay(pair):
    from rj_studio_ai.livia_pg.studio import Change, Document, IntegrationSettings, integrations

    app, stores, models = pair
    channels = app.state.channels
    assert app.state.channel_status == {"A": "ready", "B": "ready", "C": "invalid"}
    client = TestClient(app)
    assert client.post("/ops/activate").status_code == 404

    def signed(key, raw):
        wire = json.dumps(raw).encode()
        stamp = str(int(time()))
        sig = hmac.new((live.SECRET + key).encode(), stamp.encode() + b"." + wire, hashlib.sha256)
        return client.post(
            "/webhooks/ycloud",
            content=wire,
            headers={
                "content-type": "application/json",
                "ycloud-signature": f"t={stamp},s={sig.hexdigest()}",
            },
        ).status_code

    for key, child in channels.items():
        assert not child.state.store.active()
        assert not child.state.store.pg.permitted(audio=True)
        headers = {"authorization": "Bearer " + live.OPERATOR + key}
        assert TestClient(child).post("/ops/activate", headers=headers).status_code == 200
    stores["A"].profile.change(
        "operator", Change(action="publish", revision=1, document=Document())
    )
    for key, child in channels.items():
        settings = child.state.store.settings
        assert settings.ycloud_operation_mode == "private"
        raw = live.event(
            to=settings.ycloud_phone,
            wabaId=settings.ycloud_waba_id,
            text={"body": "Qual o horário? " + key},
        )
        assert signed("B" if key == "A" else "A", raw) == 403
        assert signed(key, live.event(to=settings.ycloud_phone, wabaId="wrong")) == 403
        assert (
            signed(
                key,
                live.event(to=settings.ycloud_phone, wabaId=settings.ycloud_waba_id, type="audio"),
            )
            == 403
        )
        for changes in (
            {"from": "+15559990000"},
            {"sendTime": (settings.ycloud_authorized_at - timedelta(seconds=1)).isoformat()},
        ):
            rejected = live.event(
                identity="excluded",
                to=settings.ycloud_phone,
                wabaId=settings.ycloud_waba_id,
                **changes,
            )
            assert signed(key, rejected) == 403
        live.process_ready(child)
        assert not models[settings.ycloud_phone].calls
        assert not child.state.sender.api.sent
        assert signed(key, raw) == signed(key, raw) == 204
        live.process_ready(child)
        assert models[settings.ycloud_phone].calls == ["wamid.one"]
        with child.state.store._connect() as db:
            assert db.execute("SELECT body FROM messages WHERE direction='inbound'").fetchall() == [
                ("Qual o horário? " + key,)
            ]
            trace = db.execute("SELECT payload FROM livia_channel_traces").fetchone()
            assert json.loads(trace[0])["knowledge_version"] == (2 if key == "A" else 1)
        assert stores[key].view()["chats"] == []
    a, b = (channels[key].state for key in "AB")
    stores["A"].pause(True, stores["A"].admission())
    stores["A"].pause(False, stores["A"].admission())
    assert not a.store.active()
    assert OutboundDeliveryRunner(a.store, a.sender, 1, provider="ycloud").run_once() is None
    assert not a.sender.api.sent
    assert (
        OutboundDeliveryRunner(b.store, b.sender, 1, provider="ycloud").run_once().state.value
        == "accepted"
    )
    assert len(b.sender.api.sent) == 1
    integrations(
        stores["B"], IntegrationSettings(model=False, whatsapp=True, audio=False, revision=2)
    )
    assert not b.store.active()


def test_ambiguous_binding_rejects_both_sides(tmp_path, pair):
    from rj_studio_ai.livia_pg.gateway import create_gateway

    _, stores, _ = pair
    root = tmp_path / "private"
    path = root / "C/channel.json"
    data = json.loads(path.read_text())
    data["ycloud_phone"] = json.loads((root / "A/channel.json").read_text())["ycloud_phone"]
    path.write_text(json.dumps(data))
    blocked = create_gateway(root, {k: stores[k] for k in "AC"})
    assert blocked.state.channel_status == {"A": "ambiguous", "C": "ambiguous"}
    assert not blocked.state.channels


def test_private_window_and_destination(pair):
    from rj_studio_ai.livia_pg.gateway import _valid

    app, _, _ = pair
    s = app.state.channels["A"].state.store.settings
    assert _valid(s)
    assert not _valid(s.model_copy(update={"ycloud_participants": (live.CUSTOMER, live.SENDER)}))
    assert not _valid(
        s.model_copy(
            update={"ycloud_authorized_until": s.ycloud_authorized_at + timedelta(minutes=31)}
        )
    )


def test_private_third_call_and_model_error_close_gate(pair):
    from types import SimpleNamespace

    from rj_studio_ai.generation import GenerationFailure

    app, _, models = pair
    for key, child in app.state.channels.items():
        store = child.state.store
        gate = store.pg.gate
        assert gate.permitted()
        model = models[store.settings.ycloud_phone]
        if key == "A":
            journal = SimpleNamespace(calls=3, reserved_microusd=1)
            guarded = gate.guard_model(model, journal, store.settings)
            with pytest.raises(GenerationFailure):
                guarded.generate(None)
        else:
            journal = SimpleNamespace(calls=1, reserved_microusd=1)

            def fail(*args):
                raise TimeoutError

            guarded = gate.guard_model(SimpleNamespace(generate=fail), journal, store.settings)
            with pytest.raises(TimeoutError):
                guarded.generate(None)
        assert not gate.permitted()
        assert not model.calls
