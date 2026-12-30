"""Signed YCloud ingress, disposable PostgreSQL, local Worker and programmed Luna pair."""

import json
import os
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import pytest

pytest.importorskip("psycopg")
from test_crm52 import change
from test_luna_desk49 import api
from test_luna_review52 import scripted_booking
from test_pg_catalog import VOICE
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as base

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.livia_pg.studio import Change, Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated PG and local workerd only",
)
IDS = ["s81", "s25"]


def configure(lab, *, publish=True):
    profile = lab.state.store.pg.profile
    services = [
        dict(
            id=key,
            name=name,
            status="active",
            availability="available",
            duration="fixed",
            minutes=duration,
            price=dict(kind="fixed", cents=cents),
        )
        for key, name, duration, cents in [
            ("s25", "Pedicure", 45, 5000),
            ("s81", "Manicure", 30, 4000),
        ]
    ]
    if publish:
        profile.change(
            "synthetic",
            Change(
                action="publish",
                revision=profile.revision,
                document=Document(personality=VOICE, services=services),
            ),
        )
    lab.calls = []
    lab.answers = []

    def exchange(request):
        wire = json.loads(request.content)
        lab.calls.append(wire)
        schema, answer = lab.answers.pop(0)
        assert schema == wire["text"]["format"]["name"]
        assert wire["store"] is False
        response = Simulator.response(json.dumps(scripted_booking(wire, answer))).json()
        response["usage"].update(input_tokens=500, output_tokens=90, total_tokens=590)
        return httpx.Response(200, json=response)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer


def vote(*refs, **kwargs):
    return "audit52", dict(
        coherent=True,
        order_matches=True if "intake" in refs else None,
        authorized=True,
        contact=True,
        claims=(
            [dict(category="price", references=["prices"])]
            if "prices" in refs
            else [dict(category="operation", references=["intake"])]
            if "intake" in refs
            else []
        ),
        references=["customer", *refs],
        issue=None,
        approved=True,
    ) | kwargs


def ask(lab, text, reply, *, events=(), refs=(), groups=(), intake=None, repair=None, veto=None):
    key = uuid4().hex
    count = len(lab.calls)
    sent = len(lab.sent)
    row = dict(
        refs=["customer", *refs],
        events=[dict(quote=text) | e for e in events],
        message=reply,
        shown=[],
        groups=groups,
        intake=intake,
    )
    if lab.state.store.pg.desk.own_agenda:
        row.pop("intake")
        row.update(agenda=None)
    proof = ["prices"] if groups else ["intake"] if intake else []
    lab.answers = [("reading52", row), veto or vote(*proof)]
    if repair:
        lab.answers.extend([("answer52", dict(message=repair, shown=[])), vote(*proof)])
    for _ in range(2):
        assert post(lab, A, key, text) == 204
    drain(lab, 1)
    assert not lab.answers
    assert len(lab.calls) == count + (4 if repair else 2)
    assert len(lab.sent) == sent + int(not veto)
    if not veto:
        assert lab.sent[-1]["to"] == A and lab.sent[-1]["text"]["body"] == (repair or reply)
    return lab.calls[count:]


@pytest.mark.parametrize("salon", ["external"], indirect=True)
def test_external_composition(salon, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab = salon
    configure(lab)
    day = (datetime.now(ZoneInfo("America/Sao_Paulo")).date() + timedelta(days=2)).isoformat()
    ask(
        lab,
        "qto pra esmaltar pé e mão?",
        "As duas juntas ficam R$ 99.",
        events=[change("query", k) for k in IDS],
        groups=[IDS],
        repair="As duas juntas ficam R$ 90.",
    )
    state = api(lab)
    assert state["externalAgenda"]
    (card,) = state["queue"]["crm"]["customers"]
    assert {(item["service"], item["stage"], item["cents"]) for item in card["leads"]} == {
        ("s25", "quoted", 5000),
        ("s81", "quoted", 4000),
    }
    calls = ask(lab, "e depois de amanhã, rola?", "Qual período ajuda mais?", refs=["h0"])
    author = calls[0]["input"]
    assert [m["role"] for m in author[1:]] == ["user", "assistant", "user"]
    assert author[-2]["content"] == lab.sent[0]["text"]["body"]
    context = json.loads(author[0]["content"])
    assert context["baskets"] == {"@0": IDS}
    assert {i["service"] for i in context["care_context"]["interests"]} == set(IDS)
    ask(lab, "pras duas mesmo", "Sim, pras duas. De manhã ou à tarde?", refs=["h0", "h2"])
    ask(lab, "depois do almoço, umas 14", "Posso pedir à equipe que confira as duas às 14h?")
    with lab.state.store._connect() as db:
        assert not db.execute("SELECT 1 FROM appointment_intakes").fetchone()
        assert db.execute(
            "SELECT count(*) FROM crm_receipts WHERE actor='system:quote'"
        ).fetchone() == (1,)
    text = "isso, pede então"
    calls = ask(
        lab,
        text,
        "Vou pedir pra equipe conferir as duas às 14h.",
        refs=["h0", "h2", "h6", "h7"],
        intake=dict(
            subject="self",
            authorization="given",
            services=IDS,
            day=day,
            period="14h",
            professional=None,
            consent=text,
        ),
    )
    audit = json.loads(calls[-1]["input"][0]["content"])
    assert audit["intake"]["desired_service"] == "Manicure · Pedicure"
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT state,desired_service,preferred_day,preferred_time FROM appointment_intakes"
        ).fetchall() == [("handoff", "Manicure · Pedicure", day, "14h")]
        assert db.execute("SELECT count(*) FROM messages WHERE direction='inbound'").fetchone() == (
            5,
        )
        assert db.execute("SELECT count(*) FROM agenda_records WHERE kind='visits'").fetchone() == (
            0,
        )
        assert db.execute(
            "SELECT count(*) FROM outbound_deliveries WHERE state='accepted'"
        ).fetchone() == (5,)
    queue = api(lab)["queue"]
    assert queue["count"] == 1 and not any(t["kind"] == "return" for t in queue["items"])
    assert lab.state.store.witness.command("status")["models"] == len(lab.calls) == 12


