"""Disposable V7 fixture. No connection to an installation and no usable credentials."""

import os
from contextlib import contextmanager
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from psycopg import sql

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import provision

isolated = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


@contextmanager
def platform(tmp_path, slots=4, *, samples=True):
    assert os.getenv("LIVIA_PG_TEST") == "1" and cluster.LOCAL["host"] == "127.0.0.1"
    path = tmp_path / uuid4().hex
    try:
        store = provision.bootstrap(path, slots)
        if samples:
            # Other segments are representative fixtures only, never enabled by bootstrap.
            with store.control() as db:
                db.execute("UPDATE verticals SET enabled=true")
        yield store
    finally:
        with cluster.owner() as db:
            for file in path.rglob("db-*"):
                assert file.name in {"db-control", "db-company"}
                name, _ = cluster.credentials(file.parent, file.name[3:])
                role = sql.Identifier(name)
                db.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(role))
                db.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(role))


@pytest.fixture(name="store")
def platform_fixture(tmp_path):
    with platform(tmp_path) as storage:
        yield storage


def request_company(store, vertical="beleza"):
    principal, key = uuid4().hex, uuid4().hex
    email = principal + "@studio.test"
    with store.control() as db:
        db.execute(
            "INSERT INTO principals(id,email,verified_at) VALUES (%s,%s,now())", (principal, email)
        )
        db.execute(
            """INSERT INTO tenants(id,name,creator,vertical,plan,state,onboarding_key)
            VALUES (%s,'Ateliê',%s,%s,'sandbox','pending','1')""",
            (key, principal, vertical),
        )
        db.execute(
            """INSERT INTO memberships(tenant,principal,role,enabled)
            VALUES (%s,%s,'owner',true)""",
            (key, principal),
        )
    return key, email


WEB = "https://app.tribel.test"
ADMIN = "titular@tribel.test"
CLIENT = "111-ficticio.apps.googleusercontent.com"


class Web:
    def __init__(self, store, **options):
        import secrets

        from fastapi.testclient import TestClient

        from rj_studio_ai.tribel.http import create_app
        from rj_studio_ai.tribel.settings import Settings

        self.store = store
        self.codes = {}
        self.keys = options.pop("keys", None)
        self.provider = options.pop("provider", None)
        self.settings = Settings(
            **(
                dict(
                    origin=WEB, admin=ADMIN, admin_key=secrets.token_urlsafe(32), registrations=True
                )
                | options
            )
        )
        self.app = create_app(
            store,
            self.settings,
            deliver=self.codes.__setitem__,
            keys=self.keys,
            provider=self.provider,
        )
        self.client = TestClient(self.app, base_url=WEB, headers={"Origin": WEB})

    def request(self, path, token=None, body=None, status=200):
        headers = {"Authorization": "Bearer " + token} if token else {}
        if body is not None:
            response = self.client.post("/api/" + path, json=body, headers=headers)
        else:
            response = self.client.get("/api/" + path, headers=headers)
        assert response.status_code == status, (path, response.status_code, response.text[:120])
        assert "no-store" in response.headers.get("cache-control", "")
        return response.json()

    def mail(self, email):
        challenge = self.request("login/email", body={"email": email})["challenge"]
        return dict(code=self.codes[email.strip().lower()], challenge=challenge)

    def login(self, email):
        return self.request("login/code", body=self.mail(email))["token"]

    def signup(self, email="dona@solar.test", name="Solar", vertical="beleza"):
        user = self.login(email)
        tenant = self.request(
            "account/signup", user, dict(name=name, vertical=vertical, operation=uuid4().hex)
        )["id"]
        assert provision.provision_one(self.store)
        return tenant, self.enter(user, tenant)

    def enter(self, user, tenant):
        return self.request("account/enter", user, dict(company=tenant))["token"]

    def admin(self):
        user = self.login(ADMIN)
        return self.request(
            "account/tribel", user, {"key": self.settings.admin_key.get_secret_value()}
        )["token"]


@pytest.fixture(name="web")
def web_fixture(tmp_path):
    with platform(tmp_path) as storage:
        server = Web(storage)
        with server.client:
            yield server


