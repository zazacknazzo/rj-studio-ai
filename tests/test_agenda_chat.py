"""Real private PG, operator browser contract, mock Responses and capture transport."""

import json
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

    def send(self, text, chat=None, *, hold=False, confirmed=False):
        state = self.state()
        known = {c["id"]: len(c["messages"]) for c in state["chats"]}
        self.post(
            "action",
            action="customer",
            text=text,
            confirmed=confirmed,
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


def choose(demo, chat, choice="A primeira"):
    assert "nome e sobrenome" in demo.send(choice, chat)[1]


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
        assert not re.search(r"\b\d{6}\b|Confirmo|código", offer)
        _, denied = demo.send("Pode marcar")
        assert "novamente" in denied and not demo.agenda()["visits"]
        assert "R$ 90,00" in demo.send("E quanto custa?", chat)[1]
        assert not demo.agenda()["visits"]
        choose(demo, chat, "Às 13h com a Helena")
        accept = "Meu nome é Ana Silva"
        _, saved = demo.send(accept, chat)
        assert "Horário confirmado" in saved
        first = demo.agenda()
        assert first["customers"][0]["conversation"] == chat
        assert first["visits"][0]["start"] == 780
        assert demo.send(accept, chat)[1] == saved
        assert demo.agenda() == first or demo.agenda()["visits"] == first["visits"]
        assert "13h00" in demo.send("Meus horários", chat)[1]
        assert "dia" in demo.send("Quero remarcar", chat)[1]
        assert "horário" in demo.send("Amanhã", chat)[1]
        _, move = demo.send("às 16h", chat)
        assert "16h00" in move and "14h00" not in move
        _, moved = demo.send("Pode remarcar no primeiro horário", chat)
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
        _, conflict = demo.send("Pode remarcar no primeiro horário", chat)
        assert "não consegui salvar" in conflict and "17h30" in conflict
        assert "SEGREDO" not in conflict and "INTERNO" not in conflict
        assert demo.agenda()["visits"][0]["start"] == 960
        assert "Mantive" in demo.send("Não quero cancelar", chat)[1]
        assert "Quer cancelar" not in demo.send("Cancelar hoje", chat)[1]
        assert "Quer cancelar" not in demo.send("Cancelar para hoje", chat)[1]
        assert "Quer confirmar" not in demo.send("Confirmar para hoje", chat)[1]
        assert "Quer cancelar" not in demo.send("Cancelar às 12h", chat)[1]
        _, cancel = demo.send("Quero cancelar meu horário", chat)
        assert "Quer cancelar" in cancel
        cancel_accept = "Pode cancelar"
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


def test_even_approved_prose_cannot_change_the_choice():
    from rj_studio_ai.livia_pg.agenda_chat import supported

    claims = [dict(references=["agenda_proof"])]
    proposed = dict(
        kind="options",
        service="Corte",
        options=[dict(time="14h com Helena"), dict(time="15h com Caio")],
    )
    exact = "Para Corte encontrei estas vagas\n14h com Helena\n15h com Caio"
    assert supported(proposed, exact, claims)
    for changed in (
        "13h com Helena\n" + exact,
        exact + "\n15h com Caio",
        exact.replace("14h", "13h"),
        exact.replace("15h com Caio", ""),
        exact.replace("Corte", "Barba"),
    ):
        assert not supported(proposed, changed, claims)
    check = dict(kind="check", visit="Corte às 14h", cancel=True)
    assert supported(check, "Quer cancelar Corte às 14h?", claims)
    assert not supported(check, "Quer confirmar em vez de cancelar Corte às 14h?", claims)
    assert not supported(check, "Quer cancelar Corte às 14h ou às 15h?", claims)


def test_ambiguous_weekday_and_beneficiary_are_not_names_or_selections():
    from rj_studio_ai.livia_pg.agenda_chat import (
        _identity,
        _matching_choices,
        _plain,
        _third_party,
    )

    choices = [dict(op="visit", items=[dict(start=t, staff="helena")]) for t in (840, 855)]
    view = dict(staff=[])
    for text in ("na segunda", "de segunda", "segunda"):
        assert not _matching_choices(text, choices, view)
    assert _matching_choices("a segunda", choices, view) == choices[1:]
    for text in (
        "Eu e a Ana queremos um corte amanhã às 14h",
        "quero agendar o corte da Bia",
        "em nome da Lu",
        "meus horários da Bia",
        "a Maria quer um corte amanhã às 14h",
    ):
        assert _third_party(_plain(text), [dict(name="Corte")])
    assert not _third_party("horario de corte amanha", [dict(name="Corte")])
    for declaration in (
        "Sou irmã da Maria",
        "Sou cliente antiga",
        "Sou de Salvador",
        "Sou nova aqui",
        "Sou a mãe dela",
        "Eu sou uma cliente",
    ):
        assert not _identity(declaration)
    assert _identity("Sou Ana Silva") == "Ana Silva"
    assert _identity("Meu nome é Ana da Silva") == "Ana da Silva"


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
        choose(demo, chat)
        acceptance = "Sou a Júlia Alves"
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
        from types import SimpleNamespace

        from rj_studio_ai.livia_pg.agenda_chat import prepare

        with demo.store._connect() as db:
            inbound = db.execute(
                "SELECT inbound FROM agenda_dialog WHERE state->>'receipt' IS NOT NULL"
            ).fetchone()[0]
        recovered = prepare(
            demo.store,
            SimpleNamespace(inbound_message_id=inbound),
            SimpleNamespace(body=acceptance),
            lambda: True,
        )
        assert recovered["kind"] == "receipt"
        assert recovered["saved"]["id"] == first["visits"][0]["id"]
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
        choose(demo, chat)
        demo.send("Sou Ana Silva", chat)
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
        _, expired = demo.send("sim", chat)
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
        demo.send(query, hold=True)
        assert not demo.agenda()["visits"]
        demo.post("agenda", op="pairs", key=uuid4().hex, version=1, pairs=[["svc-a", "pedicure"]])
        chat, offer = demo.send(query)
        other, competing = demo.send(query)
        assert "13h00 com Helena Lima" in offer and "13h15 com Bruna Rocha" in offer
        choose(demo, chat)
        choose(demo, other)
        _, saved = demo.send("Sou Jane Alves", chat)
        assert "Horário confirmado" in saved
        _, denied = demo.send("Sou Bia Alves", other)
        assert len(demo.agenda()["customers"]) == 1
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
        choose(demo, chat)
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
            text="Sou Ana Silva",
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


def test_provider_boundary_natural_dialogue(tmp_path, monkeypatch):
    """Exercise real InteractiveAccess, adapter/usage, PG and CompanyCapture. No network."""
    import httpx

    from rj_studio_ai.livia_pg.interactive import InteractiveAccess
    from rj_studio_ai.livia_pg.simulation import Simulator

    root = tmp_path / "test"
    password = secrets.token_urlsafe(18)
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.setup(root, password)
        key = next(iter(client.app.state.pumps))
    calls = []

    async def external(self, request):
        assert (
            request.url.path == "/v1/responses"
            and request.headers["authorization"] == "Bearer synthetic"
        )
        wire = json.loads(request.content)
        if wire.get("text"):
            assert wire["text"]["format"]["name"] == "factual_audit"
            sample = json.loads(wire["input"][0]["content"])
            proof = sample["evidence"]["sources"]["agenda_proof"]
            calls.append(("audit", proof["kind"]))
            answer = agenda_chat_double.audit(sample)
            # Provider schema uses sentence numbers, not unrestricted excerpts.
            answer["claims"][0]["excerpt"] = 1
            return Simulator.response(json.dumps(answer))
        data = wire["instructions"].split("\nBase para consulta privada\n", 1)[1]
        facts = json.loads(data.split("\n", 1)[0])["sources"]
        proof = facts["agenda_proof"]
        calls.append(("generation", proof["kind"]))
        assert facts["capabilities"]["agenda"] and "saved" not in proof and "code" not in str(proof)
        return Simulator.response(agenda_chat_double.answer(proof))

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", external)
    access = InteractiveAccess(key, "recepcao@local.test", lambda: "synthetic", limit_brl=10)
    with TestClient(
        create_app(root, agenda_demo=True, interactive=access),
        base_url=ORIGIN,
        headers={"Origin": ORIGIN},
    ) as client:
        demo = Reception(client)
        demo.login("recepcao@local.test", password)
        result = client.post(
            "/api/action",
            json=dict(
                action="customer",
                text="Corte",
                operation=uuid4().hex,
                admission=demo.state()["admission"],
            ),
        )
        assert result.status_code == 409 and not calls and not demo.agenda()["customers"]
        chat, ask = demo.send("Quero um corte", confirmed=True)
        assert "dia" in ask
        _, offer = demo.send("amanhã às 14h", chat)
        assert "14h00 com Helena" in offer and "14h15" in offer
        assert "Qual dessas opções" in demo.send("pode marcar", chat)[1]
        assert not demo.agenda()["visits"] and not demo.agenda()["customers"]
        choose(demo, chat, "às 14h com a Helena")
        assert not demo.agenda()["customers"]
        assert "confirmado" in demo.send("Sou Ana Silva", chat)[1]
        assert "14h00" in demo.send("Meus horários", chat)[1]
        assert "16h00" in demo.send("Quero remarcar para amanhã às 16h", chat)[1]
        assert "confirmado" in demo.send("a primeira", chat)[1]
        assert "Quer cancelar" in demo.send("Quero cancelar", chat)[1]
        assert "Cancelamento registrado" in demo.send("sim", chat)[1]
        visits = demo.agenda()["visits"]
        assert len(visits) == 1 and visits[0]["status"] == "cancelled" and visits[0]["start"] == 960
        assert [kind for _, kind in calls[::2]] == [
            "ask_time",
            "options",
            "options",
            "need_name",
            "receipt",
            "list",
            "options",
            "receipt",
            "check",
            "receipt",
        ]
        assert calls[1::2] == [
            ("audit", kind) for stage, kind in calls[::2] if stage == "generation"
        ]
        assert not access.pending


def test_ambiguous_recipient_and_expired_selection(tmp_path):
    root = tmp_path / "test"
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        demo.setup(root, secrets.token_urlsafe(18))
        for text in (
            "quero marcar um corte pro meu filho",
            "quero fazer luzes e levar a Mari pra cortar",
            "Corte amanhã às 14h para Joana",
        ):
            demo.send(text, hold=True)
        for text in ("Dois cortes amanhã às 14h", "Corte e corte amanhã às 14h com Helena"):
            repeated, question = demo.send(text)
            assert "pessoas diferentes" in question and "14h" not in question
            demo.send("pode marcar", repeated)
        chat, result = demo.send("Tem horário pra um corte amanhã às 14?")
        assert "14h00" in result
        demo.send("às 14h com a Helena?", chat)
        assert not demo.agenda()["customers"]
        demo.send("Quero corte amanhã às 14h", chat)
        with demo.store._connect() as db:
            db.execute("UPDATE agenda_dialog SET expires=clock_timestamp()-interval '1 second'")
        demo.send("às 14h com a Helena", chat)
        demo.send("Sou Ana Silva", chat)
        assert not demo.agenda()["customers"] and not demo.agenda()["visits"]
        demo.send("Quero corte amanhã às 14h", chat)
        choose(demo, chat)
        assert "é seu nome" in demo.send("Ana Silva", chat)[1]
        assert not demo.agenda()["customers"]
        demo.post(
            "agenda",
            op="customer",
            key=uuid4().hex,
            name="Ana Silva",
            phone=demo.store.customer(chat),
            preferences="Somente gerência",
        )
        before = demo.agenda()["customers"]
        demo.send("Sim", chat, hold=True)
        assert demo.agenda()["customers"] == before and not demo.agenda()["visits"]


def test_chat_vs_reception_contested_slot(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import date, timedelta
    from threading import Barrier

    root = tmp_path / "test"
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        demo = Reception(client)
        staff = demo.setup(root, secrets.token_urlsafe(18))
        chat, _ = demo.send("Corte amanhã às 14h")
        choose(demo, chat)
        day = (date.fromisoformat(demo.agenda()["today"]) + timedelta(days=1)).isoformat()
        start = Barrier(2)

        def operator():
            start.wait(timeout=5)
            return client.post(
                "/api/agenda",
                json=dict(
                    op="visit",
                    key=uuid4().hex,
                    customer=dict(name="Bia Alves", phone="+00000000888"),
                    day=day,
                    items=[dict(staff=staff, start=840, service="svc-a")],
                ),
            )

        with ThreadPoolExecutor(max_workers=1) as pool:
            competing = pool.submit(operator)
            start.wait(timeout=5)
            reply = demo.send("Meu nome é Ana Silva", chat)[1]
            response = competing.result()
        if response.status_code == 409:
            assert "confirmado" in reply and response.json()["detail"]["alternatives"]
        else:
            assert (
                response.status_code == 200 and "não consegui salvar" in reply and "14h30" in reply
            )
        data = demo.agenda()
        assert len(data["visits"]) == len(data["customers"]) == 1
        assert data["visits"][0]["start"] == 840


def test_agenda_never_accepts_external_channels(tmp_path):
    for config in (dict(channels={}), dict(rehearsal=object())):
        with pytest.raises(ValueError, match="captura"):
            create_app(tmp_path / "test", agenda_demo=True, **config)
