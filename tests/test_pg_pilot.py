"""Isolated panel + gateway + signed local Worker. No external providers."""

import hashlib
import hmac
import json
import os
import secrets
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import monotonic, time
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
import test_ycloud_continuous as policy
import test_ycloud_live as live
from fastapi.testclient import TestClient
from test_supervised import A, B, C

pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_WORKER_TEST") != "1" or os.getenv("LIVIA_PG_TEST") != "1",
    reason="disposable PG + local workerd only",
)


def wait_for_one_budget_period(instant):
    """Local workerd and Python use wall time. Never backdate or skip an owner proof."""
    from zoneinfo import ZoneInfo

    local = instant.astimezone(ZoneInfo("America/Sao_Paulo"))
    first = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rollover = (first + timedelta(days=32)).replace(day=1)
    remaining = (rollover - local).total_seconds()
    # The proof needs five minutes plus the disposable Worker setup.
    return remaining + 2 if remaining < 360 else 0


def test_fixture_respects_budget_rollover():
    from rj_studio_ai.waha_monthly_budget import period

    for year, month in [(2027, 1), (2028, 3), (2027, 5)]:
        start = datetime(year, month, 1, 3, tzinfo=UTC)
        assert not wait_for_one_budget_period(start)
        assert not wait_for_one_budget_period(start - timedelta(minutes=7))
        for seconds in (1, 60, 298, 359):
            now = start - timedelta(seconds=seconds)
            delay = wait_for_one_budget_period(now)
            assert delay == seconds + 2
            after = int((now.timestamp() + delay) * 1000)
            assert period(after) == period(after + 360_000)