def profile(web, token, *, name="Lívia", autonomy="confirm", price=12000):
    current = web.request("business", token)

    def service(ref, title, minutes):
        return dict(
            id=ref,
            name=title,
            duration="fixed",
            minutes=minutes,
            availability="available",
            status="active",
            price=dict(kind="fixed", cents=price),
        )

    result = web.request(
        "business",
        token,
        {
            "operation": uuid4().hex,
            "revision": current["revision"],
            "publication": current["publication"],
            "details": dict(
                assistant=name,
                summary="Equipe fictícia de demonstração.",
                hours="Diariamente das 9h às 18h.",
                fallback="Chamar a coordenação.",
                autonomy=autonomy,
                address="Rua de Exemplo, 123",
            ),
            "document": {
                "services": [service("av1", "Avaliação", 60), service("ret", "Retorno", 30)],
                "items": [
                    {
                        "topic": "Estacionamento",
                        "category": "other",
                        "statement": "Há vagas na entrada.",
                    }
                ],
            },
        },
    )
    return result


def staff(web, token, name="Lia"):
    form = dict(
        op="staff",
        key=uuid4().hex,
        name=name,
        days=list(range(1, 8)),
        start=540,
        end=1080,
        breaks=[dict(start=720, end=780)],
        skills=[
            dict(service="av1", minutes=60, waitStart=20, waitEnd=50),
            dict(service="ret", minutes=30),
        ],
    )
    return web.request("agenda", token, form)["result"]["id"]


def visit(token, web, professional, *, op="visit", at=540, operation=None):
    from datetime import date, timedelta

    data = web.request("agenda", token)
    tomorrow = date.fromisoformat(data["today"]) + timedelta(days=1)
    return dict(
        op=op,
        key=operation or uuid4().hex,
        day=tomorrow.isoformat(),
        customer=dict(name="Pessoa de exemplo", phone="11000000000"),
        items=[dict(staff=professional, service="av1", start=at, staffVersion=1)],
        publication=data["publication"],
    )


def offer(code="essencial", **options):
    from rj_studio_ai.tribel.policy import MODULES

    return (
        dict(
            operation=uuid4().hex,
            code=code,
            name="Plano de teste",
            monthly_cents=12345,
            cap_microbrl=1000000,
            modules=sorted(MODULES),
        )
        | options
    )


def subscribe(web, admin, company, revision=2, action="activate", **options):
    defaults = {"plan": "essencial"} if action == "activate" else {}
    if action in ("activate", "plan"):
        defaults["plan_revision"] = 1
    return web.request(
        "tribel/subscription",
        admin,
        dict(operation=uuid4().hex, company=company, revision=revision, action=action)
        | defaults
        | options,
    )


def live_plan(web, **options):
    admin = web.admin()
    tenant, user = web.signup()
    web.request("tribel/plan", admin, offer(**options))
    subscribe(web, admin, tenant)
    return admin, tenant, user


@contextmanager
def authority(instance, *, limit=100000):
    import json
    import subprocess
    from threading import Lock
    from types import SimpleNamespace

    import httpx

    from rj_studio_ai.tribel.authority import AuthoritySettings, Operator, Runtime

    assert os.getenv("LIVIA_WORKER_TEST") == "1"
    env = dict(
        PATH=os.environ["PATH"],
        HOME=os.environ["HOME"],
        TRIBEL_FIXTURE=instance,
        TRIBEL_FIXTURE_LIMIT=str(limit),
        WRANGLER_SEND_METRICS="false",
    )
    with subprocess.Popen(
        ["node", "infra/waha-authority/test/tribel-bridge.mjs"],
        stdout=subprocess.PIPE,
        stdin=subprocess.PIPE,
        text=True,
        env=env,
    ) as process:
        try:
            keys = json.loads(process.stdout.readline())
            lock = Lock()
            lab = SimpleNamespace(replace=None, count=0, previous=None, fail=None)

            def send(req):
                assert req.url == httpx.URL("https://ledger.test/v7")
                with lock:
                    lab.count += 1
                    payload = dict(
                        body=req.content.decode(), signature=req.headers["x-tribel-signature"]
                    )
                    process.stdin.write(json.dumps(payload) + "\n")
                    process.stdin.flush()
                    status, out = json.loads(process.stdout.readline())
                    if lab.fail == json.loads(payload["body"])["action"]:
                        raise httpx.ReadTimeout("lost response")
                    if lab.replace:
                        out = lab.replace
                    lab.previous = out
                    return httpx.Response(status, json=out)

            config = AuthoritySettings(
                endpoint="https://ledger.test/v7",
                public=keys["public"],
                runtime=keys["runtime"],
                global_microbrl=limit,
            )
            transport = httpx.MockTransport(send)
            lab.transport = transport
            lab.runtime = Runtime(instance, config, transport=transport)
            lab.operator = Operator(
                instance,
                config.endpoint,
                config.public,
                bytes.fromhex(keys["operator"]),
                transport=transport,
            )
            try:
                yield lab
            finally:
                lab.runtime.close()
                lab.operator.close()
        finally:
            process.stdin.close()
            try:
                assert process.wait(timeout=5) == 0
            except subprocess.TimeoutExpired:
                process.kill()
                raise


