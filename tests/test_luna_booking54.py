"""Signed WhatsApp burst into the personal desk, with local Worker and mock HTTP."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event

import httpx
import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_agenda52 import request
from test_luna_owner54 import setup, window
from test_luna_review52 import reading, scripted_booking, vote
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as disposable

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


@pytest.mark.parametrize("interrupted", [0, -1, 1, 2, 3, 4])
def test_signed_choice_then_lowercase_name(salon, tmp_path, monkeypatch, interrupted):
    lab = setup(salon, tmp_path, monkeypatch)
    if interrupted >= 2:
        assert lab.ops.post("/ops/pause").status_code == 200
        window(lab, max_calls=16, max_microbrl=1671168)
        assert lab.ops.post("/ops/resume").status_code == 200
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())

    def api(path):
        response = lab.operator.get("/api/" + path)
        assert response.status_code == 200
        return response.json()

    today = date.fromisoformat(api("agenda")["today"])
    day = (today + timedelta(days=(1 - today.weekday()) % 7 or 7)).isoformat()
    inquiry = "tem como fazer pé e mão na próxima terça às 10h?"
    offered = "Tenho às 10h. Quer marcar?"
    choice = "marca as duas às 10h então"
    name = "meu nome é inês da luz"
    burst = choice + "\n" + name
    confirmed = "Inês, ficou marcado pra terça às 10h!"
    services = ["s25", "s81"]
    offer = None
    stages = []
    started, resume = Event(), Event()

    def exchange(req):
        nonlocal offer
        wire = json.loads(req.content)
        stage = wire["text"]["format"]["name"]
        stages.append(stage)
        data = json.loads(wire["input"][0]["content"])
        assert wire["store"] is False
        if interrupted > 0 and len(stages) == 4 + interrupted:
            started.set()
            assert resume.wait(10)
        if stage == "reading52":
            if not offer:
                job = request("slots", services=services, day=day, start="10:00")
                result = reading(agenda=job, introduction=None)
            elif interrupted > 0 and len(stages) == 5:
                assert wire["input"][-1]["content"] == choice
                job = request("book", services=[], offer=offer["id"], consent="customer")
                result = reading(agenda=job, introduction=None)
            else:
                assert data["agenda"]["offers"] == [offer]
                if interrupted:
                    assert data["agenda"]["unanswered"] == ["h2"]
                    assert wire["input"][-2:] == [
                        dict(role="user", content=t) for t in (choice, name)
                    ]
                else:
                    assert wire["input"][-1] == dict(role="user", content=burst)
                job = request("book", services=[], offer=offer["id"], consent="customer")
                result = reading(
                    agenda=job,
                    refs=["h2", "customer"] if interrupted else ["customer"],
                    introduction=dict(value="Inês da Luz", value_source="customer"),
                )
            del job["name"]
        elif interrupted and 5 < len(stages) <= 4 + interrupted:
            if stage == "answer52":
                assert data["result"]["kind"] == "need_name"
                result = dict(message="Qual seu nome completo?", shown=[])
            else:
                assert stage == "audit52" and data["customer"] == choice
                result = vote("customer", "agenda")
        elif stage == "audit52":
            if data["phase"] == "plan":
                if offer:
                    if interrupted:
                        assert data["h2"] == dict(role="user", content=choice)
                        assert data["agenda"]["unanswered"] == ["h2"]
                    assert data["customer"] == (name if interrupted else burst)
                    assert data["reading"]["agenda"]["consent"] == data["customer"]
                    assert data["reading"]["agenda"]["services"] == services
                result = vote("customer", "agenda", *(["h2"] if interrupted and offer else []))
            elif data["result"]["kind"] == "options":
                result = vote("result", claims=[("availability", "result")])
            else:
                result = vote("result", claims=[("operation", "result")], booking_claim="book")
        else:
            assert stage == "answer52"
            proof = data["result"]
            if not offer:
                assert proof["kind"] == "options" and proof["exact"]
                (offer,) = proof["options"]
                result = dict(message=offered, shown=[offer["id"]])
            else:
                assert proof["kind"] == "receipt" and proof["completed"] == "book"
                result = dict(message=confirmed, shown=[])
        response = Simulator.response(json.dumps(scripted_booking(wire, result))).json()
        response["usage"].update(input_tokens=500, output_tokens=90, total_tokens=590)
        return httpx.Response(200, json=response)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    assert post(lab, A, "inquiry", inquiry) == 204
    drain(lab, 1)
    assert [m["text"]["body"] for m in lab.sent] == [offered]
    assert not api("agenda")["visits"]
    (initial,) = api("state")["queue"]["crm"]["customers"]
    assert initial["provisional"] and not initial["name"]

    # The name and the authorization travel as separate signed messages.
    expected = ["reading52", "audit52", "answer52", "audit52"]
    if interrupted == -1:
        from rj_studio_ai.livia_pg.ycloud import ChannelResponder

        build = ChannelResponder._build_context

        def preparing(self, claim, message, deadline):
            context = build(self, claim, message, deadline)
            if message.body == choice:
                started.set()
                assert resume.wait(10)
            return context

        monkeypatch.setattr(ChannelResponder, "_build_context", preparing)
    if interrupted:
        assert post(lab, A, "choice", choice) == 204
        with ThreadPoolExecutor(2) as pool:
            processing = pool.submit(drain, lab, 1)
            try:
                assert started.wait(10)
                assert pool.submit(post, lab, A, "name", name).result(5) == 204
            finally:
                resume.set()
            processing.result(15)
        assert not api("agenda")["visits"] and len(lab.sent) == 1
    for _ in range(2):
        assert post(lab, A, "choice", choice) == 204
        assert post(lab, A, "name", name) == 204
        drain(lab, 1)
        assert stages == expected + expected[: max(0, interrupted)] + expected
        assert [(m["to"], m["text"]["body"]) for m in lab.sent] == [(A, offered), (A, confirmed)]
        view = api("agenda")
        (visit,) = view["visits"]
        (customer,) = view["customers"]
        (card,) = api("state")["queue"]["crm"]["customers"]
        assert initial["id"] == card["id"] == visit["customer"] == customer["id"]
        assert card["name"] == customer["name"] and card["name"].casefold() == "inês da luz"
        assert not card["provisional"] and visit["day"] == day and visit["version"] == 1
        assert [(i["service"], i["start"], i["end"]) for i in visit["items"]] == [
            ("s25", 600, 645),
            ("s81", 645, 675),
        ]
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM messages WHERE direction='inbound'").fetchone() == (
            3,
        )
        assert db.execute(
            "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
        ).fetchone() == (1,)
    usage = lab.state.store.witness.command("status")["owner_usage"]
    assert usage["calls"] == len(stages) and usage["submissions"] == 2


@pytest.mark.parametrize("withdraw", [False, True])
@pytest.mark.parametrize("known", [False, True])
def test_signed_conditional_booking(salon, tmp_path, monkeypatch, withdraw, known):
    """Only release the audited confirmation after a single matching commit."""
    conditional_booking(salon, tmp_path, monkeypatch, withdraw, known)


def test_return_answers_without_reusing_an_offer_from_before_takeover(salon, tmp_path, monkeypatch):
    conditional_booking(salon, tmp_path, monkeypatch, False, False, returned=True)


def conditional_booking(salon, tmp_path, monkeypatch, withdraw, known, *, returned=False):
    lab = setup(salon, tmp_path, monkeypatch, operator_replies=returned)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())

    def api(path):
        response = lab.operator.get("/api/" + path)
        assert response.status_code == 200
        return response.json()

    def receipts():
        with lab.state.store._connect() as db:
            return db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone()[0]

    today = date.fromisoformat(api("agenda")["today"])
    day = (today + timedelta(days=(1 - today.weekday()) % 7 or 7)).isoformat()
    inquiry = "terça às dez tem pé e mão?"
    offered = "Tenho sim, das 10h às 11h15. Quer marcar?"
    choice = "fecha os dois às dez, meu nome é laís reis"
    initial_name = None
    if known:
        inquiry = "sou laís reis, " + inquiry
        initial_name = dict(value="Laís Reis", value_source="customer")
        choice = "fecha os dois às dez"
    confirmed = "Laís, deixei pé e mão marcados pra terça às 10h!"
    job = request("slots", services=["s25", "s81"], day=day, start="10:00")
    del job["name"]
    lab.answers = [
        ("reading52", reading(agenda=job, introduction=initial_name)),
        ("audit52", vote("customer", "agenda")),
    ]
    started, resume = Event(), Event()
    infer = lab.model.infer
    offer = None

    def programmed(wire, remaining_budget):
        nonlocal offer
        if len(lab.calls) == 2:
            proof = json.loads(wire["input"][0]["content"])["result"]
            (offer,) = proof["options"]
            lab.answers.extend(
                [
                    ("answer52", dict(message=offered, shown=[offer["id"]])),
                    ("audit52", vote("result", claims=[("availability", "result")])),
                ]
            )
        if len(lab.calls) == 5:
            started.set()
            assert resume.wait(10)
        return infer(wire, remaining_budget)

    monkeypatch.setattr(lab.model, "infer", programmed)
    assert post(lab, A, "inquiry", inquiry) == 204
    drain(lab, 1)
    assert len(lab.calls) == 4 and not lab.answers
    assert [m["text"]["body"] for m in lab.sent] == [offered]
    (initial,) = api("state")["queue"]["crm"]["customers"]
    assert initial["provisional"]
    assert (initial["name"] or "").casefold() == ("laís reis" if known else "")

    if returned:
        from test_owner_return50 import action, answer, chat

        # The reviewed question is eligible again. An old slot is not a
        # current booking capability after operator intervention.
        action(lab, chat(lab), "take")
        assert post(lab, A, "choice", choice) == 204
        action(lab, chat(lab), "return", resume_pending=True)
        resume.set()
        reply = "Posso conferir de novo esse horário pra você?"
        answer(lab, reply)
        drain(lab, 2)
        assert len(lab.calls) == 6 and not lab.answers
        turn = lab.calls[4]["input"]
        assert not json.loads(turn[0]["content"])["agenda"]["offers"]
        assert turn[-1]["content"] == choice
        assert [m["text"]["body"] for m in lab.sent] == [offered, reply]
        assert receipts() == 0 and not api("agenda")["visits"]
        return

    job = request("book", services=[], offer=offer["id"], consent="customer")
    del job["name"]
    proposal = reading(
        message=confirmed,
        agenda=job,
        introduction=dict(value="Laís Reis", value_source="customer"),
    )
    approval = vote(
        "customer",
        "agenda",
        "conditional",
        claims=[("operation", "conditional")],
        booking_claim="book",
    )
    if known:
        approval["references"].append("h0")
        approval["identity_echo_review"] = dict(
            source="h0", name="laís reis", customer="same_holder"
        )
    lab.answers = [("reading52", proposal), ("audit52", approval)]
    assert post(lab, A, "choice", choice) == 204
    with ThreadPoolExecutor(2) as pool:
        processing = pool.submit(drain, lab, 1)
        try:
            assert started.wait(10)
            assert receipts() == 0 and len(lab.sent) == 1
            if withdraw:
                assert pool.submit(post, lab, A, "withdraw", "pera, não marca").result(5) == 204
        finally:
            resume.set()
        processing.result(15)
    assert len(lab.calls) == 6 and not lab.answers
    audit = json.loads(lab.calls[5]["input"][0]["content"])
    if known:
        assert audit["agenda"]["identity"]["source"] == "declared_contact"
        assert not any(e["kind"] == "introduction" for e in audit["reading"]["events"])
    assert audit["phase"] == "conditional"
    assert audit["proposal"] == dict(message=confirmed, shown=[])
    assert audit["conditional"] == offer
    if withdraw:
        assert not api("agenda")["visits"] and receipts() == 0 and len(lab.sent) == 1
        reply = "Claro, vou aguardar."
        lab.answers = [
            ("reading52", reading(reply, agenda=None, introduction=None)),
            ("audit52", vote("customer")),
        ]
    else:
        assert receipts() == 1 and len(lab.sent) == 2
        reply = confirmed

    # Replaying the signed request must never restart the booking.
    assert post(lab, A, "choice", choice) == 204
    drain(lab, 1)
    assert [(m["to"], m["text"]["body"]) for m in lab.sent] == [(A, offered), (A, reply)]
    usage = lab.state.store.witness.command("status")["owner_usage"]
    assert usage["calls"] == len(lab.calls) == (8 if withdraw else 6)
    assert usage["submissions"] == 2 and not lab.answers
    view = api("agenda")
    if withdraw:
        assert not view["visits"] and receipts() == 0
        return
    (visit,) = view["visits"]
    (customer,) = view["customers"]
    (card,) = api("state")["queue"]["crm"]["customers"]
    assert initial["id"] == card["id"] == visit["customer"] == customer["id"]
    assert card["name"] == customer["name"] and card["name"].casefold() == "laís reis"
    assert not card["provisional"] and visit["day"] == day and visit["version"] == 1
    assert [(i["service"], i["start"], i["end"]) for i in visit["items"]] == [
        ("s25", 600, 645),
        ("s81", 645, 675),
    ]
    assert receipts() == 1
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT details::jsonb->>'receipt_reported' FROM private_turns "
            "ORDER BY inbound DESC LIMIT 1"
        ).fetchone() == ("true",)
