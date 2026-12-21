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
def pair(tmp_path, monkeypatch, request):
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
        return build(
            settings,
            api=api,
            witness=policy.Witness()
            if settings.ycloud_operation_mode == "continuous"
            else live.Witness(),
            budget_clock=lambda: int(time() * 1000),
            **kwargs,
        )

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
            if key == "A" and getattr(request, "param", None) in ("continuous", "isolated"):
                if request.param == "isolated":
                    data["installation_id"] = "a" * 32
                data.update(
                    ycloud_operation_mode="continuous",
                    monthly_brl=30,
                    free_service_verified=True,
                    ycloud_authorized_at=(now - timedelta(hours=2)).isoformat(),
                    ycloud_authorized_until=(now - timedelta(minutes=95)).isoformat(),
                )
            if key == "A" and getattr(request, "param", None) == "native":
                data["allow_native_replies"] = True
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
            if data.get("monthly_brl"):
                from rj_studio_ai.livia_pg.studio import Budget, budget

                budget(store, Budget(revision=1, brl=data["monthly_brl"]))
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


@pytest.mark.parametrize("pair", ["continuous"], indirect=True)
def test_restricted_continuous(pair, monkeypatch):
    app, _, models = pair
    child = app.state.channels["A"]
    settings = child.state.store.settings
    ops = TestClient(child, headers={"Authorization": "Bearer " + settings.waha_operator_token})
    ready = ops.get("/ready").json()
    assert ops.post("/ops/activate").status_code == 409
    configured = ops.post(
        "/ops/continuous-policy",
        json=dict(
            confirmed_scope=ready["scope"],
            control_revision=ready["control_revision"],
            monthly_limit_brl=50,
            persistent_operation_authorized=True,
            acknowledge_joint_rollback=True,
        ),
    )
    assert configured.status_code == 200
    assert configured.json()["monthly_ai_budget"]["limit_microbrl"] == 30000000
    assert ops.post("/ops/activate").status_code == 200
    client = TestClient(app)

    def submit(i, **changes):
        raw = live.event(
            identity=str(i), to=settings.ycloud_phone, wabaId=settings.ycloud_waba_id, **changes
        )
        wire = json.dumps(raw).encode()
        stamp = str(int(time()))
        sig = hmac.new(
            settings.ycloud_webhook_secret.encode(), stamp.encode() + b"." + wire, hashlib.sha256
        )
        return client.post(
            "/webhooks/ycloud",
            content=wire,
            headers={
                "content-type": "application/json",
                "ycloud-signature": f"t={stamp},s={sig.hexdigest()}",
            },
        ).status_code

    assert submit(4, **{"from": "+15559990000"}) == 403
    assert submit(5, sendTime=(datetime.now(UTC) - timedelta(minutes=6)).isoformat()) == 403
    for i in range(3):
        assert submit(i) == 204
        live.process_ready(child)
        assert len(models[settings.ycloud_phone].calls) == i + 1
        assert (
            OutboundDeliveryRunner(child.state.store, child.state.sender, 1, provider="ycloud")
            .run_once()
            .state.value
            == "accepted"
        )
    from rj_studio_ai.livia_pg.operation import overview

    dashboard = overview(child)
    assert len(dashboard["messages"]) == 6 and dashboard["active"]
    assert dashboard["messages"][-1][-1] == "accepted"
    from rj_studio_ai.livia_pg import inbox, recovery

    company = pair[1]["A"]
    company.external_channel = child
    member = dict(company="A", role="reader")
    result = inbox.read(company, member, inbox.Query())
    assert len(result["items"]) == 1 and result["active"]
    history = inbox.read(company, member, inbox.Query(conversation=result["items"][0]["id"]))
    assert len(history["items"]) == 6 and history["items"][0]["delivery"] == "accepted"
    assert {m["author"] for m in history["items"]} == {"Lívia", "Cliente"}
    assert not history["suggestion"]
    state = child.state
    j = state.journal
    opt_in = dict(
        confirmed_scope=j.scope,
        control_revision=j.control_revision,
        enabled=True,
        automatic_recovery_authorized=True,
    )
    assert ops.post("/ops/continuity", json=opt_in).status_code == 409
    monkeypatch.setattr(recovery, "installation_matches", lambda store: True)
    assert ops.post("/ops/continuity", json=opt_in).status_code == 200
    witness = state.store.witness
    original = witness.command
    budget = j.monthly_budget_status()
    evidence = dict(
        revoked=False,
        models=j.calls,
        submissions=2,
        monthly_ai_budget=dict(
            period=budget["period"],
            reserved_microbrl=budget["reserved_microbrl"],
            submissions=3,
            models=3,
        ),
    )

    def command(action, **kwargs):
        response = original(action, **kwargs)
        if action == "status":
            response.update(evidence)
        return response

    monkeypatch.setattr(witness, "command", command)
    j.change("boot")
    state.continuity.tick()
    assert j.paused
    evidence["submissions"] = 3
    state.continuity.tick()
    assert not j.paused, state.continuity.last_error
    assert ops.post("/ops/pause").status_code == 200
    state.continuity.tick()
    assert j.paused and not j.continuity_desired
    assert submit(6) == 403
    from rj_studio_ai.livia_pg.operation import intervene, participant_control

    current = participant_control(state.store)
    assert current and not current["paused"]
    form = dict(current, operation="1" * 32)
    with pytest.raises(ValueError):
        intervene(state.store, "take", {**form, "conversation_id": "2" * 32}, "operator")
    assert intervene(state.store, "take", form, "operator")["paused"]
    with pytest.raises(ValueError):
        intervene(state.store, "return", form, "operator")
    updated = dict(participant_control(state.store), operation="3" * 32)
    assert not intervene(state.store, "return", updated, "operator")["paused"]
    assert j.paused

    # Test the operator route against the sealed PostgreSQL fixture, without transport.
    from uuid import uuid4

    from fastapi import HTTPException

    from rj_studio_ai.livia_pg.operation import reviewed_intervention

    with state.store._connect() as db:
        db.execute(
            "INSERT INTO conversation_handoffs VALUES (?,1,?,?,?,NULL)",
            (
                db.execute("SELECT id FROM conversations").fetchone()[0],
                uuid4().hex,
                "explicit_human_request",
                datetime.now(UTC).isoformat(),
            ),
        )
    actor = dict(member, role="operator", email="ana@local.test")
    query = inbox.Query(conversation=current["conversation_id"])
    assert "control" not in inbox.read(company, member, query, live=True)
    for expected in ("take", "resolve", "return"):
        view = inbox.read(company, actor, query, live=True)
        assert view["live_control"] and view["action"] == expected
        form = inbox.Intervention(
            conversation=query.conversation,
            operation=uuid4().hex,
            action=expected,
            confirmed=True,
            cursor=view["cursor"],
        )
        for who, change, expired, code in (
            (member, {}, False, 403),
            (actor, {"confirmed": False}, False, 409),
            (dict(actor, email="bia@local.test"), {}, False, 409),
            (actor, {}, True, 401),
            (actor, {"cursor": "0" * 64}, False, 409),
        ):
            with pytest.raises(HTTPException) as caught:
                reviewed_intervention(
                    company, who, form.model_copy(update=change), lambda value=expired: value
                )
            assert caught.value.status_code == code
        assert reviewed_intervention(company, actor, form, lambda: False)["applied"]
        with pytest.raises(HTTPException) as duplicate:
            reviewed_intervention(company, actor, form, lambda: False)
        assert duplicate.value.status_code == 409
        after = participant_control(state.store)
        assert after["paused"] == (expected != "return")
        assert after["handoff_active"] == (expected == "take")
    assert len(models[settings.ycloud_phone].calls) == 3
    assert j.paused


