"""Signed channel vs. authenticated reception on one disposable internal agenda."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_agenda52 import request
from test_agenda_pg import CLIENT
from test_agenda_pg import post as manual
from test_luna_channel52 import configure
from test_luna_desk49 import api
from test_luna_review52 import answer, data, reading, vote
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as disposable

from rj_studio_ai.livia_pg import agenda, desk, dialogue

salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local Worker only",
    ),
    pytest.mark.parametrize("salon", ["internal"], indirect=True),
]

RECEPTION = "bia@aurora.test"
NAME = "Nina Sá"
INQUIRY = "Sou Nina Sá, dá pra fazer a mão amanhã às 10h?"
OFFER = "Tenho amanhã às 10h, quer que eu marque?"
ACCEPT = "Isso, marca pra mim!"
SUCCESS = "Marquei a manicure pra amanhã às 10h!"
CONFLICT = "Acabaram de ocupar esse horário. Quer que eu veja outro dia?"


def acknowledge(lab, position):
    sent = lab.sent[position - 1]
    assert (
        post(
            lab,
            A,
            f"out-{position}",
            sent["text"]["body"],
            "message.updated",
            externalId=sent["externalId"],
        )
        == 204
    )


def prepare(lab, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    configure(lab)
    schedule = manual(
        lab.panel,
        "staff",
        name="Lara Ramos",
        start=600,
        end=630,
        days=list(range(1, 8)),
        skills=[dict(service="s81", minutes=30)],
    )
    staff = schedule["result"]["id"]
    day = (date.fromisoformat(schedule["today"]) + timedelta(days=1)).isoformat()
    manual(
        lab.panel,
        "grant",
        email=RECEPTION,
        reception=True,
        rights=[dict(staff=staff, read=True, write=True, block=False, fit=False)],
    )
    login(lab.panel, RECEPTION, lab.password)
    view = api(lab, "agenda")
    assert view["reception"] and not view["manager"] and not view["externalAgenda"]
    assert not view["visits"] and not view["staff"][0]["fit"]
    return dict(
        key=uuid4().hex,
        customer=CLIENT,
        day=day,
        status="confirmed",
        items=[dict(staff=staff, service="s81", start=600)],
    )


def deliver_offer(lab, day, monkeypatch):
    inquiry = request("slots", day=day, start="10:00", services=["s81"])
    del inquiry["name"]
    introduction = dict(value=NAME, value_source="customer")
    lab.answers = [
        ("reading52", reading(agenda=inquiry, introduction=introduction)),
        ("audit52", vote("customer", "agenda")),
    ]
    infer = lab.model.infer
    offer = None

    def programmed(wire, remaining_budget):
        nonlocal offer
        if len(lab.calls) == 2:
            (offer,) = data(wire)["result"]["options"]
            lab.answers.extend(
                [
                    ("answer52", dict(message=OFFER, shown=[offer["id"]])),
                    ("audit52", vote("result", claims=[("availability", "result")])),
                ]
            )
        return infer(wire, remaining_budget)

    monkeypatch.setattr(lab.model, "infer", programmed)
    for _ in range(2):
        assert post(lab, A, "inquiry", INQUIRY) == 204
    drain(lab, 1)
    assert [m["text"]["body"] for m in lab.sent] == [OFFER]
    acknowledge(lab, 1)
    assert not lab.answers and len(lab.calls) == 4
    assert offer["day"] == day and offer["arrival"] == "10:00" and offer["finish"] == "10:30"
    assert not api(lab, "agenda")["visits"]
    (card,) = api(lab)["queue"]["crm"]["customers"]
    assert card["name"] == NAME and card["provisional"]
    return offer, card


def race(lab, proposal, channel_first, monkeypatch):
    """Hold the winner's uncommitted INSERT until the contender reaches its lock."""
    approved, inserted, contending = Event(), Event(), Event()
    execute, visit, workspace = dialogue.Calendar.execute, agenda.Book.visit, desk.workspace
    shared = lab.state.store.pg.desk

    def channel(calendar, plan, authorized):
        assert calendar.store is shared and authorized and plan.op == "book"
        approved.set()
        if not channel_first:
            assert inserted.wait(10)
            contending.set()
        return execute(calendar, plan, authorized)

    def panel(company):
        live = workspace(company)
        assert live is shared
        if channel_first:
            assert inserted.wait(10)
            contending.set()
        return live

    def save(book, form):
        result = visit(book, form)
        if form.op == "visit":
            assert book.ai == channel_first
            inserted.set()
            assert contending.wait(10)
        return result

    with monkeypatch.context() as hooks, ThreadPoolExecutor(1) as pool:
        hooks.setattr(dialogue.Calendar, "execute", channel)
        hooks.setattr(desk, "workspace", panel)
        hooks.setattr(agenda.Book, "visit", save)
        processing = pool.submit(drain, lab, 1)
        assert approved.wait(10)
        result = manual(lab.panel, "visit", 409 if channel_first else 200, **proposal)
        processing.result(15)
    assert inserted.is_set() and contending.is_set()
    return result


