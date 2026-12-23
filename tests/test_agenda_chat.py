"""Real private PG, operator browser contract, mock Responses and capture transport."""

import os
import re
import secrets
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
from test_pg_catalog import ITEMS, SERVICE, VOICE

from rj_studio_ai.livia_pg import agenda, agenda_chat_double
from rj_studio_ai.livia_pg.app import ORIGIN, create_app

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


class Reception:
    def __init__(self, client):
        self.client = client

    def post(self, path, **body):
        response = self.client.post("/api/" + path, json=body)
        assert response.status_code == 200, (path, response.text)
        return response.json()

    def login(self, email, password):
        token = self.post("login", email=email, password=password)["token"]
        self.client.headers["authorization"] = "Bearer " + token

    def setup(self, root, password):
        self.login(*(root / "admin.txt").read_text().splitlines())
        self.post("admin/company", name="Homologação", limit=200, paused=False, summary=True)
        key = self.client.get("/api/admin").json()["companies"][0]["key"]
        email = "recepcao@local.test"
        self.post(
            "admin/user", email=email, password=password, role="operator", company=key, active=True
        )
        self.store = self.client.app.state.pumps[key].store
        agenda.manager(self.store, email)
        self.login(email, password)
        service = dict(SERVICE, duration="fixed", minutes=30, price=dict(kind="fixed", cents=9000))
        self.post(
            "config",
            action="publish",
            revision=1,
            document=dict(personality=VOICE, items=ITEMS, services=[service]),
        )
        return self.post(
            "agenda",
            op="staff",
            key=uuid4().hex,
            name="Helena Lima",
            start=480,
            end=1140,
            days=list(range(1, 8)),
            skills=[dict(service="svc-a", minutes=30)],
        )["result"]["id"]

    def agenda(self):
        return self.client.get("/api/agenda").json()

    def state(self):
        return self.client.get("/api/state").json()

    def send(self, text, chat=None, *, hold=False):
        state = self.state()
        known = {c["id"]: len(c["messages"]) for c in state["chats"]}
        self.post(
            "action",
            action="customer",
            text=text,
            id=chat,
            operation=uuid4().hex,
            admission=state["admission"],
        )
        for _ in range(150):
            for c in self.state()["chats"]:
                if (chat and c["id"] != chat) or (not chat and c["id"] in known):
                    continue
                added = c["messages"][known.get(c["id"], 0) :]
                if added and c["pending"]:
                    assert hold, (text, c)
                    return c["id"], None
                if len(added) > 1:
                    assert not hold
                    return c["id"], added[-1]["text"]
            time.sleep(0.05)
        raise AssertionError(self.state()["chats"])


def code(reply):
    return re.search(r"Confirmo (\d{6})", reply)[1]