@pytest.fixture
def salon(tmp_path, monkeypatch, request):
    owner = getattr(request, "param", None) == "owner"
    if owner and (delay := wait_for_one_budget_period(datetime.now(UTC))):
        from time import sleep

        sleep(delay)
    single = owner or getattr(request, "param", None) == "single"
    import socket
    from contextlib import ExitStack

    import psycopg
    from inbox_lab import login

    from rj_studio_ai.livia_pg import app, cluster, gateway, pilot, recovery
    from rj_studio_ai.livia_pg.studio import Budget, IntegrationSettings, budget, integrations

    original_connect = socket.socket.connect

    def isolated_connect(sock, address):
        if sock.family in {socket.AF_INET, socket.AF_INET6} and address[0] not in {
            "127.0.0.1",
            "::1",
        }:
            raise AssertionError("nonlocal connection")
        return original_connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", isolated_connect)
    root = tmp_path / "accounts"
    folder = tmp_path / "channels"
    folder.mkdir(mode=0o700)
    pwd = secrets.token_urlsafe(25)
    serve = app.serve_gateway
    monkeypatch.setattr(app, "serve_gateway", lambda _, pumps: serve(None, pumps))
    monkeypatch.setattr(app, "ORIGIN", "http://127.0.0.1:59679")
    ui = app.create_app(root, channels=folder)
    lab = SimpleNamespace(sent=[], model=policy.Model(), offline=False, password=pwd, ui=ui)
    monkeypatch.setattr("rj_studio_ai.waha_live.generator_from_settings", lambda _: lab.model)

    def transport(req):
        if req.method == "GET":
            return httpx.Response(
                200,
                json=dict(
                    items=[
                        dict(
                            phoneNumber=live.SENDER,
                            wabaId=live.WABA,
                            status="CONNECTED",
                            isOnBizApp=True,
                        )
                    ]
                ),
            )
        wire = json.loads(req.content)
        lab.sent.append(wire)
        if lab.offline:
            raise httpx.ReadTimeout("synthetic")
        return httpx.Response(
            200, json=dict(**wire, id=f"out-{len(lab.sent)}", status="sent", wabaId=live.WABA)
        )

    original = gateway.create_ycloud_app

    def build(s, **kw):
        return original(
            s,
            budget_clock=lambda: int(time() * 1000),
            api=live.YCloudAPI(
                "synthetic", client=httpx.Client(transport=httpx.MockTransport(transport))
            ),
            **kw,
        )

    monkeypatch.setattr(gateway, "create_ycloud_app", build)
    approval = tmp_path / "proof"
    approval.mkdir(mode=0o700)
    monkeypatch.setattr(recovery, "Path", lambda _: approval)
    try:
        with ExitStack() as stack:
            panel = lab.panel = stack.enter_context(
                TestClient(ui, base_url=app.ORIGIN, headers={"Origin": app.ORIGIN})
            )
            login(panel, *(root / "admin.txt").read_text().splitlines())
            assert (
                panel.post(
                    "/api/admin/company",
                    json=dict(name="Aurora", paused=False, limit=10, summary=False),
                ).status_code
                == 200
            )
            key = next(iter(ui.state.pumps))
            for who in ("ana", "bia"):
                assert (
                    panel.post(
                        "/api/admin/user",
                        json=dict(
                            email=who + "@aurora.test",
                            company=key,
                            role="operator",
                            active=True,
                            password=pwd,
                        ),
                    ).status_code
                    == 200
                )
            login(panel, "ana@aurora.test", pwd)
            company = ui.state.pumps[key].store
            budget(company, Budget(revision=1, brl=30))
            integrations(
                company, IntegrationSettings(model=True, whatsapp=True, audio=False, revision=1)
            )
            now = datetime.now(UTC)
            path = folder / key
            path.mkdir(mode=0o700)
            retired = path / "provider/b1/control/provider-retired"
            retired.parent.mkdir(parents=True)
            retired.touch()
            config = lab.config = path / "channel.json"
            config.write_text(
                json.dumps(
                    dict(
                        **(
                            {"v2_manager": "ana@aurora.test", "v2_schedule": request.param}
                            if getattr(request, "param", None) in ("internal", "external")
                            else {}
                        ),
                        supervised_pilot=not single,
                        installation_id="a" * 32,
                        monthly_brl=30,
                        free_service_verified=True,
                        ycloud_operation_mode="continuous",
                        ycloud_phone=live.SENDER,
                        ycloud_waba_id=live.WABA,
                        ycloud_participants=[A] if single else [A, B, C],
                        ycloud_webhook_secret=live.SECRET,
                        ycloud_api_key="synthetic",
                        openai_api_key="synthetic",
                        ycloud_witness_url="https://local.invalid/command",
                        ycloud_witness_runtime_key="synthetic-runtime",
                        ycloud_witness_operator_key="synthetic-op",
                        ycloud_authorized_at=now.isoformat(),
                        ycloud_authorized_until=(now + timedelta(minutes=29)).isoformat(),
                        waha_operator_token=live.OPERATOR,
                        waha_journal_key="s" * 40,
                    )
                )
            )
            config.chmod(0o600)
            bridge = stack.enter_context(
                subprocess.Popen(
                    ["node", "infra/waha-authority/test/pilot-bridge.mjs"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                )
            )
            lock = Lock()

            def exchange(obj):
                with lock:
                    print(json.dumps(obj), file=bridge.stdin, flush=True)
                    return json.loads(bridge.stdout.readline())

            def local(client, url, *, content, headers, **kw):
                assert url == "https://local.invalid/command"
                result = exchange(dict(body=content.decode(), headers=headers))
                return httpx.Response(result["status"], content=result["body"])

            import rj_studio_ai.ycloud_live as runtime

            class Isolated(httpx.Client):
                post = local

            monkeypatch.setattr(
                runtime, "httpx", SimpleNamespace(Client=Isolated, HTTPError=httpx.HTTPError)
            )

            def boot(company=company):
                front = gateway.create_gateway(folder, {key: company})
                assert front.state.channel_status[key] == "ready"
                child = lab.child = company.external_channel = front.state.channels[key]
                lab.client = TestClient(front)
                state = lab.state = child.state
                for resource in (state.lease, state.journal, state.store):
                    stack.callback(resource.close)
                lab.ops = TestClient(child, headers={"Authorization": "Bearer " + live.OPERATOR})

            boot()
            lab.boot = boot
            j = lab.state.journal
            s = lab.state.store.settings
            exchange(
                dict(
                    INSTALLATION_ID=s.installation_id,
                    INSTALLATION_SCOPE=j.scope,
                    COMPANY_BRL="30",
                    **(
                        {
                            "OWNER_PARTICIPANT": pilot.participant(j.scope, A),
                            "GUEST_PARTICIPANT": pilot.participant(j.scope, B),
                            "GUEST_UNTIL_MS": "1999999999999",
                        }
                        if owner
                        else {}
                    ),
                    **({} if single else {"PILOT_ROSTER": json.dumps(pilot.roster(s, j.scope))}),
                    RUNTIME_KEY=s.ycloud_witness_runtime_key,
                    OPERATOR_KEY=s.ycloud_witness_operator_key,
                )
            )
            assert (
                lab.ops.post(
                    "/ops/continuous-policy",
                    json=dict(
                        confirmed_scope=j.scope,
                        control_revision=j.control_revision,
                        monthly_limit_brl=30,
                        persistent_operation_authorized=True,
                        acknowledge_joint_rollback=True,
                    ),
                ).status_code
                == 200
            )
            witness = lab.state.store.witness
            status = witness.command("status")
            witness.command(
                "bind_service_allowance",
                operator=True,
                expected_revision=status["revision"],
                period=status["monthly_ai_budget"]["period"],
                used=21,
                policy_id=witness.policy_id,
            )
            assert lab.ops.post("/ops/activate").status_code == 409
            proof = lab.proof = approval / j.scope
            proof.write_text(f"{witness.policy_id}:30000000")
            proof.chmod(0o600)
            if not owner:
                assert lab.ops.post("/ops/activate").status_code == 200
            else:
                lab.stack = stack
                lab.rebind = lambda value: exchange(dict(testOwnerBinding=value))
            lab.close = stack.close
            lab.events = {}
            yield lab
    finally:
        with cluster.owner() as db:
            for base in [root, tmp_path / "owner", *folder.iterdir()]:
                for entry in base.glob("db-*"):
                    name, _ = cluster.credentials(base, entry.name[3:])
                    ident = psycopg.sql.Identifier(name)
                    for kind in ("DATABASE", "ROLE"):
                        db.execute(psycopg.sql.SQL("DROP " + kind + " {}").format(ident))


def post(lab, person, identity, body, kind="inbound_message.received", **extra):
    field = "from" if kind == "inbound_message.received" else "to"
    raw = live.event(
        "whatsapp." + kind, identity=identity, text={"body": body}, **{field: person}, **extra
    )
    if kind == "inbound_message.received":
        raw = lab.events.setdefault((person, identity, body), raw)
    data = json.dumps(raw).encode()
    stamp = str(int(time()))
    sig = hmac.new(live.SECRET.encode(), stamp.encode() + b"." + data, hashlib.sha256).hexdigest()
    return lab.client.post(
        "/webhooks/ycloud",
        content=data,
        headers={"content-type": "application/json", "ycloud-signature": f"t={stamp},s={sig}"},
    ).status_code


def drain(lab, n):
    from rj_studio_ai.delivery import OutboundDeliveryRunner

    runner = OutboundDeliveryRunner(lab.state.store, lab.state.sender, 1, provider="ycloud")
    for _ in range(n):
        live.process_ready(lab.child)
        runner.run_once()


def read(lab, **q):
    response = lab.panel.post("/api/inbox", json=q)
    assert response.status_code == 200
    return response.json()


def test_shift(salon):
    lab = salon
    histories = {}
    generate = lab.model.generate

    def observe(message, **kw):
        histories[message.provider_message_id] = [turn.body for turn in kw["context"].history]
        return generate(message, **kw)

    lab.model.generate = observe
    jobs = [
        (A, "a", "Quanto custa o corte?"),
        (B, "b", "Fazem luzes?"),
        (C, "c", "Vi o preço da escova."),
    ]
    start = monotonic()
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(lambda args: post(lab, *args), jobs + [jobs[0]])) == [204] * 4
    assert post(lab, "+15551239999", "out", "Sem convite") == 204
    assert read(lab)["total"] == 3
    drain(lab, 3)
    print("3 contacts", monotonic() - start, len(lab.sent), len(lab.model.calls))
    assert sorted(item["to"] for item in lab.sent) == sorted([A, B, C])
    refs = {}
    for who, _, text in jobs:
        ref = refs[who] = read(lab, search=text)["items"][0]["id"]
        view = read(lab, conversation=ref)
        assert [m["text"] for m in view["items"] if m["author"] == "Cliente"] == [text]
    assert post(lab, B, "phone", "Eu assumo.", "smb.message.echoes") == 204
    assert read(lab, conversation=refs[B])["chat"]["paused"]
    assert not read(lab, conversation=refs[A])["chat"]["paused"]
    assert post(lab, B, "more", "E o horário?") == 204
    assert post(lab, A, "topic", "Agora queria saber de coloração.") == 204
    drain(lab, 2)
    assert len(lab.sent) == 4 and lab.sent[-1]["to"] == A
    history = histories["wamid.topic"]
    assert jobs[0][2] in history
    assert not set(history).intersection({jobs[1][2], jobs[2][2], "Eu assumo.", "E o horário?"})
    assert lab.panel.post("/api/real/return", json={}).status_code == 409

    def action(who, kind):
        view = read(lab, conversation=refs[who])
        assert view["action"] == kind
        assert (
            lab.panel.post(
                "/api/real/inbox/action",
                json=dict(
                    action=kind,
                    conversation=refs[who],
                    cursor=view["cursor"],
                    confirmed=True,
                    operation=uuid4().hex,
                ),
            ).status_code
            == 200
        )

    from inbox_lab import login

    action(B, "take")
    login(lab.panel, "bia@aurora.test", lab.password)
    other = read(lab, conversation=refs[B])
    assert not other["can_reply"] and not other["action"]
    denied = dict(
        conversation=refs[B], confirmed=True, cursor=other["cursor"], operation=uuid4().hex
    )
    for route, extra in [("action", {"action": "return"}), ("reply", {"text": "Teste"})]:
        assert lab.panel.post("/api/real/inbox/" + route, json=denied | extra).status_code == 409
    login(lab.panel, "ana@aurora.test", lab.password)
    view = read(lab, conversation=refs[B])
    assert view["can_reply"]
    form = dict(
        conversation=refs[B],
        cursor=view["cursor"],
        confirmed=True,
        operation=uuid4().hex,
        text="Vou verificar o horário.",
    )
    reply = "/api/real/inbox/reply"
    assert lab.panel.post(reply, json=dict(form, conversation=refs[A])).status_code == 409
    for _ in range(2):
        assert lab.panel.post(reply, json=form).status_code == 200
    assert len(lab.sent) == 5 and lab.sent[-1]["to"] == B
    assert post(lab, A, "out-5", form["text"], "message.updated") == 409
    assert post(lab, B, "out-5", form["text"], "message.updated") == 204
    assert post(lab, B, "out-5", form["text"], "smb.message.echoes") == 204
    assert post(lab, B, "early", "Antecipado", "message.updated") == 503
    action(B, "return")
    drain(lab, 1)
    assert len(lab.sent) == 5
    assert post(lab, B, "new", "Posso ir sábado?") == 204
    drain(lab, 1)
    assert len(lab.sent) == 6 and lab.sent[-1]["to"] == B


