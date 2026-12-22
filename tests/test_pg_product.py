"""Full loopback API with real PostgreSQL and offline Responses boundary."""

import os
import secrets
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_product(tmp_path, monkeypatch):
    import json

    from rj_studio_ai.livia_pg.simulation import Simulator

    proposals = iter(
        [
            "Atendemos das 9h às 17h.",
            "A visita custa R$ 50,00.",
            "Qual transporte?",
            "Ainda vou conferir.",
            "Preciso conferir.",
        ]
    )

    def exchange(self, request):
        self.store.reserve()
        self.last_request = json.loads(request.content)
        return self.response(next(proposals))

    monkeypatch.setattr(Simulator, "exchange", exchange)
    from rj_studio_ai.livia_pg.app import ORIGIN, create_app
    from rj_studio_ai.livia_pg.cluster import credentials, owner

    root = tmp_path / "control"

    def application():
        return TestClient(create_app(root), base_url=ORIGIN, headers={"Origin": ORIGIN})

    def post(path, **body):
        result = client.post("/api/" + path, json=body)
        assert result.status_code == 200, (path, result.status_code)
        return result.json()

    def get(path="state"):
        response = client.get("/api/" + path)
        assert response.status_code == 200
        return response.json()

    def login(email, password):
        token = post("login", email=email, password=password)["token"]
        client.headers["authorization"] = "Bearer " + token

    def chat(text, operation):
        post(
            "action",
            action="customer",
            text=text,
            operation=operation,
            admission=get()["admission"],
        )
        for _ in range(70):
            messages = get()["chats"][-1]["messages"]
            if len(messages) == 2:
                return messages[-1]["text"]
            time.sleep(0.08)
        raise AssertionError("Sem captura")

    with application() as client:
        admin = (root / "admin.txt").read_text().splitlines()
        login(*admin)
        assert client.get("/api/state").status_code == 403
        password = secrets.token_urlsafe(18)
        for name in ("Aurora", "Biruta"):
            post("admin/company", name=name, limit=12, paused=False, summary=name == "Aurora")
        a, b = get("admin")["companies"]
        for company in (a, b):
            post(
                "admin/user",
                email=company["name"] + "@local.test",
                password=password,
                company=company["key"],
                role="operator",
                active=True,
            )
        login("aurora@local.test", password)
        assert get()["budget"] == {"brl": None, "revision": 1}
        assert post("budget", revision=1, brl=30)["budget"]["brl"] == 30
        assert client.post("/api/budget", json=dict(revision=1, brl=45)).status_code == 409
        doc = get("config")["draft"]
        assert doc["items"] == []
        doc["personality"]["strategy"] = "Fale com calma"
        doc["items"] = [
            dict(category="hours", topic="Horário", statement="Atendemos das 9h às 17h."),
            dict(category="price", topic="Visita", statement="A visita custa R$ 50,00."),
        ]
        assert "17h" in post("config", action="preview", revision=1, document=doc)["preview"]
        assert post("config", action="save", revision=1, document=doc)["active"] == 1
        assert (
            client.post(
                "/api/config", json=dict(action="publish", revision=1, document=doc)
            ).status_code
            == 409
        )
        assert post("config", action="publish", revision=2, document=doc)["active"] == 2
        event = uuid4().hex
        assert "17h" in chat("Qual o horário?", event)
        sent = client.app.state.pumps[a["key"]].model.last_request["input"][0]["content"][0]["text"]
        assert "Fale com calma" in sent
        assert "Aurora" in sent and "salão" not in sent and "RJ Studio" not in sent
        # Editorial instructions belong only to the published company.
        assert "Não se apresente espontaneamente" not in sent
        assert "reply_text" not in sent and "clarification" not in sent
        assert "50" in chat("Quanto custa a visita?", uuid4().hex)
        assert get("summary") == dict(received=2, captured=2)
        assert "50" not in chat("Quanto custa o transporte?", uuid4().hex)
        modules = get()["integrations"]
        modules["audio"] = True
        assert post("integrations", **modules)["integrations"]["audio"]
        assert client.post("/api/integrations", json=modules).status_code == 409
        login("biruta@local.test", password)
        assert get()["budget"]["brl"] is None
        assert not get()["integrations"]["audio"]
        assert not get()["chats"] and not get("config")["draft"]["items"]
        assert "17h" not in chat("Qual o horário?", event)
        assert client.get("/api/summary").status_code == 403
        login("aurora@local.test", password)
        state = post("config", action="restore", version=1, revision=3)
        assert state["active"] == 3 and not state["draft"]["items"]
        assert "17h" not in chat("Qual o horário?", uuid4().hex)
        assert get()["chats"][0]["messages"][-1]["text"].endswith("17h.")
        stale = client.headers["authorization"]
    with application() as client:
        assert client.get("/api/state", headers={"authorization": stale}).status_code == 401
        login("aurora@local.test", password)
        assert get("config")["active"] == 3
        assert len(get()["chats"]) == 4
        assert get()["integrations"]["audio"]
        # Republish only the voice over the current facts. Exercise a stale
        # revision and a restart with the same operator and PostgreSQL store.
        from pathlib import Path

        voice = json.loads(Path("knowledge/rj-studio-conversa-v6.json").read_text())
        base = post("config", action="restore", version=2, revision=state["revision"])
        assert base["draft"] == doc
        updated = dict(doc, personality=voice)
        publication = post("config", action="publish", revision=base["revision"], document=updated)
        assert publication["versions"][-1]["document"]["items"] == doc["items"]
        assert (
            client.post(
                "/api/config", json=dict(action="publish", revision=base["revision"], document=doc)
            ).status_code
            == 409
        )
    with application() as client:
        login("aurora@local.test", password)
        profile = client.app.state.pumps[a["key"]].store.profile
        snapshot = profile.snapshot()
        assert snapshot["id"] == publication["active"] == get("config")["active"]
        assert snapshot["document"]["personality"] == voice
        assert get("config")["draft"] == updated
        reverted = post(
            "config", action="restore", version=base["active"], revision=publication["revision"]
        )
        assert reverted["draft"] == doc
        assert profile.snapshot()["document"]["personality"]["strategy"] == "Fale com calma"
    with owner() as db:
        for key in ("control", a["key"], b["key"]):
            ident = psycopg.sql.Identifier(credentials(root, key)[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))