@pytest.mark.parametrize("pair", ["isolated"], indirect=True)
def test_isolated_approval_cannot_be_granted_by_panel(pair, monkeypatch):
    from rj_studio_ai.livia_pg import recovery

    child = pair[0].state.channels["A"]
    state = child.state
    s = state.store.settings
    ops = TestClient(child, headers={"Authorization": "Bearer " + s.waha_operator_token})
    ready = ops.get("/ready").json()
    form = dict(
        confirmed_scope=ready["scope"],
        control_revision=ready["control_revision"],
        monthly_limit_brl=30,
        persistent_operation_authorized=True,
        acknowledge_joint_rollback=True,
    )
    assert (
        ops.post("/ops/continuous-policy", json={**form, "monthly_limit_brl": 50}).status_code
        == 409
    )
    assert ops.post("/ops/continuous-policy", json=form).status_code == 200
    assert ops.post("/ops/activate").status_code == 409
    monkeypatch.setattr(recovery, "installation_matches", lambda store: True)
    witness = state.store.witness
    original = witness.command
    budget = state.journal.monthly_budget_status()
    evidence = dict(
        revoked=False,
        models=0,
        submissions=0,
        monthly_ai_budget=dict(
            period=budget["period"],
            limit_microbrl=30000000,
            reserved_microbrl=0,
            models=0,
            submissions=0,
        ),
    )

    def command(action, **kw):
        result = original(action, **kw)
        if action == "status":
            result.update(evidence)
        return result

    monkeypatch.setattr(witness, "command", command)
    assert ops.post("/ops/activate").status_code == 409
    evidence["service"] = dict(period=budget["period"], used=1000)
    assert ops.post("/ops/activate").status_code == 409
    evidence["service"]["used"] = 27
    s.free_service_verified = False
    assert ops.post("/ops/activate").status_code == 409
    s.free_service_verified = True
    s.recover_authorized = True
    assert ops.post("/ops/activate").status_code == 200
    assert ops.post("/ops/pause").status_code == 200
    assert not state.store.active()
    assert state.journal.continuity_enabled and not state.journal.continuity_desired