def test_browser(salon):
    from threading import Thread
    from time import sleep

    import uvicorn

    lab = salon
    for person, text in [(A, "Corte"), (B, "Quanto são as mechas?"), (C, "Escova")]:
        assert post(lab, person, text[:3], text) == 204
    server = uvicorn.Server(
        uvicorn.Config(
            lab.ui,
            host="127.0.0.1",
            port=59679,
            lifespan="off",
            access_log=False,
            proxy_headers=False,
        )
    )
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            sleep(0.05)
        assert server.started
        subprocess.run(
            ["node", "checks/livia/pilot-shift.cjs"],
            input=lab.password,
            text=True,
            check=True,
            timeout=55,
        )
        assert [wire["to"] for wire in lab.sent] == [B]
    finally:
        server.should_exit = True
        thread.join(10)


def test_restart(salon):
    lab = salon
    assert post(lab, A, "before", "Escova") == 204
    drain(lab, 1)
    assert len(lab.sent) == 1
    assert post(lab, B, "waiting", "Luzes") == 204
    assert lab.ops.post("/ops/pause").status_code == 200
    assert post(lab, A, "revoke", "PARE") == 204
    assert post(lab, C, "paused", "Coloração") == 204
    cost = lab.state.journal.monthly_budget_status()["reserved_microbrl"]
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()
    lab.boot()
    assert lab.state.journal.paused and not lab.state.store.active()
    assert lab.state.journal.monthly_budget_status()["reserved_microbrl"] == cost > 0
    assert lab.ops.post("/ops/activate").status_code == 200
    assert not lab.state.journal.permits_generation(A)
    assert lab.state.journal.permits_generation(B)
    assert post(lab, A, "later", "Corte") == 204
    assert post(lab, B, "waiting", "Luzes") == 204
    assert post(lab, C, "paused", "Coloração") == 204
    drain(lab, 2)
    assert len(lab.sent) == 1
    assert post(lab, C, "after", "Preço da escova") == 204
    drain(lab, 1)
    assert [w["to"] for w in lab.sent] == [A, C]
    revoked = read(lab, search="Escova")["items"]
    a = next(item for item in revoked if item["name"].endswith("2222"))
    assert not a["automatic"] and not read(lab, conversation=a["id"])["chat"]["automatic"]
    assert all(item["id"] != a["id"] for item in read(lab, view="auto")["items"])
    assert any(item["name"].endswith("3333") for item in read(lab, view="auto")["items"])
    lab.proof.unlink()
    assert not lab.state.store.active()
    assert post(lab, C, "removed", "Olá") == 503


def test_timeout(salon):
    lab = salon
    assert post(lab, A, "before", "Quanto custa?") == 204
    lab.offline = True
    drain(lab, 1)
    assert len(lab.sent) == 1
    lab.offline = False
    assert post(lab, B, "new", "E a escova?") == 204
    drain(lab, 2)
    assert len(lab.sent) == 1 and len(lab.model.calls) == 1
    assert not read(lab)["active"]
    assert lab.ops.post("/ops/pause").status_code == 200
    assert lab.ops.post("/ops/activate").status_code == 409