class Line:
    def __init__(self, store, **options):
        import httpx
        from fastapi.testclient import TestClient

        from rj_studio_ai.tribel.ingress import create_hooks

        self.host = "https://hooks.tribel.test"
        self.sent = []
        self.behavior = "sent"
        self.client = httpx.MockTransport(self.exchange)
        self.web = Web(
            store,
            verify_accounts=True,
            hook_origin=self.host,
            provider=self.client,
            **options,
        )
        self.hooks = TestClient(create_hooks(store, self.web.settings), base_url=self.host)
        self.users = {}
        self.keys = {}
        self.lines = {}
        self.store = store
        self.last = None

    def exchange(self, request):
        import json

        import httpx

        assert request.url.host == "api.ycloud.com"
        key = request.headers["X-API-Key"]
        data = next((t for t in self.keys.values() if t["api"] == key), None)
        if not data:
            return httpx.Response(403)
        if request.method == "GET" and request.url.path.startswith("/v2/whatsapp/messages/"):
            return httpx.Response(200, json=self.report)
        if request.method == "GET":
            assert request.url.path == "/v2/whatsapp/phoneNumbers"
            return httpx.Response(
                200,
                json={
                    "items": [
                        dict(
                            phoneNumber=data["number"],
                            wabaId=data["waba"],
                            status="CONNECTED",
                            isOnBizApp=True,
                        )
                    ]
                },
            )
        assert request.method == "POST" and request.url.path == "/v2/whatsapp/messages/sendDirectly"
        raw = json.loads(request.content)
        assert raw["from"] == data["number"]
        self.sent.append(raw)
        if self.behavior == "timeout":
            raise httpx.ReadTimeout("unknown")
        if self.behavior == "rejected":
            return httpx.Response(422)
        ref = self.last = uuid4().hex
        return httpx.Response(
            200, json=raw | dict(id=ref, wabaId=data["waba"], status=self.behavior)
        )

    def setup(self, idx=1, vertical="beleza", confirm=True):
        tenant, user = self.web.signup(f"equipe{idx}@loja.test", f"Loja {idx}", vertical)
        self.connect(tenant, user, idx, confirm)
        return tenant, user

    def connect(self, tenant, user, idx, confirm=True):
        import secrets

        self.users[tenant] = user
        details = self.keys[tenant] = dict(
            number="+1555000100" + str(idx),
            verifier="+1555000200" + str(idx),
            waba="12000" + str(idx),
            api=secrets.token_hex(20),
            secret=secrets.token_hex(20),
        )
        line = self.lines[tenant] = self.web.request("channel/register", user, details)
        if confirm:
            self.emit(tenant, text=line["challenge"], peer=details["verifier"])
            assert self.web.request("channel", user)["state"] == "verified"

    def emit(
        self,
        company,
        text="Olá",
        peer="+15550003001",
        kind="inbound_message.received",
        event=None,
        identity=None,
        wamid=None,
        route=None,
        secret=None,
        when=None,
        changes=None,
        status=204,
    ):
        import hmac
        import json
        import time
        from datetime import UTC, datetime

        cfg = self.keys[company]
        stamp = str(int(time.time()))
        now = datetime.now(UTC).isoformat()
        route = route or self.lines[company]["url"]
        inbound = kind == "inbound_message.received"
        row = dict(
            id=identity or uuid4().hex,
            wabaId=cfg["waba"],
            wamid=wamid or uuid4().hex,
            to=cfg["number"] if inbound else peer,
            type="text",
            sendTime=when or now,
            text={"body": text},
        )
        row["from"] = peer if inbound else cfg["number"]
        data = dict(id=event or uuid4().hex, createTime=now, type="whatsapp." + kind)
        data["whatsappInboundMessage" if inbound else "whatsappMessage"] = row | (changes or {})
        raw = json.dumps(data).encode()
        signature = hmac.digest(
            (secret or cfg["secret"]).encode(), stamp.encode() + b"." + raw, "sha256"
        )
        response = self.hooks.post(
            route,
            content=raw,
            headers={
                "content-type": "application/json",
                "ycloud-signature": f"t={stamp},s={signature.hex()}",
            },
        )
        assert response.status_code == status, (response.status_code, response.text[:100])
        return row["id"]


