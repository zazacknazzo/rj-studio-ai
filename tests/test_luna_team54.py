"""Signed WhatsApp and three concurrent staff sessions in one disposable internal desk."""

import json
import os
from contextlib import ExitStack, closing
from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
from test_agenda52 import request
from test_agenda_pg import CLIENT, get, item, login, post
from test_luna_channel52 import configure
from test_luna_review52 import reading, vote
from test_pg_pilot import A, drain
from test_pg_pilot import post as webhook
from test_pg_pilot import salon as isolated

from rj_studio_ai.livia_pg import app

salon = isolated
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["internal"], indirect=True),
]
DESK = "bia@aurora.test"
PRO = "sol@aurora.test"
SERVICES = ["s25", "s81"]


@pytest.fixture
def sessions(salon, tmp_path):
    with ExitStack() as stack:

        def signed(email, password):
            client = stack.enter_context(
                closing(TestClient(salon.ui, base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}))
            )
            login(client, email, password)
            return client

        admin = signed(*(tmp_path / "accounts/admin.txt").read_text().splitlines())
        (company,) = salon.ui.state.pumps
        user = dict(
            email=PRO, company=company, role="operator", active=True, password=salon.password
        )
        admin.post("/api/admin/user", json=user).raise_for_status()
        yield salon.panel, signed(DESK, salon.password), signed(PRO, salon.password)


def read(client, path="state"):
    response = client.get("/api/" + path)
    response.raise_for_status()
    return response.json()


def setup_book(manager, desk, pro):
    def staff(name, skills):
        return post(
            manager, "staff", name=name, days=list(range(1, 8)), start=480, end=1140, skills=skills
        )["result"]["id"]

    skills = [dict(service="s25", minutes=45), dict(service="s81", minutes=30)]
    sol = staff("Sol Melo", skills)
    other = staff("Lia Dias", skills[1:])
    for email in (DESK, PRO):
        rights = [dict(staff=sol, read=True, write=email == DESK, block=email == DESK, fit=False)]
        post(manager, "grant", email=email, home=sol, reception=email == DESK, rights=rights)

    day = (date.fromisoformat(get(manager)["today"]) + timedelta(days=1)).isoformat()
    manual = post(manager, "visit", day=day, customer=CLIENT, items=[item(other, 900, "s81")])
    (private,) = manual["visits"]
    assert private["origin"] == "Recepção"
    assert get(desk)["visits"] == get(pro)["visits"] == []
    assert read(desk)["reception"] and "budget" not in read(desk)
    assert read(pro)["restricted"] and not read(pro)["chats"]
    assert pro.get("/api/crm").status_code == desk.get("/api/config").status_code == 403
    post(desk, "grant", 403, email=PRO, rights=[])
    block = dict(day=day, staff=sol, start=840, end=900, reason="Pausa")
    post(pro, "block", 403, **block)
    post(desk, "block", **block)
    return sol, day, private


def turn(lab, key, text, plan, reply, category):
    """Only program provider responses. Use the actual offer selected from the tool result."""
    assert not lab.answers
    start = len(lab.calls)
    sent = len(lab.sent)
    lab.answers.extend([("reading52", plan), ("audit52", vote("customer", "agenda"))])
    infer = lab.model.infer

    def programmed(wire, remaining_budget):
        if len(lab.calls) == start + 2:
            result = json.loads(wire["input"][0]["content"])["result"]
            shown = [opt["id"] for opt in result.get("options", [])[:1]]
            claim = vote("result", claims=[(category, "result")])
            if category == "operation":
                claim["booking_claim"] = "book"
            lab.answers.extend(
                [
                    ("answer52", dict(message=reply, shown=shown)),
                    ("audit52", claim),
                ]
            )
        return infer(wire, remaining_budget)

    lab.model.infer = programmed
    try:
        for _ in range(2):
            assert webhook(lab, A, key, text) == 204
        drain(lab, 1)
    finally:
        lab.model.infer = infer
    calls = lab.calls[start:]
    assert [c["text"]["format"]["name"] for c in calls] == [
        "reading52",
        "audit52",
        "answer52",
        "audit52",
    ]
    assert not lab.answers
    assert [(m["to"], m["text"]["body"]) for m in lab.sent[sent:]] == [(A, reply)]
    sent_id = lab.sent[-1]["externalId"]
    assert webhook(lab, A, f"out-{sent + 1}", reply, "message.updated", externalId=sent_id) == 204
    data = [json.loads(c["input"][0]["content"]) for c in calls]
    return data[0]["agenda"], data[2]["result"]