def test_concurrent_reservation(salon, monkeypatch):
    from threading import Event

    lab = salon
    entered = Event()
    release = Event()
    witness = lab.state.store.witness
    command = witness.command

    def delayed(action, **kw):
        if action == "model":
            entered.set()
            assert release.wait(10)
        return command(action, **kw)

    monkeypatch.setattr(witness, "command", delayed)
    assert post(lab, A, "one", "Escova") == 204
    with ThreadPoolExecutor(2) as pool:
        future = pool.submit(drain, lab, 1)
        assert entered.wait(5)
        second = pool.submit(post, lab, B, "two", "Corte")
        try:
            assert second.result(timeout=3) == 503
            assert not lab.sent
        finally:
            release.set()
        future.result()
    assert post(lab, B, "two", "Corte") == 204
    drain(lab, 1)
    assert [w["to"] for w in lab.sent] == [A, B]


def test_repeated_shift(salon):
    from statistics import median

    lab = salon
    samples = []
    waits = []
    counts = []
    for i in range(10):
        start = monotonic()
        with ThreadPoolExecutor(3) as pool:
            work = [
                pool.submit(post, lab, p, f"turn-{i}-{k}", f"{subject} opção {i}")
                for k, (p, subject) in enumerate([(A, "Corte"), (B, "Mechas"), (C, "Escova")])
            ]
            assert [job.result() for job in work] == [204] * 3
        waits.append(monotonic() - start)
        with lab.state.store._connect() as db:
            counts.append(
                db.execute(
                    "SELECT count(*) FROM message_processing "
                    "WHERE state IN ('processing','retryable')"
                ).fetchone()[0]
            )
        drain(lab, 3)
        samples.append(monotonic() - start)
        assert sorted(item["to"] for item in lab.sent[-3:]) == sorted([A, B, C])
        assert len(lab.sent) == 3 * (i + 1)
    assert len({w["externalId"] for w in lab.sent}) == 30
    assert len(lab.model.calls) == 30
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT count(*) FROM outbound_deliveries WHERE state!='accepted'"
        ).fetchone() == (0,)
    print(
        "batches",
        len(samples),
        "queue",
        max(counts),
        "ack median/max",
        median(waits),
        max(waits),
        "batch median/max",
        median(samples),
        max(samples),
        "reserved",
        lab.state.journal.monthly_budget_status()["reserved_microbrl"],
    )


def test_pause_during_grant(salon, monkeypatch):
    lab = salon
    witness = lab.state.store.witness
    command = witness.command

    def paused(action, **kw):
        response = command(action, **kw)
        if action == "model":
            assert post(lab, A, "phone", "Já respondi", "smb.message.echoes") == 204
        return response

    monkeypatch.setattr(witness, "command", paused)
    assert post(lab, A, "one", "Escova") == 204
    drain(lab, 1)
    assert not lab.model.calls and not lab.sent
    assert read(lab)["items"][0]["paused"]


def test_signed_recovery_never_replays(salon):
    lab = salon
    assert post(lab, A, "one", "Qual o valor?") == 204
    ref = read(lab)["items"][0]["id"]
    view = read(lab, conversation=ref)
    action = dict(
        conversation=ref,
        cursor=view["cursor"],
        operation=uuid4().hex,
        confirmed=True,
        action="take",
    )
    assert lab.panel.post("/api/real/inbox/action", json=action).status_code == 200
    form = dict(
        conversation=ref,
        cursor=read(lab, conversation=ref)["cursor"],
        operation=uuid4().hex,
        confirmed=True,
        text="Vou consultar a equipe.",
    )
    lab.offline = True
    reply = "/api/real/inbox/reply"
    assert lab.panel.post(reply, json=form).status_code == 503
    lab.offline = False
    assert lab.panel.post(reply, json=form).status_code == 409
    assert post(lab, B, "two", "Mechas") == 204
    key = lab.sent[0]["externalId"]
    assert post(lab, B, "out-1", form["text"], "message.updated", externalId=key) == 503
    assert not read(lab)["active"]
    assert post(lab, A, "out-1", form["text"], "message.updated", externalId=key) == 204
    assert read(lab)["active"]
    assert lab.panel.post(reply, json=form).status_code == 200
    drain(lab, 2)
    assert not lab.model.calls and len(lab.sent) == 1
    assert post(lab, B, "three", "Corte") == 204
    drain(lab, 1)
    assert len(lab.sent) == 2 and lab.sent[-1]["to"] == B


def test_model_timeout_and_authority_loss(salon, monkeypatch):
    from test_ycloud_continuity import timeout_metric

    from rj_studio_ai.generation import GenerationTimeout
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    lab = salon

    def timeout(*args, **kwargs):
        raise GenerationTimeout("provider_timeout", timeout_metric())

    with monkeypatch.context() as patch:
        patch.setattr(lab.model, "generate", timeout)
        assert post(lab, A, "timeout", "Oi") == 204
        drain(lab, 1)
    assert len(lab.sent) == 1 and "instabilidade" in lab.sent[0]["text"]["body"]
    assert lab.state.journal.monthly_budget_status()["reserved_microbrl"] > 0

    def unavailable(*args, **kwargs):
        raise OutboundOutcomeUnknown("offline")

    with monkeypatch.context() as patch:
        patch.setattr(lab.state.store.witness, "command", unavailable)
        assert post(lab, C, "offline", "Posso agendar?") == 204
        drain(lab, 1)
    assert len(lab.sent) == 1 and not lab.model.calls