@pytest.fixture(name="line")
def line_fixture(tmp_path):
    with platform(tmp_path) as storage:
        yield Line(storage)


def check_business(web, user, scenario="standard"):
    cfg = web.request("business", user)
    proof = web.request(
        "simulation", user, dict(revision=cfg["revision"], operation=uuid4().hex, scenario=scenario)
    )
    if proof["canReview"]:
        command = dict(
            id=proof["id"],
            fingerprint=proof["fingerprint"],
            revision=cfg["revision"],
            operation=uuid4().hex,
            reviewed=True,
        )
        assert web.request("simulation/approve", user, command)["approved"]
        assert web.request("business", user)["simulated"]
    return proof


def signed_business(line, vertical="beleza", autonomy="confirm"):
    web = line.web
    key, user = line.setup(vertical=vertical)
    admin = web.admin()
    web.request("tribel/plan", admin, offer(cap_microbrl=100000))
    subscribe(web, admin, key)
    profile(web, user, autonomy=autonomy)
    if vertical != "agencia":
        staff(web, user)
    check_business(web, user)
    return key, user, admin


def switch(line, user, action="request", status=200):
    call = line.web.request
    return call(
        "channel/control",
        user,
        dict(action=action, revision=call("channel", user)["revision"]),
        status,
    )


def permit(line, key, service, *, ttl=3600, cap=100000, calls=50, sends=10):
    from rj_studio_ai.tribel import activation

    packet = activation.request_packet(
        line.store,
        key,
        expires_ms=activation.now_ms() + ttl * 1000,
        cap=cap,
        calls=calls,
        sends=sends,
    )
    revision = service.operator.command(key, "status")["revision"]
    activation.authorize(service.operator, packet, revision=revision)
    return packet


@contextmanager
def operating(line, vertical="beleza", autonomy="confirm", **limits):
    from rj_studio_ai.tribel import activation

    key, user, admin = signed_business(line, vertical, autonomy)
    with (
        authority(line.store.instance) as service,
        activation.Run(line.store, service.runtime, client=line.client) as run,
    ):
        switch(line, user)
        permit(line, key, service, **limits)
        assert run.activate(key)
        yield key, user, admin, service, run


