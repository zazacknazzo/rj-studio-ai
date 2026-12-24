"""Signed provider ingress and real local Worker with captured Responses/YCloud HTTP."""

import json
import os
from uuid import uuid4

import httpx
import pytest

pytest.importorskip("psycopg")
from test_pg_catalog import SERVICE, VOICE
from test_pg_pilot import A, B, drain, post
from test_pg_pilot import salon as base

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.livia_pg.studio import Change, Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="local PG and workerd only",
)


def configure(lab):
    profile = lab.state.store.pg.profile
    service = dict(SERVICE, duration="fixed", minutes=30, price=dict(kind="fixed", cents=8800))
    profile.change(
        "synthetic",
        Change(
            action="publish",
            revision=profile.revision,
            document=Document(personality=VOICE, services=[service]),
        ),
    )
    calls = []

    def exchange(request):
        wire = json.loads(request.content)
        calls.append(wire)
        assert wire["store"] is False
        if wire.get("text", {}).get("format", {}).get("name") == "factual_audit":
            data = json.loads(wire["input"][0]["content"])
            evidence = data["evidence"]
            refs = ["agenda_proof"] if "agenda_proof" in evidence["sources"] else ["capabilities"]
            result = json.dumps(
                dict(
                    company=evidence["company"],
                    version=evidence["version"],
                    approved=True,
                    claims=[
                        dict(
                            category="agenda",
                            excerpt=data["proposal"],
                            references=refs,
                            status="supported",
                            reason="Fonte do sistema",
                        )
                    ],
                )
            )
        elif "text" in wire:
            extra = {}
            if "events" in wire["text"]["format"]["schema"]["properties"]:
                extra["events"] = [
                    dict(
                        kind="check_request",
                        subject="self",
                        quote=wire["input"][-1]["content"],
                        service=None,
                        when=None,
                        condition=None,
                    )
                ]
            result = json.dumps(
                dict(
                    message="Vou pedir à equipe para verificar esse horário.",
                    **extra,
                    pedido=dict(
                        servicos=["corte"], dia="amanhã", periodo="às 13h", profissional=None
                    ),
                )
            )
        else:
            raw = wire["instructions"].split("Base para consulta privada\n")[1].split("\n")[0]
            proof = json.loads(raw)["sources"]["agenda_proof"]
            kind = proof["kind"]
            if kind == "options":
                result = (
                    "Para "
                    + proof["service"]
                    + ", você prefere qual?\n"
                    + "\n".join(s["time"] for s in proof["options"])
                )
            elif kind == "receipt":
                result = ("Cancelei " if proof["cancelled"] else "Reservei ") + proof["visit"] + "."
            elif kind == "check":
                result = "Quer cancelar " + proof["visit"] + "?"
            elif kind == "need_name":
                result = "É para você? Qual seu nome completo?"
            else:
                result = "Como posso ajudar?"
        data = Simulator.response(result).json()
        data["usage"].update(input_tokens=500, output_tokens=25, total_tokens=525)
        return httpx.Response(200, json=data)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    return calls


def api(lab, path="state", **body):
    url = "/api/" + path
    result = lab.panel.post(url, json=body) if body else lab.panel.get(url)
    assert result.status_code == 200, (result.status_code, result.text[:150])
    return result.json()


@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_operational_booking(salon):
    lab = salon
    calls = configure(lab)
    api(
        lab,
        "agenda",
        op="staff",
        key=uuid4().hex,
        name="Cecília Maia",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service="svc-a", minutes=30)],
    )

    def ask(text):
        uid = uuid4().hex
        assert post(lab, A, uid, text) == 204
        assert post(lab, A, uid, text) == 204
        before = len(lab.sent)
        drain(lab, 1)
        assert len(lab.sent) == before + 1
        answer = lab.sent[-1]["text"]["body"]
        for _ in range(2):
            assert (
                post(
                    lab,
                    A,
                    f"out-{len(lab.sent)}",
                    answer,
                    "message.updated",
                    externalId=lab.sent[-1]["externalId"],
                )
                == 204
            )
        return answer

    assert "13h00" in ask("Dá para fazer corte amanhã às 13h?")
    assert "nome" in ask("Pode reservar o primeiro")
    assert "Reservei" in ask("Meu nome é Marina Queiroz")
    state = api(lab)
    assert state["connectedCare"]
    (card,) = state["queue"]["crm"]["customers"]
    (visit,) = api(lab, "agenda")["visits"]
    assert card["id"] == visit["customer"] and card["conversation"] == state["chats"][0]["id"]
    assert visit["start"] == 780 and visit["origin"] == "WhatsApp"
    assert "15h00" in ask("Quero remarcar para amanhã às 15h")
    assert "Reservei" in ask("Pode remarcar o primeiro")
    (moved,) = api(lab, "agenda")["visits"]
    assert moved["start"] == 900 and moved["id"] == visit["id"]
    assert "cancelar" in ask("Quero cancelar meu horário")
    assert "Cancelei" in ask("Pode cancelar")
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT body->>'status' FROM agenda_records WHERE kind='visits'"
        ).fetchall() == [("cancelled",)]
        assert db.execute(
            "SELECT count(*) FROM agenda_dialog WHERE state->>'receipt' IS NOT NULL"
        ).fetchone() == (3,)
        assert db.execute(
            "SELECT count(*) FROM outbound_deliveries WHERE state='delivered'"
        ).fetchone() == (7,)
    assert lab.state.store.witness.command("status")["models"] == len(calls) == 14
    assert post(lab, B, "human", "Quero falar com uma pessoa") == 204
    drain(lab, 1)
    state = api(lab)
    assert state["queue"]["count"] == 1 and len(state["chats"]) == 2