def test_background_and_monitor(salon, monkeypatch):
    from time import sleep

    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    lab = salon
    path = "/api/real/inbox/check"

    def check():
        for _ in range(15):
            result = lab.panel.post(path, json={})
            if result.status_code != 503:
                break
            sleep(0.1)
        assert result.status_code == 200
        return result.json()["alerts"]

    assert "executor" in check()
    assert lab.client.post(path, json={}).status_code == 404
    with TestClient(lab.child):
        lab.state.account_diagnostics["checked_at"] = (
            datetime.now(UTC) - timedelta(minutes=5)
        ).isoformat()
        assert not check()
        assert post(lab, A, "auto", "Queria saber o valor do corte.") == 204
        for _ in range(200):
            if lab.sent:
                with lab.state.store._connect() as db:
                    if db.execute(
                        "SELECT count(*) FROM outbound_deliveries WHERE state='accepted'"
                    ).fetchone() == (1,):
                        break
            sleep(0.1)
        assert len(lab.sent) == 1
        assert not check()

        def unavailable(*args, **kw):
            raise OutboundOutcomeUnknown("offline")

        with monkeypatch.context() as patch:
            patch.setattr(lab.state.store.witness, "command", unavailable)
            assert "authority_unavailable" in check()
        assert not check()
        assert lab.ops.post("/ops/pause").status_code == 200
        assert "paused_or_blocked" in check()


def test_expiry(salon, monkeypatch):
    lab = salon
    j = lab.state.journal
    assert post(lab, A, "first", "Olá") == 204
    expiry = j.monthly_budget["valid_until"]
    monkeypatch.setattr(j, "budget_clock", lambda: expiry)
    assert not lab.state.store.active()
    assert post(lab, C, "after", "Quero corte") == 503
    drain(lab, 1)
    assert not lab.sent and not lab.model.calls
    assert lab.ops.post("/ops/pause").status_code == 200
    assert lab.ops.post("/ops/activate").status_code == 409


@pytest.mark.parametrize("salon", ["single"], indirect=True)
def test_migrate_in_place(salon):
    from rj_studio_ai.livia_pg import maintenance, pilot
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    lab = salon
    assert post(lab, A, "first", "Corte") == 204
    drain(lab, 1)
    assert len(lab.sent) == 1
    origin = lab.state.journal.scope

    def switch(epoch, people, general=False):
        assert lab.ops.post("/ops/pause").status_code == 200
        old = lab.state.store
        w = old.witness
        before = w.command("status")
        data = dict(
            audience_epoch=epoch,
            supervised_pilot=not general,
            general_inbound=general,
            ycloud_participants=people,
        )
        request = lab.config.with_name("audience.next")
        request.write_text(json.dumps(data))
        request.chmod(0o600)
        candidate, data = maintenance.prepare(lab.config)
        revision = pilot.transition(old, candidate)
        # Crash before config replacement. Old runtime cannot resume or submit.
        assert not w.command("status")["active"]
        assert lab.ops.post("/ops/activate").status_code == 409
        with pytest.raises(OutboundOutcomeUnknown):
            w.command(
                "activate",
                operator=True,
                policy_id=w.policy_id,
                **pilot.binding(old.settings, origin),
            )
        for resource in (old, lab.state.journal, lab.state.lease):
            resource.close()
        lab.config.write_text(json.dumps(data))
        lab.boot()
        assert lab.state.journal.scope == origin
        assert lab.ops.post("/ops/activate").status_code == 409
        proof = lab.proof.parent / revision["digest"]
        proof.write_text(lab.proof.read_text())
        proof.chmod(0o600)
        assert lab.ops.post("/ops/activate").status_code == 200
        report = lab.ops.get("/ready").json()
        assert report["audience"] == ("customer_initiated" if general else "allowlist")
        assert (
            "audience_limited_to_authorized_contacts" in report["commercial_blockers"]
        ) != general
        assert report["commercial_ready"] == (general and not report["commercial_blockers"])
        after = w.command("status")
        for k in ("policy", "models", "submissions", "service", "monthly_ai_budget"):
            assert before[k] == after[k]

    for action in ("manual", "suggestions-on"):
        response = lab.panel.post(
            "/api/real/" + action, json={"revision": lab.state.journal.control_revision}
        )
        assert response.status_code == 200
    assert lab.state.journal.manual_only and lab.state.journal.suggestions_enabled
    switch(1, [A, B])
    assert not lab.state.journal.manual_only and not lab.state.journal.suggestions_enabled
    assert post(lab, A, "first", "Corte") == 204
    assert post(lab, B, "second", "Fazem luzes?") == 204
    drain(lab, 2)
    assert [m["to"] for m in lab.sent] == [A, B]
    assert post(lab, B, "stop", "PARE") == 204
    switch(2, [A], True)
    assert not lab.state.journal.permits_generation(B)
    assert post(lab, C, "third", "Corte") == 204
    drain(lab, 1)
    assert [m["to"] for m in lab.sent] == [A, B, C]
    assert len(read(lab)["items"]) == 3
    switch(3, [A])
    assert post(lab, C, "fourth", "Luzes") == 204
    drain(lab, 1)
    assert len(lab.sent) == 3 and len(read(lab)["items"]) == 1
    assert not lab.state.journal.permits_generation(B)
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM conversations").fetchone()[0] == 3


@pytest.mark.parametrize("salon", ["single"], indirect=True)
def test_expired_key_retains_reserve(salon, monkeypatch):
    from dataclasses import replace

    from test_ycloud_continuity import timeout_metric

    from rj_studio_ai.generation import GenerationFailure

    lab = salon

    def expired(*args, **kwargs):
        raise GenerationFailure(
            "provider_authentication",
            replace(timeout_metric(), error_code="provider_authentication"),
        )

    monkeypatch.setattr(lab.model, "generate", expired)
    assert post(lab, A, "expired", "Corte") == 204
    drain(lab, 1)
    j = lab.state.journal
    assert j.unresolved and not lab.sent
    amount = j.monthly_budget_status()["reserved_microbrl"]
    assert lab.ops.post("/ops/pause").status_code == 200
    lab.state.store.recover_finished_unknown_model()
    assert j.unresolved
    participant = lab.panel.get("/api/state").json()["real"]["participant"]
    assert (
        lab.panel.post(
            "/api/real/take",
            json=dict(
                conversation_id=participant["conversation_id"],
                revision=participant["revision"],
                operation=uuid4().hex,
            ),
        ).status_code
        == 200
    )
    for resource in (lab.state.store, j, lab.state.lease):
        resource.close()
    lab.boot()
    j = lab.state.journal
    assert j.paused and not j.unresolved and not lab.sent
    assert j.monthly_budget_status()["reserved_microbrl"] == amount > 0
    assert lab.ops.post("/ops/activate").status_code == 200
    drain(lab, 1)
    assert not lab.sent