@pytest.mark.parametrize("salon", ["external"], indirect=True)
def test_contact_rejected_independently(salon, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab = salon
    configure(lab)
    day = (datetime.now(ZoneInfo("America/Sao_Paulo")).date() + timedelta(days=2)).isoformat()
    ask(
        lab,
        "Me dá um toque sobre a mão depois de amanhã.",
        "Recebi o pedido.",
        events=[change("callback", "s81", when=day)],
    )
    first = api(lab)["queue"]
    (asked,) = [t for t in first["items"] if t["kind"] == "return" and t["status"] == "open"]
    assert asked["due"] == day
    ask(
        lab,
        "melhor deixar comigo",
        "Recebi o pedido.",
        events=[],
        veto=vote(
            "care_context", approved=False, contact=False, issue="A cliente assume o contato."
        ),
    )
    updated = api(lab)["queue"]
    assert not any(t["kind"] == "return" and t["status"] == "open" for t in updated["items"])
    assert any(t["kind"] == "review" and t["id"] == asked["id"] for t in updated["items"])
    with lab.state.store._connect() as db:
        (policy,) = db.execute(
            "SELECT result FROM crm_turns ORDER BY inbound DESC LIMIT 1"
        ).fetchone()
        assert "s81" in policy["hold"]


@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_assisted_uses_same_context_without_effects(salon, monkeypatch):
    from test_luna_assistance import API, enable, form
    from test_pg_pilot import read

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab = salon
    configure(lab)
    ask(
        lab,
        "adoro tons de goiaba",
        "Que tom lindo!",
        events=[change("preference", field="tom", value="goiaba")],
    )
    enable(lab)
    # In contextual mode the first Luna interprets a request to take over.
    # No phrase, including the one used here, can bypass that decision.
    transfer = "Quero falar com uma pessoa"
    lab.answers = [
        (
            "reading52",
            dict(
                refs=["customer"],
                events=[change("handoff", quote=transfer)],
                message="",
                shown=[],
                groups=[],
                agenda=None,
            ),
        )
    ]
    for idx, body in enumerate([transfer, "e na mão?"]):
        assert post(lab, A, f"transfer-{idx}", body) == 204
        drain(lab, 1)
    assert len(lab.sent) == 1 and len(lab.calls) == 3 and not lab.answers
    (chat,) = api(lab)["chats"]
    person = chat["customer"]
    ref = chat["id"]
    lab.answers = [
        (
            "reading52",
            dict(
                refs=["customer"],
                events=[change("interest", "s81", quote=body)],
                groups=[],
                shown=[],
                message="Você quer o mesmo tom nas mãos?",
            ),
        ),
        vote("care_context"),
    ]
    assert lab.panel.post(API + "suggest", json=form(lab, ref)).json() == {"ready": True}
    preview = read(lab, conversation=ref)["suggestion"]
    assert preview["text"] == "Você quer o mesmo tom nas mãos?"
    assert len(lab.calls) == 5 and len(lab.sent) == 1
    assert "goiaba" in str(json.loads(lab.calls[3]["input"][0]["content"])["care_context"])
    with lab.state.store._connect() as db:
        assert not db.execute("SELECT 1 FROM crm_leads").fetchone()
        assert not db.execute("SELECT 1 FROM appointment_intakes").fetchone()
        assert not db.execute("SELECT 1 FROM agenda_records WHERE kind='visits'").fetchone()
    item = api(lab, "memory/" + person)["memories"][0]
    api(lab, "memory", customer=person, action="delete", id=item["id"], version=item["version"])
    after = read(lab, conversation=ref)
    assert not after["suggestion"] and not after.get("suggestible")
    assert len(lab.calls) == 5 and len(lab.sent) == 1