def test_round_trip(tmp_path):
    root = tmp_path / "test"
    password = secrets.token_urlsafe(18)
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        staff = demo.setup(root, password)
        chat, quote = demo.send("Quanto custa o corte?")
        assert "R$ 90,00" in quote
        _, offer = demo.send("Tem corte amanhã às 13h com Helena?", chat)
        assert "13h00" in offer and not demo.agenda()["visits"]
        accept = f"Confirmo {code(offer)}, meu nome é Ana Silva"
        _, denied = demo.send(accept)
        assert "novamente" in denied and not demo.agenda()["visits"]
        _, saved = demo.send(accept, chat)
        assert "Horário confirmado" in saved
        first = demo.agenda()
        assert first["customers"][0]["conversation"] == chat
        assert first["visits"][0]["start"] == 780
        assert demo.send(accept, chat)[1] == saved
        assert demo.agenda() == first or demo.agenda()["visits"] == first["visits"]
        assert "13h00" in demo.send("Meus horários", chat)[1]
        _, move = demo.send("Quero remarcar para amanhã às 16h", chat)
        _, moved = demo.send(f"Confirmo {code(move)}", chat)
        assert "16h00" in moved
        assert demo.agenda()["visits"][0]["start"] == 960

        # Competing receptionist takes the next destination after the prompt.
        _, move = demo.send("Quero remarcar para amanhã às 17h", chat)
        demo.post(
            "agenda",
            op="visit",
            key=uuid4().hex,
            customer=dict(name="Ana Silva", phone="+00000000888", preferences="INTERNO"),
            day=first["visits"][0]["day"],
            note="SEGREDO",
            items=[dict(staff=staff, start=1020, service="svc-a")],
        )
        _, conflict = demo.send(f"Confirmo {code(move)}", chat)
        assert "não consegui salvar" in conflict and "17h30" in conflict
        assert "SEGREDO" not in conflict and "INTERNO" not in conflict
        assert demo.agenda()["visits"][0]["start"] == 960
        assert "Mantive" in demo.send("Não quero cancelar", chat)[1]
        assert "Confirmo" not in demo.send("Cancelar hoje", chat)[1]
        assert "Confirmo" not in demo.send("Cancelar às 12h", chat)[1]
        _, cancel = demo.send("Quero cancelar meu horário", chat)
        cancel_accept = f"Confirmo {code(cancel)}"
        _, cancelled = demo.send(cancel_accept, chat)
        assert "Cancelamento registrado" in cancelled
        state = demo.agenda()["visits"]
        assert len(state) == 2 and state[0]["status"] == "cancelled"
        assert state[1]["status"] == "booked"
        demo.send("Corte amanhã às 13h para minha mãe", hold=True)
        demo.send("PARE", hold=True)

    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.login("recepcao@local.test", password)
        assert demo.send(cancel_accept, chat)[1] == cancelled
        assert demo.agenda()["visits"] == state


def test_no_confirmation_without_proof():
    verdict = agenda_chat_double.audit(
        dict(
            proposal="Horário confirmado!",
            evidence=dict(
                company="a",
                version="1",
                sources=dict(agenda_proof=dict(kind="options", options=[])),
            ),
        )
    )
    assert not verdict["approved"]


def test_lost_delivery_cannot_repeat_booking(tmp_path, monkeypatch):
    from rj_studio_ai.livia_local.company_store import CompanyCapture
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    root = tmp_path / "test"
    password = secrets.token_urlsafe(18)
    sent = []

    def drop(self, message, *, timeout_seconds):
        sent.append(message.body)
        raise OutboundOutcomeUnknown("offline")

    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.setup(root, password)
        chat, offer = demo.send("Tem corte amanhã às 14h?")
        acceptance = f"Confirmo {code(offer)}, meu nome é Júlia Alves"
        monkeypatch.setattr(CompanyCapture, "send", drop)
        operation = uuid4().hex
        demo.post(
            "action",
            action="customer",
            text=acceptance,
            id=chat,
            operation=operation,
            admission=demo.state()["admission"],
        )
        for _ in range(150):
            with demo.store._connect() as db:
                if db.execute("SELECT 1 FROM outbound_deliveries WHERE state='unknown'").fetchone():
                    break
            time.sleep(0.05)
        else:
            pytest.fail("expected an unknown delivery")
        assert len(sent) == 1
        first = demo.agenda()
        assert len(first["visits"]) == 1
        assert first["customers"][0]["conversation"] == chat
        assert "Horário confirmado" not in str(demo.state()["chats"])
        duplicate = client.post(
            "/api/action",
            json=dict(
                action="customer",
                text=acceptance,
                id=chat,
                operation=operation,
                admission=demo.state()["admission"],
            ),
        )
        assert duplicate.status_code == 409
        assert demo.agenda()["visits"] == first["visits"]

    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.login("recepcao@local.test", password)
        assert demo.agenda()["visits"] == first["visits"]
        assert len(sent) == 1