def test_price_review(salon):
    from pathlib import Path

    from rj_studio_ai.livia_pg.recovery import renew_prices

    lab = salon
    store = lab.state.store
    evidence = Path("docs/operations/prices-luna-20261221.json").read_bytes()
    assert post(lab, A, "fee", "Corte") == 204
    drain(lab, 1)
    old = store.journal.monthly_budget_status()
    with pytest.raises(ValueError):
        renew_prices(store, evidence, service_total=22)
    assert lab.ops.post("/ops/pause").status_code == 200
    for doc, n in [(b"wrong", 22), (evidence, 21)]:
        with pytest.raises(ValueError):
            renew_prices(store, doc, service_total=n)
    renew_prices(store, evidence, service_total=22)
    for resource in (store, store.journal, lab.state.lease):
        resource.close()
    lab.boot()
    new = lab.state.journal.monthly_budget_status()
    assert new.pop("valid_until") > old.pop("valid_until")
    assert new == old
    assert lab.ops.post("/ops/activate").status_code == 200


@pytest.mark.parametrize("salon", ["single", "list"], indirect=True)
def test_paused_reception(salon):
    lab = salon
    assert lab.ops.post("/ops/pause").status_code == 200
    witness = lab.state.store.witness
    before = witness.command("status")
    assert not before["active"]
    for _ in range(2):
        assert post(lab, A, "while-paused", "Qual o horário?") == 204
    assert post(lab, "+15559990000", "foreign", "Fora do piloto") == 204
    assert post(lab, A, "foreign-account", "Não exibir", wabaId="foreign") == 204
    items = read(lab)["items"]
    assert len(items) == 1
    chat = read(lab, conversation=items[0]["id"])
    assert [i["text"] for i in chat["items"]] == ["Qual o horário?"]
    assert not chat["active"] and not chat["chat"]["automatic"]
    drain(lab, 1)
    with lab.state.store._connect() as db:
        assert db.execute("SELECT state,attempt_count FROM message_processing").fetchall() == [
            ("suppressed", 0)
        ]
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()
    lab.boot()
    assert not lab.state.store.active()
    assert len(read(lab, conversation=items[0]["id"])["items"]) == 1
    assert lab.ops.post("/ops/activate").status_code == 200
    assert post(lab, A, "while-paused", "Qual o horário?") == 204
    drain(lab, 1)
    after = witness.command("status")
    assert not lab.sent and not lab.model.calls
    for k in ("models", "submissions", "monthly_ai_budget"):
        assert before[k] == after[k]
    assert post(lab, A, "fresh", "Quanto custa o corte?") == 204
    drain(lab, 1)
    assert len(lab.sent) == len(lab.model.calls) == 1
    assert lab.ops.post("/ops/pause").status_code == 200
    assert post(lab, A, "stop-paused", "PARE") == 204
    assert hashlib.sha256(A.encode()).hexdigest() in lab.state.journal.revoked
    assert read(lab, conversation=items[0]["id"])["chat"]["paused"]


@pytest.mark.parametrize("salon", ["single"], indirect=True)
def test_manual_suggestions(salon):
    lab = salon
    j = lab.state.journal

    def control(action):
        res = lab.panel.post("/api/real/" + action, json={"revision": j.control_revision})
        assert res.status_code == 200, res.text
        return res.json()["real"]

    control("pause")
    assert control("suggestions-on")["offline"]
    assert control("manual")["paused"]
    assert not lab.state.store.active()
    assert post(lab, A, "draft", "Quanto custa o corte?") == 204
    drain(lab, 1)
    ref = read(lab)["items"][0]["id"]

    def chat():
        return read(lab, conversation=ref)

    def suggest(data):
        return lab.panel.post(
            "/api/real/inbox/suggest", json=dict(conversation=ref, cursor=data["cursor"])
        )

    first = chat()
    assert first["suggestible"] and not first["chat"]["automatic"]
    control("suggestions-off")
    assert not chat().get("suggestible")
    assert suggest(first).status_code == 409
    control("suggestions-on")
    assert suggest(first).status_code == 409
    assert not lab.model.calls
    fresh = chat()
    result = suggest(fresh)
    assert result.status_code == 200, result.text
    assert chat()["suggestion"]["text"]
    assert suggest(fresh).status_code == 409
    assert suggest(chat()).status_code == 409
    assert len(lab.model.calls) == 1 and not lab.sent
    control("suggestions-off")
    assert not chat()["suggestion"]
    control("resume")
    drain(lab, 1)
    assert len(lab.model.calls) == 1 and not lab.sent
    assert post(lab, A, "new-after", "Quanto custa o corte?") == 204
    drain(lab, 1)
    assert len(lab.model.calls) == 2 and len(lab.sent) == 1


@pytest.mark.parametrize("salon", ["single"], indirect=True)
def test_manually_reviewed_reply_while_paused(salon):
    lab = salon
    j = lab.state.journal
    for action in ("manual", "suggestions-on"):
        assert (
            lab.panel.post("/api/real/" + action, json={"revision": j.control_revision}).status_code
            == 200
        )
    assert post(lab, A, "in-manual", "Olá") == 204
    ref = read(lab)["items"][0]["id"]

    def current():
        return dict(conversation=ref, cursor=read(lab, conversation=ref)["cursor"])

    api = "/api/real/inbox/"
    assert lab.panel.post(api + "suggest", json=current()).status_code == 200
    assert (
        lab.panel.post(
            api + "action",
            json=dict(current(), action="take", confirmed=True, operation=uuid4().hex),
        ).status_code
        == 200
    )
    chat = read(lab, conversation=ref)
    assert chat["suggestion"] and chat["can_reply"]
    reviewed = dict(current(), text="Texto revisado", confirmed=True, operation=uuid4().hex)
    assert post(lab, A, "updated", "Tudo bem?") == 204
    assert not read(lab, conversation=ref)["suggestion"]
    assert lab.panel.post(api + "reply", json=reviewed).status_code == 409
    assert not lab.sent
    assert lab.panel.post(api + "reply", json=dict(reviewed, **current())).status_code == 200
    assert not read(lab, conversation=ref)["suggestion"]
    drain(lab, 1)
    assert len(lab.sent) == 1 and len(lab.model.calls) == 1