@pytest.mark.parametrize("channel_first", [False, True], ids=["reception", "channel"])
def test_last_slot_has_one_owner_one_receipt_and_one_truth(salon, monkeypatch, channel_first):
    lab = salon
    proposal = prepare(lab, monkeypatch)
    offer, initial = deliver_offer(lab, proposal["day"], monkeypatch)
    job = request("book", services=[], offer=offer["id"], consent="customer")
    del job["name"]
    lab.answers = [
        ("reading52", reading(SUCCESS, agenda=job, introduction=None)),
        (
            "audit52",
            vote(
                "customer",
                "agenda",
                "conditional",
                claims=[("operation", "conditional")],
                booking_claim="book",
            ),
        ),
    ]
    if not channel_first:
        lab.answers += [
            ("answer52", answer(CONFLICT)),
            ("audit52", vote("result", claims=[("fact", "result")])),
        ]
    assert post(lab, A, "choice", ACCEPT) == 204
    first = race(lab, proposal, channel_first, monkeypatch)
    assert data(lab.calls[5])["conditional"] == offer
    if not channel_first:
        for wire in lab.calls[6:]:
            payload = data(wire)
            assert not payload["agenda"]["offers"] and "conditional" not in payload
            assert payload["result"]["conflict"] and SUCCESS not in str(payload)
            assert all(o["day"] != proposal["day"] for o in payload["result"]["options"])

    for replay in (False, True):
        if replay:
            assert post(lab, A, "inquiry", INQUIRY) == 204
            assert post(lab, A, "choice", ACCEPT) == 204
            acknowledge(lab, 1)
            drain(lab, 1)
            retry = manual(lab.panel, "visit", 409 if channel_first else 200, **proposal)
            key = "detail" if channel_first else "result"
            assert retry[key] == first[key]
        assert not lab.answers and len(lab.calls) == (6 if channel_first else 8)
        reply = SUCCESS if channel_first else CONFLICT
        assert [(m["to"], m["text"]["body"]) for m in lab.sent] == [(A, OFFER), (A, reply)]
        acknowledge(lab, 2)
        state = api(lab)
        (chat,) = state["chats"]
        assert state["connectedCare"] and state["reception"]
        assert chat["control"] == "auto" and not chat["pending"] and not chat["issue"]
        assert [m["text"] for m in chat["messages"]] == [INQUIRY, OFFER, ACCEPT, reply]
        schedule = api(lab, "agenda")
        (visit,) = schedule["visits"]
        (owner,) = schedule["customers"]
        assert (visit["day"], visit["start"], visit["end"]) == (proposal["day"], 600, 630)
        assert visit["status"] == "confirmed" and visit["version"] == 1
        assert visit["customer"] == owner["id"] and not visit["fit"]
        assert visit["origin"] == ("WhatsApp" if channel_first else "Recepção")
        assert owner["name"] == (NAME if channel_first else CLIENT["name"])
        cards = state["queue"]["crm"]["customers"]
        (card,) = [c for c in cards if c["conversation"] == chat["id"]]
        assert card["id"] == initial["id"] and card["name"] == NAME
        (lead,) = card["leads"]
        assert lead["service"] == "s81"
        if channel_first:
            assert not card["provisional"] and card["id"] == owner["id"]
            assert lead["stage"] == "booked" and lead["visit"] == visit["id"]
        else:
            assert card["provisional"] and card["id"] != owner["id"]
            assert lead["stage"] != "booked" and not lead["visit"]
            assert first["result"]["id"] == visit["id"]
        with lab.state.store._connect() as db:
            assert db.execute(
                "SELECT actor, result->>'id' FROM agenda_receipts "
                "WHERE operation LIKE 'agenda:%:visit' OR operation=?",
                (proposal["key"],),
            ).fetchall() == [("Lívia" if channel_first else RECEPTION, visit["id"])]
            assert db.execute(
                "SELECT state->'receipt'->>'id' FROM agenda_dialog "
                "WHERE state->'receipt' IS NOT NULL"
            ).fetchall() == ([(visit["id"],)] if channel_first else [])
            assert db.execute(
                "SELECT count(*) FROM messages WHERE direction='inbound'"
            ).fetchone() == (2,)
            assert db.execute(
                "SELECT count(*) FROM outbound_deliveries WHERE state='delivered'"
            ).fetchone() == (2,)
            (last,) = db.execute(
                "SELECT details::jsonb FROM private_turns ORDER BY inbound DESC LIMIT 1"
            ).fetchone()
            assert last["status"] == "approved"
            proof = last["evidence"]["agenda_proof"]
            if channel_first:
                assert last["receipt_reported"] and proof["kind"] == "receipt"
                assert proof["saved"] == dict(id=visit["id"], version=1)
            else:
                assert not last.get("receipt_reported") and proof["conflict"]
                assert "saved" not in proof