def test_which_visit_and_human_pause(tmp_path):
    root = tmp_path / "test"
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        staff = demo.setup(root, secrets.token_urlsafe(18))
        chat, offer = demo.send("Corte amanhã às 13h")
        demo.send(f"Confirmo {code(offer)}, meu nome é Ana Silva", chat)
        first = demo.agenda()["visits"][0]
        demo.post(
            "agenda",
            op="visit",
            key=uuid4().hex,
            customer=first["customer"],
            day=first["day"],
            note="NÃO MOSTRAR",
            items=[dict(staff=staff, start=1020, service="svc-a")],
        )
        _, which = demo.send("Quero cancelar", chat)
        assert "Qual deles" in which and "13h00" in which and "17h00" in which
        assert "NÃO MOSTRAR" not in which
        _, selected = demo.send("Cancelar amanhã às 17h", chat)
        assert "17h00" in selected and "13h00" not in selected
        for operation in ("take", "release"):
            current = demo.state()["chats"][0]
            demo.post(
                "action",
                action=operation,
                id=chat,
                operation=uuid4().hex,
                review=current["review"],
                confirmed=True,
            )
        _, expired = demo.send(f"Confirmo {code(selected)}", chat)
        assert "novamente" in expired
        assert all(v["status"] != "cancelled" for v in demo.agenda()["visits"])


def test_compound_offer_and_race(tmp_path):
    root = tmp_path / "test"
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.setup(root, secrets.token_urlsafe(18))
        demo.post(
            "agenda",
            op="staff",
            key=uuid4().hex,
            name="Bruna Rocha",
            start=480,
            end=1140,
            days=list(range(1, 8)),
            skills=[dict(service="pedicure", minutes=45)],
            newServices=[dict(id="pedicure", name="Pedicure", minutes=45, cents=5500)],
        )
        query = "Corte amanhã às 13h com Helena e pedicure às 13h15 com Bruna"
        chat, offer = demo.send(query)
        other, competing = demo.send(query)
        assert "13h00 com Helena Lima" in offer and "13h15 com Bruna Rocha" in offer
        _, saved = demo.send(f"Confirmo {code(offer)}, meu nome é Jane Alves", chat)
        assert "Horário confirmado" in saved
        _, denied = demo.send(f"Confirmo {code(competing)}, meu nome é Bia Alves", other)
        assert "não consegui salvar" in denied
        visits = demo.agenda()["visits"]
        assert len(visits) == 1
        assert [i["start"] for i in visits[0]["items"]] == [780, 795]
        assert visits[0]["end"] == 840


def test_reception_cancels_before_confirmation_delivery(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import turn

    root = tmp_path / "test"
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.setup(root, secrets.token_urlsafe(18))
        chat, offer = demo.send("Corte amanhã às 13h")
        generate = turn.run_turn

        def interrupt(**kwargs):
            proof = kwargs["facts"]["agenda_proof"]
            if proof["kind"] == "receipt":
                demo.post(
                    "agenda", op="status", key=uuid4().hex, **proof["saved"], status="cancelled"
                )
            return generate(**kwargs)

        monkeypatch.setattr(turn, "run_turn", interrupt)
        demo.post(
            "action",
            action="customer",
            text=f"Confirmo {code(offer)}, meu nome é Ana Silva",
            id=chat,
            operation=uuid4().hex,
            admission=demo.state()["admission"],
        )
        for _ in range(150):
            with demo.store._connect() as db:
                outcome = db.execute(
                    "SELECT d.state,d.safe_error_code,d.submission_started_at FROM "
                    "outbound_deliveries d JOIN messages m ON m.id=d.outbound_message_id "
                    "WHERE m.body LIKE 'Horário confirmado%'"
                ).fetchone()
            if outcome and outcome[0] in ("accepted", "cancelled"):
                break
            time.sleep(0.05)
        assert outcome == ("cancelled", "superseded_before_submission", None)
        assert demo.agenda()["visits"][0]["status"] == "cancelled"
        assert "Horário confirmado" not in str(demo.state()["chats"])