@pytest.mark.parametrize("salon", ["single"], indirect=True)
@pytest.mark.parametrize(
    "scenario", ["original", "budget", "without_photo", "maintenance", "friends"]
)
def test_luna_turns(salon, monkeypatch, scenario):
    """Synthetic publication, genuine adapter, panel, ledger and captured transport."""
    from pathlib import Path
    from threading import Thread
    from time import sleep

    import uvicorn

    from rj_studio_ai.livia_pg import suggestions
    from rj_studio_ai.livia_pg.simulation import Simulator
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator

    lab = salon
    doc = dict(
        personality=json.loads(Path("knowledge/rj-studio-conversa-v6.json").read_text()),
        items=[
            dict(
                category="price",
                topic="corte feminino masculino",
                statement="Corte feminino: R$ 44,00. Corte masculino: R$ 33,00.",
            ),
            dict(
                category="price",
                topic="progressiva",
                statement="Progressiva: curto, R$ 110,00; longo, R$ 160,00.",
            ),
            dict(
                category="service",
                topic="mega hair",
                statement="Aplicação e manutenção de mega hair em fita.",
            ),
            dict(category="service", topic="luzes", statement="Fazemos luzes."),
        ],
    )
    assert (
        lab.panel.post(
            "/api/config", json=dict(action="publish", revision=1, document=doc)
        ).status_code
        == 200
    )
    pairs = [
        ("oi", "Oii! Tudo bem?"),
        ("quero marcar um corte e progressiva", "Qual dia seria bom pra você?"),
        (
            "quanto fica?",
            "Só a progressiva varia de R$ 110 a R$ 160 conforme o comprimento.\n"
            "E seu cabelo tá em que altura?",
        ),
        ("corte feminino e progressiva em cabelo longo", "Os dois juntos ficam R$ 204."),
        ("mas queria sábado", "Sábado de manhã ou à tarde fica melhor pra você?"),
    ]
    # Synthetic HTTP outputs, not a linguistic oracle. Compare only pipeline identity.
    if scenario in {"budget", "without_photo"}:
        pairs = [
            (
                "Amanhã tem horário? Quanto tá o corte feminino e a progressiva?",
                "O corte feminino tá R$ 44 e a progressiva a partir de R$ 110. "
                "Seu cabelo tá em que altura?",
            ),
            (
                "É longo",
                "A progressiva fica R$ 160. Com o corte feminino, o total é R$ 204. "
                "Amanhã de manhã ou à tarde?",
            ),
            ("Então já tá marcado?", "Ainda não, falta confirmar a disponibilidade."),
        ]
        if scenario == "without_photo":
            # A negative in the recent exchange leaves no verified joint total.
            # Preserve the individual price, never invent a sum in its absence.
            pairs[1:2] = [
                ("Não consigo mandar foto", "Pode me dizer por aqui mesmo se é curto ou longo."),
                ("É longo", "A progressiva no longo fica R$ 160. Amanhã qual período é melhor?"),
            ]
    elif scenario == "maintenance":
        pairs = [
            (
                "boa tarde\ntudo bem?\nvcs colocam mega?\no meu é de fita",
                "Boa tarde! Tudo e você? Sim, as fitas estão prontas ou precisam de manutenção?",
            ),
            ("Preciso da manutenção, são 100 g", "Ainda tá com as fitas no cabelo?"),
            (
                "Tirei por causa de uma cirurgia",
                "Boa recuperação! Como estão as fitas? Pra quando queria recolocar?",
            ),
        ]
    elif scenario == "friends":
        pairs = [
            ("Minha amiga quer cortar e eu fazer luzes", "Que dia seria bom pra vocês?"),
            ("Amanhã. Só quero saber se tem vaga", "Qual período fica melhor pras duas?"),
            ("Já falei que era amanhã", "Sim, amanhã. Ainda não tenho uma vaga confirmada."),
            ("E quanto sai o corte feminino dela?", "O corte feminino fica R$ 44."),
        ]
    calls, accepted, history = [], [], []

    def exchange(request):
        payload = json.loads(request.content)
        assert payload["model"] == "gpt-6-luna" and payload["store"] is False
        assert payload["reasoning"] == {"effort": "low"}
        assert payload["text"] == {"format": {"type": "text"}}
        assert doc["personality"]["strategy"] in payload["input"][0]["content"][0]["text"]
        assert [x["content"] for x in payload["input"] if x["role"] != "developer"] == history
        prefix = payload["input"][0]["content"][0]["text"]
        assert "110,00" in prefix and "44,00" in prefix
        assert not calls or calls[0] == prefix
        calls.append(prefix)
        return Simulator.response(pairs[len(calls) - 1][1])

    adapter = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(exchange), trust_env=False
        ),
    )
    lab.model.generate = adapter.generate
    finalize = suggestions.finalize_reply

    def observe(proposal, **kwargs):
        final = finalize(proposal, **kwargs)
        assert not final.handoff and final.reply_text == proposal.reply_text
        accepted.append(final.reply_text)
        return final

    monkeypatch.setattr(suggestions, "finalize_reply", observe)
    for action in ("manual", "suggestions-on"):
        assert (
            lab.panel.post(
                "/api/real/" + action, json=dict(revision=lab.state.journal.control_revision)
            ).status_code
            == 200
        )
    api = "/api/real/inbox/"
    for i, (customer, text) in enumerate(pairs):
        history.append(customer)
        assert post(lab, A, "luna-" + str(i), customer) == 204
        ref = read(lab)["items"][0]["id"]

        def cursor(ref=ref):
            return dict(conversation=ref, cursor=read(lab, conversation=ref)["cursor"])

        assert lab.panel.post(api + "suggest", json=cursor()).json() == {"ready": True}
        if not i:
            assert (
                lab.panel.post(
                    api + "action",
                    json=dict(cursor(), action="take", confirmed=True, operation=uuid4().hex),
                ).status_code
                == 200
            )
        draft = read(lab, conversation=ref)["suggestion"]["text"]
        if i == 2:
            server = uvicorn.Server(
                uvicorn.Config(
                    lab.ui,
                    host="127.0.0.1",
                    port=59679,
                    lifespan="off",
                    access_log=False,
                    proxy_headers=False,
                )
            )
            thread = Thread(target=server.run, daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    sleep(0.05)
                subprocess.run(
                    ["node", "checks/livia/luna.cjs"],
                    input=json.dumps(dict(password=lab.password, expected=draft)),
                    text=True,
                    check=True,
                    timeout=40,
                )
            finally:
                server.should_exit = True
                thread.join(10)
        else:
            assert (
                lab.panel.post(
                    api + "reply",
                    json=dict(cursor(), text=draft, confirmed=True, operation=uuid4().hex),
                ).status_code
                == 200
            )
        assert len(lab.sent) == len(calls) == lab.state.journal.calls == i + 1
        assert accepted[-1] == draft == text == lab.sent[-1]["text"]["body"]
        print(
            json.dumps(
                dict(
                    input=history,
                    proposal=text,
                    validated=accepted[-1],
                    panel=draft,
                    captured=lab.sent[-1]["text"]["body"],
                ),
                ensure_ascii=False,
            )
        )
        history.append(text)


def test_automatic_luna_keeps_literal_batch_and_single_call(salon):
    from rj_studio_ai.livia_pg.simulation import Simulator
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator

    lab = salon
    calls = []
    replies = ["Quando você consegue vir?", "Pode mandar depois do trabalho, sem pressa."]

    def exchange(request):
        wire = json.loads(request.content)
        calls.append([m["content"] for m in wire["input"] if m["role"] != "developer"])
        assert wire["model"] == "gpt-6-luna" and not wire["store"]
        return Simulator.response(replies[len(calls) - 1])

    lab.model.generate = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).generate
    first = "O corte é da minha mãe"
    second = "pra mim só a escova"
    last = "Tô no serviço, pode ser mais tarde a foto?"
    assert post(lab, A, "first", first) == 204
    assert post(lab, A, "second", second) == 204
    drain(lab, 1)
    assert post(lab, A, "last", last) == 204
    drain(lab, 1)
    assert calls == [[first + "\n" + second], [first + "\n" + second, replies[0], last]]
    assert [x["text"]["body"] for x in lab.sent] == replies
    assert post(lab, A, "stop", "PARE") == 204
    drain(lab, 1)
    assert lab.state.journal.calls == len(calls) == len(lab.sent) == 2