@pytest.mark.parametrize("salon", ["external"], indirect=True)
@pytest.mark.parametrize("interpretation", ["off", "apply"])
def test_external_agenda_and_human_operator(salon, monkeypatch, interpretation):
    monkeypatch.setenv("LIVIA_INTERPRETATION", interpretation)
    from inbox_lab import login

    lab = salon
    configure(lab)
    api(
        lab,
        "agenda",
        op="grant",
        key=uuid4().hex,
        email="bia@aurora.test",
        reception=True,
        rights=[],
    )
    assert post(lab, A, "ret", "Quero corte amanhã às 13h") == 204
    drain(lab, 1)
    assert len(lab.sent) == 1
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM appointment_intakes").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM agenda_records WHERE kind='visits'").fetchone() == (
            0,
        )
    login(lab.panel, "bia@aurora.test", lab.password)
    state = api(lab)
    assert state["externalAgenda"] and state["reception"] and "budget" not in state
    company = lab.state.store.pg.gate.store
    channel = company.external_channel
    try:
        company.external_channel = None
        assert lab.panel.get("/api/state").status_code == 503
    finally:
        company.external_channel = channel
    assert state["queue"]["count"] == 1
    assert (
        lab.panel.post(
            "/api/agenda", json=dict(op="next", key=uuid4().hex, day=state["queue"]["today"])
        ).status_code
        == 409
    )
    (chat,) = state["chats"]
    ref = chat["id"]

    def action(verb):
        cursor = api(lab)["chats"][0]["review"]
        api(
            lab,
            "real/inbox/action",
            action=verb,
            conversation=ref,
            cursor=cursor,
            confirmed=True,
            operation=uuid4().hex,
        )

    action("take")
    chat = api(lab)["chats"][0]
    assert chat["can_reply"]
    command = dict(
        conversation=ref,
        cursor=chat["review"],
        operation=uuid4().hex,
        confirmed=True,
        text="Vou verificar na agenda do salão.",
    )
    for _ in range(2):
        api(lab, "real/inbox/reply", **command)
    assert api(lab, "real/inbox/receipt", **command) == dict(captured=True, uncertain=False)
    assert (
        lab.panel.post(
            "/api/real/inbox/receipt", json=command | {"text": "Outro corpo"}
        ).status_code
        == 409
    )
    action("resolve")
    assert api(lab)["chats"][0]["manual"]
    action("return")
    assert not api(lab)["chats"][0]["manual"]
    drain(lab, 1)
    assert len(lab.sent) == 2
    assert not api(lab, "agenda")["visits"]
    assert post(lab, A, "echo", "Eu continuo", "smb.message.echoes") == 204
    assert api(lab)["chats"][0]["manual"]
    assert post(lab, A, "stop", "PARE") == 204
    drain(lab, 1)
    assert not lab.state.journal.permits_generation(A) and len(lab.sent) == 2


@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_delayed_authorization(salon):
    from datetime import UTC, datetime

    lab = salon
    configure(lab)
    api(
        lab,
        "agenda",
        op="staff",
        key=uuid4().hex,
        name="Helena Maia",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service="svc-a", minutes=30)],
    )

    def ask(text, **kw):
        assert post(lab, A, uuid4().hex, text, **kw) == 204
        drain(lab, 1)

    ask("Meu nome é Beatriz Lemos")
    prior = datetime.now(UTC).isoformat()
    ask("Posso fazer corte amanhã às 13h?")
    assert "13h00" in lab.sent[-1]["text"]["body"]
    ask("Pode reservar o primeiro", sendTime=prior)
    assert not api(lab, "agenda")["visits"]
    assert len(lab.sent) == 2 and api(lab)["chats"][0]["pending"]
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM memory_events WHERE result='late'").fetchone() == (
            1,
        )


@pytest.mark.parametrize("salon", ["external"], indirect=True)
def test_connected_transfer_then_manager_recovery(salon):
    from inbox_lab import login

    lab = salon
    configure(lab)
    api(
        lab,
        "agenda",
        op="grant",
        key=uuid4().hex,
        email="bia@aurora.test",
        reception=True,
        rights=[],
    )
    assert post(lab, A, "switch", "Quero falar com uma pessoa") == 204
    drain(lab, 1)

    def read():
        return api(lab)["chats"][0]

    def take():
        c = read()
        api(
            lab,
            "real/inbox/action",
            conversation=c["id"],
            cursor=c["review"],
            action="take",
            operation=uuid4().hex,
            confirmed=True,
        )
        assert read()["can_reply"]

    take()
    current = read()
    api(
        lab,
        "tasks/transfer",
        conversation=current["id"],
        review=current["review"],
        operation=uuid4().hex,
        owner="bia@aurora.test",
    )
    assert read()["recover"] and not read()["can_reply"]
    login(lab.panel, "bia@aurora.test", lab.password)
    held = read()
    assert held["can_reply"]
    login(lab.panel, "ana@aurora.test", lab.password)
    take()
    login(lab.panel, "bia@aurora.test", lab.password)
    assert not read()["can_reply"] and not read()["recover"]
    assert (
        lab.panel.post(
            "/api/real/inbox/reply",
            json=dict(
                conversation=held["id"],
                cursor=held["review"],
                text="Resposta atrasada",
                operation=uuid4().hex,
                confirmed=True,
            ),
        ).status_code
        == 409
    )
    assert not lab.sent