def test_ambiguous_admin_change_blocks_only_one_company(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg.app import ORIGIN, create_app
    from rj_studio_ai.livia_pg.cluster import credentials, owner
    from rj_studio_ai.livia_pg.identity import Identity

    root = tmp_path / "pilot"
    with TestClient(create_app(root), base_url=ORIGIN, headers={"Origin": ORIGIN}) as c:
        email, password = (root / "admin.txt").read_text().splitlines()
        bearer = c.post("/api/login", json=dict(email=email, password=password)).json()["token"]
        c.headers["Authorization"] = "Bearer " + bearer
        for name in ("Autumn", "Winter"):
            assert (
                c.post(
                    "/api/admin/company",
                    json=dict(name=name, limit=10, paused=False, summary=False),
                ).status_code
                == 200
            )
        a, b = c.get("/api/admin").json()["companies"]
        original = Identity._connect

        def broken(self):
            connection = original(self)

            def fail():
                raise psycopg.OperationalError()

            monkeypatch.setattr(connection, "commit", fail)
            return connection

        a.pop("used")
        with monkeypatch.context() as patch:
            patch.setattr(Identity, "_connect", broken)
            assert c.post("/api/admin/company", json=dict(a, paused=True)).status_code == 503
        assert (root / ("pending-" + a["key"])).exists()
        unavailable, available = c.get("/api/admin").json()["companies"]
        assert unavailable["used"] is None and available["used"] == 0
    with TestClient(create_app(root), base_url=ORIGIN) as c:
        assert set(c.app.state.pumps) == {b["key"]}
    with owner() as db:
        for key in ("control", a["key"], b["key"]):
            ident = psycopg.sql.Identifier(credentials(root, key)[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))


def test_interactive_requires_explicit_session_and_keeps_attempts(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import app, cluster, interactive
    from rj_studio_ai.livia_pg.simulation import Simulator
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator

    root = tmp_path / "interactive"
    email, password = "operator@local.test", secrets.token_urlsafe(20)

    def client(access=None):
        return TestClient(
            app.create_app(root, interactive=access),
            base_url=app.ORIGIN,
            headers={"Origin": app.ORIGIN},
        )

    def login(c, user, secret):
        data = c.post("/api/login", json=dict(email=user, password=secret)).json()
        c.headers["Authorization"] = "Bearer " + data["token"]

    with client() as c:
        login(c, *(root / "admin.txt").read_text().splitlines())
        assert (
            c.post(
                "/api/admin/company",
                json=dict(name="Empresa", paused=False, summary=False, limit=100),
            ).status_code
            == 200
        )
        key = next(iter(c.app.state.pumps))
        assert (
            c.post(
                "/api/admin/user",
                json=dict(
                    email=email, password=password, company=key, role="operator", active=True
                ),
            ).status_code
            == 200
        )

    wires = []

    async def request(self, payload, remaining_budget):
        wires.append(payload)
        return Simulator.response("Tudo certo!\nPode mandar quando sair.")

    monkeypatch.setattr(OpenAIReplyGenerator, "_request", request)
    for count in (0, 1):
        access = interactive.InteractiveAccess(key, email, lambda: "synthetic")
        with client(access) as c:
            login(c, email, password)
            data = c.get("/api/state").json()
            assert data["model"] == "gpt-6-luna"
            assert data["interactive"] == dict(
                remaining=interactive.MAX_ATTEMPTS - count, approved=False, limit_brl=1
            )
            command = dict(
                action="customer",
                text="Tô no trabalho, posso mandar à noite?",
                admission=data["admission"],
                operation=uuid4().hex,
            )
            assert c.post("/api/action", json=command).status_code == 409
            assert len(wires) == count
            if count:
                break
            assert c.post("/api/action", json=dict(command, confirmed=True)).status_code == 200
            for _ in range(100):
                messages = c.get("/api/state").json()["chats"][0]["messages"]
                if len(messages) == 2:
                    break
                time.sleep(0.08)
            assert messages[-1]["text"] == "Tudo certo!\nPode mandar quando sair."
            assert len(wires) == 1 and wires[0]["model"] == "gpt-6-luna"
            assert wires[0]["input"][-1]["content"] == command["text"]
    with cluster.owner() as db:
        for company in ("control", key):
            ident = psycopg.sql.Identifier(cluster.credentials(root, company)[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))