class Model:
    """Real adapter and strict response parser over a synthetic HTTP transport."""

    def __init__(self):
        import httpx

        from rj_studio_ai.providers.openai import OpenAIReplyGenerator

        self.actions = []
        self.seen = []
        self.callback = None
        self.transport = httpx.MockTransport(self.http)
        self.generator = OpenAIReplyGenerator(
            api_key=uuid4().hex,
            client_factory=lambda: httpx.AsyncClient(transport=self.transport),
        )

    def say(self, body="Oi! Em que posso te ajudar?", **changes):
        self.plan(speech=body, **changes)
        self.review()

    def plan(self, action="say", **changes):
        self.actions.append(
            (
                "plan7",
                dict(
                    action=action,
                    risk="routine",
                    speech="",
                    topic="",
                    service=None,
                    day=None,
                    name=None,
                    items=[],
                    visit=None,
                    project=None,
                    title=None,
                    fields=[],
                )
                | changes,
            )
        )

    def review(self, ok=True):
        from rj_studio_ai.tribel import language

        self.actions.append(("review7", dict.fromkeys(language.VERDICT["required"], ok)))

    def write(self, message, ok=True):
        self.actions.append(("write7", dict(message=message)))
        self.review(ok)

    def http(self, req):
        import json

        import httpx

        from rj_studio_ai.waha_monthly_budget import MODEL

        assert req.url == httpx.URL("https://api.openai.com/v1/responses") and req.method == "POST"
        data = json.loads(req.content)
        assert not data["store"] and data["model"] == MODEL
        fmt = data["text"]["format"]
        assert fmt["strict"] and fmt["type"] == "json_schema"
        self.seen.append(data)
        name, payload = self.actions.pop(0)
        assert fmt["name"] == name
        if self.callback:
            self.callback(name)
        if payload == "timeout":
            raise httpx.ReadTimeout("example")
        result = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
        return httpx.Response(
            200,
            json=dict(
                model=MODEL,
                service_tier="default",
                status="incomplete" if payload == "unfinished" else "completed",
                output=[
                    dict(
                        type="message",
                        phase="commentary",
                        content=[dict(type="output_text", text="Interno")],
                    ),
                    dict(
                        type="message",
                        phase="final_answer",
                        content=[dict(type="output_text", text=result)],
                    ),
                ],
                usage=dict(
                    input_tokens=100,
                    output_tokens=10,
                    total_tokens=110,
                    input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                    output_tokens_details=dict(reasoning_tokens=0),
                ),
            ),
        )


def flush(line, tenant):
    """Advance only the batching delay of synthetic queued entries."""
    with line.store.company(tenant, write=True) as db:
        db.execute("""UPDATE whatsapp_entries SET recorded_at=now()-interval '3 seconds'
                      WHERE state='queued'""")
    with line.store.control() as db:
        db.execute(
            """UPDATE channels SET wake_at=now() WHERE tenant=%s AND wake_at>now()""", (tenant,)
        )


def custody_reports(store, db, *, signed=True):
    """Fabricated external receipts in a disposable database. No filesystem or network vault."""
    from rj_studio_ai.tribel import archive, observe

    assert os.getenv("LIVIA_PG_TEST") == "1" and cluster.LOCAL["host"] == "127.0.0.1"
    now = db.execute("SELECT now() AS stamp").fetchone()["stamp"].isoformat()
    keys = [r["id"] for r in db.execute("SELECT id FROM tenants WHERE state<>'pending'")]
    base = dict(
        external=True,
        coverage=archive.coverage(store, keys),
        repository="e" * 64,
        schema=archive.schema_id(),
        started=now,
        companies=len(keys),
        snapshot="5" * 64,
        seconds=0.25,
        format=archive.FORMAT,
        instance=store.instance,
    )
    key, _ = archive.custody(store.root / "key")
    backup = dict(base, bytes=800, added_bytes=400)
    restore = dict(base, verified_at=now, partial=False, quarantined=True, rows=6)
    for kind, payload in (("backup", backup), ("restore", restore)):
        info = archive.attested(key, kind, payload) if signed else payload
        observe.heartbeat(db, kind, "ok", info)


def google_fixture(store, factory=Web):
    """Issue a locally signed login with a fresh challenge and check no replay."""
    import time
    from types import SimpleNamespace

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    keys = SimpleNamespace(get_signing_key=lambda _: SimpleNamespace(key=key.public_key()))
    client = factory(store, google_client_id=CLIENT, keys=keys)
    web = client.web if isinstance(client, Line) else client

    def issue(status=401, **kwargs):
        challenge = web.request("login/nonce", body={})
        now = int(time.time())
        claims = (
            dict(
                email="pessoa@studio.test",
                email_verified=True,
                hd="studio.test",
                iat=now,
                iss="https://accounts.google.com",
                exp=now + 600,
                sub="123",
                aud=CLIENT,
                nonce=challenge["nonce"],
            )
            | kwargs
        )
        credential = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "local"})
        data = dict(nonce=challenge["nonce"], credential=credential)
        result = web.request("login/google", body=data, status=status)
        web.request("login/google", body=data, status=401)
        return result

    return client, issue