@pytest.mark.parametrize("salon", ["single"], indirect=True)
@pytest.mark.parametrize("case", ["ok", "invalid", "human", "new", "cap"])
def test_one_correction(salon, monkeypatch, case):
    from rj_studio_ai.livia_pg.simulation import Simulator
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator
    from rj_studio_ai.ycloud_policy import YCloudModelReservation

    lab = salon
    witness = lab.state.store.witness
    original = witness.command
    journal = lab.state.journal
    calls = []
    accepted = "Quais serviços você queria combinar?"
    rejected = "Tudo fica R$ 9999."

    def exchange(request):
        wire = json.loads(request.content)
        calls.append(wire)
        if len(calls) == 2:
            assert "Correção única" in str(wire) and rejected not in str(wire)
        result = Simulator.response(
            rejected if len(calls) == 1 or case == "invalid" else accepted
        ).json()
        result["usage"].update(input_tokens=10, output_tokens=2, total_tokens=12)
        return httpx.Response(200, json=result)

    def grant(action, **kw):
        result = original(action, **kw)
        if action == "model" and kw.get("attempt") == 2:
            if case == "human":
                assert post(lab, A, "phone", "Eu continuo", "smb.message.echoes") == 204
            if case == "new":
                assert post(lab, A, "next", "Agora queria outra coisa") == 204
        return result

    if case == "cap":
        # Set one stable company allowance before the first debit. The first wire
        # fits exactly, the corrected wire cannot fit even after full credit.
        reserve = journal.reserve

        def bounded(**kwargs):
            if not journal.calls:
                journal.company_limit = kwargs["model_reservation"]["amount_microbrl"]
                lab.proof.write_text(f"{witness.policy_id}:{journal.company_limit}")
            return reserve(**kwargs)

        monkeypatch.setattr(journal, "reserve", bounded)
    monkeypatch.setattr(witness, "command", grant)
    lab.model.generate = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).generate
    assert post(lab, A, "one", "Qual o valor?") == 204
    drain(lab, 1)
    YCloudModelReservation(witness).reconcile(journal)
    journal.refresh()
    remote = original("status")
    assert journal.calls == remote["models"] == (1 if case == "cap" else 2)
    assert all(rejected not in str(item) for item in lab.sent)
    if case == "cap":
        assert len(journal.credits) == len(calls) == 1
        assert read(lab)["items"][0]["pending"]
        return
    if case in {"human", "new"}:
        assert len(calls) == 1 and not lab.sent
        if case == "human":
            assert read(lab)["items"][0]["paused"]
        if case == "new":
            with lab.state.store._connect() as db:
                assert db.execute(
                    "SELECT state FROM message_processing ORDER BY inbound_message_id"
                ).fetchall() == [("suppressed",), ("retryable",)]
        return
    assert len(calls) == len(journal.credits) == 2
    assert (
        journal.monthly_budget_status()["reserved_microbrl"]
        == remote["monthly_ai_budget"]["reserved_microbrl"]
        == 48
    )
    assert remote["submissions"] == len(lab.sent) == 1
    assert read(lab)["items"][0]["pending"] == (case == "invalid")
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM conversation_handoffs WHERE active=1").fetchone()[
            0
        ] == int(case == "invalid")
    if case == "ok":
        assert lab.sent[0]["text"]["body"] == accepted
    assert post(lab, A, "one", "Qual o valor?") == 204
    drain(lab, 1)
    assert journal.calls == 2 and len(lab.sent) == 1