def linked(client, conversation):
    state = read(client)
    assert state["connectedCare"] and not state["externalAgenda"]
    assert state["canBook"] and state["queue"]["crm"]["canBook"]
    (chat,) = state["chats"]
    assert chat["id"] == conversation
    (card,) = [c for c in read(client, "crm")["customers"] if c["conversation"] == conversation]
    assert card in state["queue"]["crm"]["customers"]
    agenda = get(client)
    (contact,) = [c for c in agenda["customers"] if c["conversation"] == conversation]
    (visit,) = [v for v in agenda["visits"] if v["customer"] == card["id"]]
    assert card["id"] == contact["id"] and card["name"] == "Vera Reis"
    assert visit["origin"] == "WhatsApp" and visit["status"] == "confirmed"
    assert card["nextVisit"] == {k: visit[k] for k in ("id", "day", "start", "status")}
    assert sorted((lead["service"], lead["visit"], lead["stage"]) for lead in card["leads"]) == [
        (s, visit["id"], "booked") for s in SERVICES
    ]
    return visit


def task(client, customer):
    (row,) = [
        t
        for t in read(client)["queue"]["items"]
        if t["kind"] == "manual" and t["customer"] == customer
    ]
    return row


def intervene(lab, desk, manager, ref):
    def command():
        (chat,) = read(desk)["chats"]
        assert chat["id"] == ref
        return dict(conversation=ref, cursor=chat["review"], operation=uuid4().hex, confirmed=True)

    base = "/api/real/inbox/"
    desk.post(base + "action", json=dict(command(), action="take")).raise_for_status()
    assert webhook(lab, A, "human", "Obrigada, até amanhã!") == 204
    drain(lab, 1)
    assert len(lab.calls) == 12 and len(lab.sent) == 3
    assert read(desk)["chats"][0]["can_reply"]
    assert not read(manager)["chats"][0]["can_reply"]
    reply = dict(command(), text="Até amanhã, Vera!")
    for _ in range(2):
        desk.post(base + "reply", json=reply).raise_for_status()
    desk.post(base + "action", json=dict(command(), action="return")).raise_for_status()
    drain(lab, 1)
    assert not read(manager)["chats"][0]["manual"]
    assert len(lab.calls) == 12 and len(lab.sent) == 4
    assert lab.sent[-1]["to"] == A and lab.sent[-1]["text"]["body"] == reply["text"]
    return reply