@pytest.mark.parametrize("pair", ["native"], indirect=True)
def test_native_approval_is_private_and_company_scoped(pair):
    from rj_studio_ai.livia_pg.studio import Change, Document, Voice

    app, stores, _ = pair
    doc = Document(personality=Voice(response_mode="llm", price_style="conversational"))
    for key, child in app.state.channels.items():
        profile = stores[key].profile
        profile.change("operator", Change(action="publish", revision=1, document=doc))
        assert profile.snapshot()["document"]["personality"]["response_mode"] == "constrained"
        snapshot = child.state.store.pg.get()
        assert snapshot["id"] == 2
        voice = snapshot["document"]["personality"]
        assert voice["response_mode"] == ("llm" if key == "A" else "constrained")
        assert voice["price_style"] == ("conversational" if key == "A" else "catalog")


@pytest.mark.parametrize("pair", ["isolated"], indirect=True)
def test_manual_reply(pair, monkeypatch):
    from uuid import uuid4

    from fastapi import HTTPException
    from pydantic import ValidationError

    from rj_studio_ai.livia_pg import inbox, manual, recovery
    from rj_studio_ai.livia_pg.operation import participant_control, reviewed_intervention

    app, companies, models = pair
    child = app.state.channels["A"]
    state = child.state
    company = companies["A"]
    company.external_channel = child
    s = state.store.settings
    ops = TestClient(child, headers={"Authorization": "Bearer " + s.waha_operator_token})
    ready = ops.get("/ready").json()
    assert (
        ops.post(
            "/ops/continuous-policy",
            json=dict(
                confirmed_scope=ready["scope"],
                control_revision=ready["control_revision"],
                monthly_limit_brl=30,
                persistent_operation_authorized=True,
                acknowledge_joint_rollback=True,
            ),
        ).status_code
        == 200
    )
    monkeypatch.setattr(recovery, "installation_matches", lambda store: True)
    witness = state.store.witness
    orig = witness.command
    journal = state.journal
    grants = []

    def command(action, **k):
        res = orig(action, **k)
        if action == "manual":
            assert (
                k["operator"]
                and k["scope"] == journal.scope
                and k["expected_submissions"] == len(grants)
            )
            assert k["identity"] not in grants
            grants.append(k["identity"])
        budget = journal.monthly_budget_status()
        res.update(
            manual_version=1,
            revoked=False,
            models=journal.calls,
            submissions=len(grants),
            service=dict(period=budget["period"], used=27),
            monthly_ai_budget=dict(
                period=budget["period"],
                models=journal.calls,
                submissions=len(grants),
                limit_microbrl=30000000,
                reserved_microbrl=budget["reserved_microbrl"],
            ),
        )
        return res

    monkeypatch.setattr(witness, "command", command)
    assert ops.post("/ops/activate").status_code == 200
    client = TestClient(app)

    def post(raw):
        body = json.dumps(raw).encode()
        stamp = str(int(time()))
        sig = hmac.new(
            s.ycloud_webhook_secret.encode(), stamp.encode() + b"." + body, hashlib.sha256
        ).hexdigest()
        assert (
            client.post(
                "/webhooks/ycloud",
                content=body,
                headers={
                    "content-type": "application/json",
                    "ycloud-signature": f"t={stamp},s={sig}",
                },
            ).status_code
            == 204
        )

    post(live.event(to=s.ycloud_phone, wabaId=s.ycloud_waba_id))
    actor = dict(email="ana@local.test", role="operator", company="A")
    ref = inbox.read(company, actor, inbox.Query(), live=True)["items"][0]["id"]

    def read(who=actor):
        return inbox.read(company, who, inbox.Query(conversation=ref), live=True)

    view = read()
    assert not view["can_reply"] and view["action"] == "take"
    take = inbox.Intervention(
        conversation=ref,
        action="take",
        confirmed=True,
        operation=uuid4().hex,
        cursor=view["cursor"],
    )
    reviewed_intervention(company, actor, take, lambda: False)
    view = read()
    assert view["can_reply"], view.get("reply_mode")
    assert not read(dict(actor, email="bia@local.test"))["can_reply"]
    assert "can_reply" not in read(dict(actor, role="reader"))
    form = manual.Reply(
        conversation=ref,
        cursor=view["cursor"],
        operation=uuid4().hex,
        confirmed=True,
        text="Olá, tudo bem?",
    )
    for extra in (
        dict(recipient="+15551110000"),
        dict(text="  "),
        dict(text="x" * 4001),
        dict(text="\x00"),
    ):
        with pytest.raises(ValidationError):
            manual.Reply(**(form.model_dump() | extra))
    for who, changes, expired in (
        (dict(actor, role="reader"), {}, False),
        (dict(actor, company="B"), {}, False),
        (dict(actor, email="bia@local.test"), {}, False),
        (actor, {}, True),
        (actor, dict(confirmed=False), False),
        (actor, dict(cursor="0" * 64), False),
        (actor, dict(conversation="0" * 32), False),
    ):
        with pytest.raises(HTTPException):
            manual.send(company, who, form.model_copy(update=changes), lambda value=expired: value)
    assert not grants and not state.sender.api.sent
    with monkeypatch.context() as ctx:
        ctx.setattr(state.store, "eligible", lambda message, *, manual=False: False)
        with pytest.raises(HTTPException):
            manual.send(company, actor, form, lambda: False)
    assert not grants
    result = manual.send(company, actor, form, lambda: False)
    assert manual.send(company, actor, form, lambda: False) == result
    assert len(grants) == len(state.sender.api.sent) == 1
    assert state.sender.api.sent[0]["to"] == live.CUSTOMER
    assert state.sender.api.sent[0]["text"]["body"] == form.text
    for changes in (dict(text="Outra"), dict(operation=uuid4().hex)):
        with pytest.raises(HTTPException):
            manual.send(company, actor, form.model_copy(update=changes), lambda: False)
    first = read()["items"][0]
    assert (
        first["author"] == "Equipe"
        and first["delivery"] == "accepted"
        and first["text"] == form.text
    )
    post(
        live.event(
            "whatsapp.message.updated",
            identity="receipt-1",
            wabaId=s.ycloud_waba_id,
            **{"from": s.ycloud_phone},
        )
    )
    assert read()["items"][0]["delivery"] == "delivered"
    post(
        live.event(
            "whatsapp.smb.message.echoes",
            identity="receipt-1",
            text={"body": form.text},
            wabaId=s.ycloud_waba_id,
            **{"from": s.ycloud_phone},
        )
    )
    assert len([m for m in read()["items"] if m["author"] == "Equipe"]) == 1
    assert read()["can_reply"]
    assert recovery.reconciled(state.store, command("status"))
    assert participant_control(state.store)["paused"]
    assert not journal.calls and not witness.models
    assert form.text not in journal.path.read_text()
    follow = form.model_copy(
        update=dict(cursor=read()["cursor"], operation=uuid4().hex, text="Segunda resposta")
    )

    def timeout(*args, **kw):
        raise httpx.ReadTimeout("synthetic")

    monkeypatch.setattr(state.sender.api, "_exchange", timeout)
    with pytest.raises(HTTPException) as failure:
        manual.send(company, actor, follow, lambda: False)
    assert failure.value.status_code == 503
    journal.refresh()
    assert not recovery.reconciled(state.store, command("status"))
    assert read()["blocked"] and not read()["can_reply"] and not read()["action"]
    assert participant_control(state.store)["unresolved_delivery"]
    with pytest.raises(HTTPException):
        manual.send(company, actor, follow, lambda: False)
    assert len(grants) == 2 and not journal.calls

    for identifier, text in (("unrelated", "changed"), ("receipt-2", follow.text)):
        post(
            live.event(
                "whatsapp.message.updated",
                identity=identifier,
                externalId=grants[-1],
                wabaId=s.ycloud_waba_id,
                text={"body": text},
                **{"from": s.ycloud_phone},
            )
        )
        assert read()["blocked"] == (text != follow.text)
    assert read()["items"][0]["text"] == follow.text
    assert read()["items"][0]["delivery"] == "delivered"
    assert recovery.reconciled(state.store, command("status"))
    assert manual.send(company, actor, follow, lambda: False)["applied"]
    assert len(grants) == 2 and not journal.calls
