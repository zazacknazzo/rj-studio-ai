"""The simulator uses the real claim, PostgreSQL, authenticated panel and capture."""

import json
import os
import secrets
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
from test_pg_catalog import ITEMS, SERVICE, VOICE

from rj_studio_ai.livia_pg.app import ORIGIN, create_app
from rj_studio_ai.livia_pg.simulation import Simulator

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_turn(tmp_path, monkeypatch):
    root = tmp_path / "test"
    calls = []
    prose = "  Que período??\n🌷  "

    def respond(self, request):
        self.store.reserve()
        wire = json.loads(request.content)
        calls.append(wire)
        n = len(calls)
        if n % 2:
            return self.response(
                json.dumps(dict(message="Agendado" if n == 1 else prose, pedido=None))
            )
        evidence = json.loads(wire["input"][0]["content"])["evidence"]
        assert "Preço anterior" not in str(wire)
        assert evidence["sources"]["service:svc-a"]["price"]["variants"][0]["cents"] == 12501
        assert "Pergunte pelo comprimento" not in str(wire)
        return self.response(
            json.dumps(
                dict(
                    company=evidence["company"],
                    version=evidence["version"],
                    approved=n != 2,
                    claims=[]
                    if n != 2
                    else [
                        dict(
                            category="agenda",
                            excerpt="Agendado",
                            status="contradicted",
                            references=["capabilities"],
                            reason="Não há agenda.",
                        )
                    ],
                )
            )
        )

    monkeypatch.setattr(Simulator, "exchange", respond)

    def get():
        return client.get("/api/state").json()

    def post(path, **body):
        response = client.post("/api/" + path, json=body)
        assert response.status_code == 200, (path, response.text)
        return response.json()

    def login(email, password):
        token = post("login", email=email, password=password)["token"]
        client.headers["authorization"] = "Bearer " + token

    def send(text, **options):
        data = post(
            "action",
            action="customer",
            text=text,
            operation=uuid4().hex,
            admission=get()["admission"],
            **options,
        )
        for _ in range(100):
            data = get()
            for chat in data["chats"]:
                if (
                    chat["messages"][0]["text"] == text
                    and "diagnosis" in chat["messages"][0]
                    and (chat["pending"] or len(chat["messages"]) > 1)
                ):
                    return chat
            time.sleep(0.06)
        raise AssertionError(data)

    password = secrets.token_urlsafe(18)
    with TestClient(create_app(root), base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        login(*(root / "admin.txt").read_text().splitlines())
        post("admin/company", name="Teste", limit=200, paused=False, summary=True)
        key = client.get("/api/admin").json()["companies"][0]["key"]
        for role in ["operator", "reader"]:
            post(
                "admin/user",
                email=role + "@local.test",
                company=key,
                password=password,
                role=role,
                active=True,
            )
        login("operator@local.test", password)
        post(
            "config",
            action="publish",
            revision=1,
            document=dict(personality=VOICE, items=ITEMS, services=[SERVICE]),
        )
        chat = send("Pode ser amanhã?")
        assert [m["text"] for m in chat["messages"]] == ["Pode ser amanhã?", prose]
        ticket = chat["messages"][1]["diagnosis"]
        data = post(
            "diagnosis",
            ticket=ticket,
            review=dict(original="incorrect", correction="correct", claims=True, severe=False),
        )
        assert data["turn"]["final"] == data["turn"]["correction"] == prose
        assert data["turn"]["original"] == "Agendado"
        assert data["summary"]["detected"]["count"] == 1
        assert len(calls) == 4
        assert send("PARE")["pending"] and len(calls) == 4
        unpublished = dict(SERVICE, name="Somente rascunho")
        doc = dict(personality=VOICE, items=ITEMS, services=[unpublished])
        post("config", action="save", revision=2, document=doc)
        assert get()["draftRevision"] == 3
        trial = send("Rascunho", draft_revision=3)
        assert trial["draft_revision"] == 3 and "Somente rascunho" in str(calls[-1])
        assert (
            post("diagnosis", ticket=trial["messages"][0]["diagnosis"])["turn"]["version"] == "-3"
        )
        send("Ativo")
        assert "Somente rascunho" not in str(calls[-1])
        post("config", action="save", revision=3, document=doc)
        assert (
            client.post(
                "/api/action",
                json=dict(
                    action="customer",
                    id=trial["id"],
                    operation=uuid4().hex,
                    text="antigo",
                    admission=get()["admission"],
                ),
            ).status_code
            == 409
        )
        login("reader@local.test", password)
        assert "diagnosis" not in str(get()["chats"])
        assert client.post("/api/diagnosis", json=dict(ticket=ticket)).status_code == 403
    with TestClient(create_app(root), base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        login("operator@local.test", password)
        assert post("diagnosis", ticket=ticket)["summary"]["raw_errors"]["count"] == 1

    # Same database, explicit session, intercepted provider. Free simulations must
    # neither spend test money nor restore already reserved paid attempts.
    from rj_studio_ai.livia_pg.interactive import RESERVE_MICROBRL, InteractiveAccess
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator

    paid = []

    async def intercepted(self, payload, remaining_budget):
        if not paid:
            assert 10 < remaining_budget <= 24
        paid.append(payload)
        output = json.dumps(dict(message=prose, pedido=None))
        if payload["text"]["format"]["name"] == "factual_audit":
            evidence = json.loads(payload["input"][0]["content"])["evidence"]
            output = json.dumps(
                dict(company=evidence["company"], version="2", approved=True, claims=[])
            )
        return Simulator.response(output)

    monkeypatch.setattr(OpenAIReplyGenerator, "_request", intercepted)
    for count in [0, 2]:
        access = InteractiveAccess(key, "operator@local.test", lambda: "synthetic", limit_brl=10)
        with TestClient(
            create_app(root, interactive=access), base_url=ORIGIN, headers={"Origin": ORIGIN}
        ) as client:
            login("operator@local.test", password)
            assert access.max_attempts * RESERVE_MICROBRL <= 10_000_000
            assert (access.max_attempts + 1) * RESERVE_MICROBRL > 10_000_000
            assert get()["interactive"] == dict(remaining=95 - count, approved=False, limit_brl=10)
            if not count:
                assert (
                    client.post(
                        "/api/action",
                        json=dict(
                            action="customer",
                            text="oi",
                            operation=uuid4().hex,
                            admission=get()["admission"],
                        ),
                    ).status_code
                    == 409
                )
                assert not paid
                trial = send("Teste da sessão", confirmed=True)
                assert len(paid) == 2 and [p["text"]["format"]["name"] for p in paid] == [
                    "reception",
                    "factual_audit",
                ]
                data = post("diagnosis", ticket=trial["messages"][0]["diagnosis"])
                assert data["turn"]["final"] == prose
                assert data["summary"]["turns"] == 1


@pytest.mark.parametrize("limit", [True, 1.0, 0, -1, 11, "10"])
def test_invalid_private_allowance(limit):
    from rj_studio_ai.livia_pg.interactive import InteractiveAccess

    with pytest.raises(ValueError, match="private_limit"):
        InteractiveAccess("company", "operator@local.test", lambda: "synthetic", limit_brl=limit)