def test_signed_team_and_restart(salon, sessions, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab = salon
    manager, desk, pro = sessions
    configure(lab)
    sol, day, private = setup_book(manager, desk, pro)

    # A real block from reception changes the offers seen through the signed transport.
    slots = request("slots", services=SERVICES, day=day, start="14:00", earliest="14:00")
    _, proof = turn(
        lab,
        "search",
        "Tem pé e mão amanhã às 14h? Pode ser mais tarde.",
        reading(agenda=slots),
        "Com a Sol, tenho às 15h. Quer marcar?",
        "availability",
    )
    assert proof["kind"] == "options" and not proof["exact"]
    assert all(o["day"] == day and o["stages"][0]["at"] >= "15:00" for o in proof["options"])
    offer = proof["options"][0]
    assert offer["stages"][0]["at"] == "15:00" and offer["finish"] == "16:15"
    assert get(desk)["visits"] == []
    (chat,) = read(desk)["chats"]
    ref = chat["id"]
    (lead,) = [c for c in read(desk, "crm")["customers"] if c["conversation"] == ref]
    assert lead["provisional"] and "nextVisit" not in lead

    yes = "Pode marcar as duas às 15h. Meu nome é Vera Reis."
    book = request("book", services=[], offer=offer["id"], consent="customer")
    plan = reading(agenda=book, introduction=dict(value="Vera Reis", value_source="customer"))
    context, receipt = turn(
        lab, "yes", yes, plan, "Vera, marquei as duas amanhã às 15h com a Sol.", "operation"
    )
    assert context["offers"] == [offer] and receipt["completed"] == "book"
    visit = linked(manager, ref)
    assert linked(desk, ref) == visit
    assert visit["version"] == 1 and visit["start"] == 900 and visit["end"] == 975
    assert visit["history"][0]["actor"] == "Lívia"
    assert [(i["staff"], i["service"]) for i in visit["items"]] == [(sol, s) for s in SERVICES]
    view = get(pro)
    assert [v["id"] for v in view["visits"]] == [visit["id"]]
    assert [c["conversation"] for c in view["customers"]] == [None]
    post(pro, "status", 403, id=visit["id"], version=1, status="cancelled")

    # Both the calendar correction and the assigned task survive a gateway restart.
    cid = visit["customer"]
    edit = dict(
        id=visit["id"],
        customer=cid,
        day=day,
        status="confirmed",
        version=1,
        items=[item(sol, 960, "s25"), item(sol, 1005, "s81")],
        key=uuid4().hex,
    )
    post(desk, "visit", **edit)
    changed = linked(manager, ref)
    assert changed["id"] == visit["id"] and changed["version"] == 2
    assert changed["start"] == 960 and changed["history"][0]["actor"] == DESK
    command = dict(
        op="create", key=uuid4().hex, customer=cid, reason="Conferir material", due=day, owner=DESK
    )
    desk.post("/api/tasks", json=command).raise_for_status()
    saved = task(manager, cid)
    assert saved["owner"] == DESK and task(desk, cid) == saved
    assert pro.post("/api/tasks", json=command).status_code == 403
    assert lab.ops.post("/ops/pause").status_code == 200
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()
    lab.boot()
    assert lab.state.journal.paused
    assert lab.ops.post("/ops/activate").status_code == 200
    assert webhook(lab, A, "yes", yes) == 204
    drain(lab, 1)
    assert len(lab.sent) == 2 and len(lab.calls) == 8
    assert linked(desk, ref) == changed and task(desk, cid) == saved
    assert get(pro)["visits"][0]["start"] == 960
    assert private in get(manager)["visits"]

    context, current = turn(
        lab,
        "check",
        "A recepção mudou. Como ficou?",
        reading(agenda=request("list", services=[])),
        "As duas ficaram para amanhã às 16h com a Sol.",
        "fact",
    )
    assert not context["offers"] and not context.get("last_operation")
    assert context["visits"] == current["visits"]
    (found,) = current["visits"]
    assert found["day"] == day and [s["at"] for s in found["stages"]] == ["16:00", "16:45"]
    assert linked(manager, ref) == changed and task(manager, cid) == saved

    reply = intervene(lab, desk, manager, ref)
    assert linked(desk, ref) == changed
    # The desk still has CRM access here but can no longer open or book any visit.
    post(manager, "grant", email=DESK, version=1, reception=True, rights=[])
    limited = read(desk)
    assert limited["reception"] and not limited["canBook"]
    crm = read(desk, "crm")
    assert not crm["canBook"] and crm == limited["queue"]["crm"]
    assert all("nextVisit" not in card for card in crm["customers"])
    assert not get(desk)["visits"]

    # The already authenticated sessions must lose access, including receipt retries.
    for email, client in ((PRO, pro), (DESK, desk)):
        post(manager, "grant", email=email, version=2 if email == DESK else 1, rights=[])
        view = get(client)
        assert not any(view[k] for k in ("staff", "visits", "customers", "blocks"))
        state = read(client)
        assert state["restricted"] and state["chats"] == [] and "queue" not in state
        assert client.get("/api/crm").status_code == 403
    post(desk, "visit", 403, **edit)
    assert desk.post("/api/tasks", json=command).status_code == 403
    assert desk.post("/api/real/inbox/reply", json=reply).status_code == 403
    recovered = task(manager, cid)
    assert recovered["id"] == saved["id"] and not recovered["owner"]
    assert linked(manager, ref) == changed
    assert get(manager)["visits"] == [private, changed]


def test_completed_booking_survives_false_report_without_sending_it(salon, sessions, monkeypatch):
    """The visit is real in this desk, only the subsequent wording has to be held."""
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab = salon
    manager, desk, pro = sessions
    configure(lab)
    _, day, _ = setup_book(manager, desk, pro)
    _, proof = turn(
        lab,
        "initial",
        "Tem pé e mão amanhã às 15h?",
        reading(agenda=request("slots", services=SERVICES, day=day, start="15:00")),
        "Às 15h, pode ser?",
        "availability",
    )
    key = proof["options"][0]["id"]
    job = request("book", services=[], offer=key, consent="customer")
    accepted = "Pode marcar as duas às 15h. Meu nome é Vera Reis."
    wrong = "Vera, ficou para amanhã às 18 com a Sol."
    lab.answers.extend(
        [
            (
                "reading52",
                reading(agenda=job, introduction=dict(value="Vera Reis", value_source="customer")),
            ),
            ("audit52", vote("customer", "agenda")),
            ("answer52", dict(message=wrong, shown=[])),
            ("audit52", vote("result", claims=[("operation", "result")], booking_claim="book")),
        ]
    )
    for _ in range(2):
        assert webhook(lab, A, "confirm", accepted) == 204
        drain(lab, 1)
    (chat,) = read(desk)["chats"]
    assert not lab.answers and len(lab.sent) == 1 and wrong not in str(lab.sent)
    visit = linked(desk, chat["id"])
    assert visit["start"] == 900 and visit["version"] == 1 and chat["pending"]
    assert len(lab.calls) == 8
