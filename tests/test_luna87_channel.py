"""Opted-in YCloud + team desk. Local Worker, signed webhooks and captured HTTP only."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import request
from test_agenda_pg import get
from test_luna_assistance import API, enable
from test_luna_channel52 import configure
from test_luna_free73 import PLAN
from test_luna_review52 import data, vote
from test_luna_team54 import SERVICES, linked, read, setup_book
from test_luna_team54 import pytestmark as internal_channel
from test_luna_team54 import sessions as team_sessions
from test_pg_pilot import A, B, drain, post
from test_pg_pilot import salon as isolated

from rj_studio_ai.livia_pg import agenda52

salon = isolated
sessions = team_sessions
pytestmark = internal_channel
ACCEPT = "Pode marcar as duas às 15h. Meu nome é Vera Reis."


def restart(lab):
    assert lab.ops.post("/ops/pause").status_code == 200
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()
    lab.boot()
    assert lab.state.journal.paused
    assert lab.ops.post("/ops/activate").status_code == 200
    assert lab.state.store.settings.v2_reply == "free"


def turn(lab, key, text, plan, reply, *, report=None, scope=None, stop=None):
    """Inject only the four provider responses. Offer keys come from the actual search."""
    audit = vote("customer", "agenda", can_answer_without_action=False)
    if report in ("book", "reschedule"):
        audit["action_allowed"] = report
    if scope:
        audit["cancel_scope"] = scope
    start, sent = len(lab.calls), len(lab.sent)
    assert not lab.answers
    lab.answers.extend([("reading52", PLAN | plan), ("audit52", audit)])
    infer = lab.model.infer

    def program(wire, remaining):
        if len(lab.calls) == start + 2:
            result = data(wire)["result"]
            shown = [opt["id"] for opt in result.get("options", [])[:1]]
            draft = dict(message=reply, shown=shown)
            decision = dict(verdict="approve", quotes=[])
            if report:
                decision.update(reported=report)
            if stop == "veto":
                decision.update(verdict=dict(issue="O horário não confere.", retry=True))
            lab.answers.extend([("answer52", draft), ("audit52", decision)])
        return infer(wire, remaining)

    lab.model.infer = program
    try:
        if key is not None:
            for _ in range(2):
                assert post(lab, A, key, text) == 204
        drain(lab, 1)
    finally:
        lab.model.infer = infer
    calls = lab.calls[start:]
    assert [w["text"]["format"]["name"] for w in calls] == [
        "reading52",
        "audit52",
        "answer52",
        "audit52",
    ]
    assert not lab.answers
    assert all(w["model"] == "gpt-6-luna" and w["store"] is False for w in calls)
    assert not {"message", "shown"}.intersection(calls[0]["text"]["format"]["schema"]["properties"])
    assert data(calls[1])["proposal"] is None
    if scope:
        assert "cancel_scope" not in data(calls[1])["reading"]
    author, reviewer = map(data, calls[2:])
    assert author["dialogue"]["customer"] == text
    assert author["operation_now"] == report
    assert reviewer.pop("proposal")["message"] == reply
    assert reviewer == author
    assert "saved" not in author["result"]
    if stop:
        assert len(lab.sent) == sent
    else:
        (out,) = lab.sent[sent:]
        assert (out["to"], out["text"]["body"]) == (A, reply)
        assert (
            post(lab, A, f"out-{sent + 1}", reply, "message.updated", externalId=out["externalId"])
            == 204
        )
    return author["result"]


@pytest.fixture
def offer(salon, sessions, monkeypatch):
    lab = salon
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    config = dict(json.loads(lab.config.read_bytes()), v2_reply="free", v2_plan_output_tokens=2048)
    lab.config.write_text(json.dumps(config))
    restart(lab)
    configure(lab)
    _, day, _ = setup_book(*sessions)
    result = turn(
        lab,
        "search",
        "Tem pé e mão amanhã às 14h? Pode ser mais tarde.",
        dict(agenda=request("slots", services=SERVICES, day=day, start="14:00", earliest="14:00")),
        "  Com a Sol tenho às 15h.\nQuer marcar?  ",
    )
    assert [w["max_output_tokens"] for w in lab.calls[:4]] == [2048, 1024, 1024, 1024]
    # The receptionist's 14h block applied to this search, with no visit yet.
    first = result["options"][0]
    assert first["day"] == day and first["arrival"] == "15:00" and first["finish"] == "16:15"
    assert not get(sessions[1])["visits"]
    return first


def book(lab, offer, *, stop=None, key="book"):
    return turn(
        lab,
        key,
        ACCEPT,
        dict(
            goal="book",
            agenda=request("book", services=[], offer=offer["id"], consent="customer"),
            introduction=dict(value="Vera Reis", value_source="customer"),
        ),
        "Vera, marquei as duas às 18h."
        if stop == "veto"
        else "Vera, marquei as duas às 15h com a Sol.",
        report="book",
        stop=stop,
    )


def test_free_team_offer_booking_move_partial_cancel_and_replay(salon, sessions, offer):
    lab = salon
    manager, desk, pro = sessions
    (chat,) = read(desk)["chats"]
    ref = chat["id"]
    assert book(lab, offer)["completed"] == "book"
    before = linked(desk, ref)
    assert before == linked(manager, ref)
    assert (before["version"], before["start"], before["end"]) == (1, 900, 975)

    day = before["day"]
    destination = turn(
        lab,
        "move",
        "Se eu mudar as duas pras 16h, dá?",
        dict(
            goal="availability",
            agenda=request(
                "slots", services=SERVICES, visit=agenda52._ref(before), day=day, start="16:00"
            ),
        ),
        "Tenho às 16h. Quer que eu troque?",
    )["options"][0]
    assert destination["action"] == "reschedule" and destination["arrival"] == "16:00"
    assert linked(desk, ref) == before
    turn(
        lab,
        "accept",
        "Sim, pode trocar as duas pras 16h.",
        dict(
            goal="reschedule",
            agenda=request("reschedule", services=[], offer=destination["id"], consent="customer"),
        ),
        "Troquei pras 16h!",
        report="reschedule",
    )
    moved = linked(manager, ref)
    assert moved == linked(desk, ref)
    assert moved["id"] == before["id"]
    assert (moved["version"], moved["start"], moved["end"]) == (2, 960, 1035)

    message = "Desmarca só o pé de amanhã. Mantém a mão no horário dela."
    scope = dict(
        decision="cancel_my_stage_now",
        order="Desmarca",
        locator="pé de amanhã",
        visit=agenda52._ref(moved),
        day=day,
        start=None,
        services=["s25"],
        service_quotes=["pé"],
    )
    proof = turn(
        lab,
        "partial",
        message,
        dict(
            goal="other",
            agenda=request("cancel", services=[], visit=scope["visit"], consent="customer"),
            cancel_scope=scope,
        ),
        "Retirei o pé. A mão continua às 16h45.",
        report="cancel",
        scope=dict(scope, locator="pé"),
    )
    assert not proof["cancelled"] and proof["removed_stage"]["id"] == "s25"
    assert [s["id"] for s in proof["remaining_stages"]] == ["s81"]
    restart(lab)
    assert post(lab, A, "partial", message) == 204
    drain(lab, 1)
    assert len(lab.sent) == 5 and len({m["externalId"] for m in lab.sent}) == 5
    assert lab.state.store.witness.command("status")["models"] == len(lab.calls) == 20
    (final,) = get(desk)["visits"]
    assert final["id"] == moved["id"] and final["items"] == moved["items"][1:]
    assert (final["version"], final["status"], final["start"]) == (3, "confirmed", 1005)
    assert final in get(manager)["visits"]
    assert [v["id"] for v in get(pro)["visits"]] == [final["id"]]
    (card,) = [c for c in read(desk, "crm")["customers"] if c["conversation"] == ref]
    assert card["nextVisit"] == {k: final[k] for k in ("id", "day", "start", "status")}
    assert sorted(
        (lead["service"], lead["stage"], lead.get("visit")) for lead in card["leads"]
    ) == [("s25", "lost", None), ("s81", "booked", final["id"])]


def test_free_veto_discards_preview_before_booking_or_sending(salon, sessions, offer):
    lab = salon
    desk = sessions[1]
    assert book(lab, offer, stop="veto")["completed"] == "book"
    assert not get(desk)["visits"]
    (chat,) = read(desk)["chats"]
    assert chat["pending"]
    (card,) = [c for c in read(desk, "crm")["customers"] if c["conversation"] == chat["id"]]
    assert "nextVisit" not in card
    assert not any(lead.get("visit") for lead in card["leads"])
    assert len(lab.sent) == 1 and len(lab.calls) == 8


def test_lost_completion_rolls_back_outbox_agenda_and_crm(salon, sessions, offer, monkeypatch):
    lab = salon
    store = lab.state.store
    save = store.complete_generation
    desk = sessions[1]
    staged = []

    def counts():
        with store._connect() as db:
            return db.execute(
                """SELECT (SELECT count(*) FROM agenda_records WHERE kind='visits'),
                   (SELECT count(*) FROM crm_leads WHERE body->>'visit' IS NOT NULL),
                   (SELECT count(*) FROM outbound_deliveries),
                   (SELECT count(*) FROM private_turns)"""
            ).fetchone()

    def lose_ownership(**kwargs):
        assert save(**kwargs)
        staged.append(counts())
        return False

    # The only existing visit belongs to another customer. The first reply is the offer.
    before = counts()
    assert before == (1, 0, 1, 1)
    monkeypatch.setattr(store, "complete_generation", lose_ownership)
    book(lab, offer, stop="rollback")
    assert staged == [(2, 2, 2, 2)]
    assert counts() == before and not get(desk)["visits"]
    assert store.witness.command("status")["models"] == len(lab.calls) == 8


def test_suggest_then_resume_the_same_customer_message_once(salon, sessions, offer):
    lab = salon
    enable(lab)
    desk = sessions[1]

    def chat():
        (row,) = read(desk)["chats"]
        return row

    def form(row, **fields):
        return dict(conversation=row["id"], cursor=row["review"], **fields)

    def action(row, verb, **fields):
        cmd = form(row, operation=uuid4().hex, confirmed=True, action=verb, **fields)
        desk.post(API + "action", json=cmd).raise_for_status()
        return cmd

    action(chat(), "take")
    pending = "Ainda consigo fazer pé e mão amanhã às 15h?"
    assert post(lab, A, "pending", pending) == 204
    drain(lab, 1)
    row = chat()
    assert row["manual"] and row["can_reply"] and row["resume_pending"] and row["suggestible"]
    assert len(lab.calls) == 4 and len(lab.sent) == 1
    suggestion = "Vou conferir se ainda dá pra fazer os dois às 15h."
    lab.answers = [
        ("reading52", PLAN),
        ("audit52", vote("customer", can_answer_without_action=True)),
        ("answer52", dict(message=suggestion, shown=[])),
        ("audit52", dict(verdict="approve", quotes=[])),
    ]
    assert desk.post(API + "suggest", json=form(row)).json() == {"ready": True}
    draft = chat()
    assert draft["suggestion"]["text"] == suggestion
    assert not draft["suggestible"] and draft["resume_pending"]
    assert len(lab.calls) == 8 and len(lab.sent) == 1
    assert not get(desk)["visits"]
    assert desk.post(API + "suggest", json=form(draft)).status_code == 409

    cmd = action(draft, "return", resume_pending=True)
    assert desk.post(API + "action", json=cmd).status_code == 409
    # The existing suppressed message must get an independent automatic reply, without a webhook.
    response = turn(
        lab,
        None,
        pending,
        dict(agenda=request("slots", services=SERVICES, day=offer["day"], start="15:00")),
        "Sim, ainda tenho às 15h com a Sol. Quer marcar?",
    )
    # The handoff invalidated old choices. Only a fresh search may supply an offer.
    assert not data(lab.calls[8])["agenda"]["offers"]
    fresh = response["options"][0]
    assert fresh["arrival"] == "15:00"
    assert post(lab, A, "pending", pending) == 204
    drain(lab, 1)
    assert not chat()["manual"] and not chat()["resume_pending"]
    assert len(lab.sent) == 2 and len(lab.calls) == 12
    assert suggestion not in str(lab.sent)
    book(lab, fresh)
    assert linked(desk, row["id"])["version"] == 1
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM operator_returns").fetchone() == (1,)


@pytest.mark.parametrize("source", ["customer", "desk"])
def test_interruption_during_last_review_discards_the_prepared_visit(
    salon, sessions, offer, source, monkeypatch
):
    lab = salon
    desk = sessions[1]
    started, release = Event(), Event()
    infer = lab.model.infer

    def waiting(wire, remaining):
        if "verdict" in wire["text"]["format"]["schema"]["properties"]:
            started.set()
            assert release.wait(20)
        return infer(wire, remaining)

    correction = "Espera, não marca. Preciso ver outro dia."

    def interrupt():
        if source == "customer":
            # An unrelated contact cannot use this turn's in-flight exception.
            assert post(lab, B, "elsewhere", "Tem horário?") == 503
            return post(lab, A, "changed", correction)
        (row,) = read(desk)["chats"]
        cmd = dict(
            conversation=row["id"],
            cursor=row["review"],
            operation=uuid4().hex,
            action="take",
            confirmed=True,
        )
        return desk.post(API + "action", json=cmd).status_code

    monkeypatch.setattr(lab.model, "infer", waiting)
    with ThreadPoolExecutor(2) as workers:
        work = workers.submit(book, lab, offer, stop="interrupted")
        try:
            assert started.wait(20) and lab.state.journal.unresolved
            status = workers.submit(interrupt).result(10)
            assert status == (204 if source == "customer" else 200)
            assert not get(desk)["visits"]
        finally:
            release.set()
        work.result(20)

    assert not get(desk)["visits"]
    (chat,) = read(desk)["chats"]
    assert chat["manual"] == (source == "desk")
    if source == "customer":
        assert chat["messages"][-1]["text"] == correction
    else:
        assert chat["can_reply"] and not chat["resume_pending"]
    with lab.state.store._connect() as db:
        assert db.execute(
            """SELECT p.state FROM message_processing p
               JOIN messages m ON m.id=p.inbound_message_id WHERE m.body=?""",
            (ACCEPT,),
        ).fetchone() == ("suppressed",)
        assert db.execute("SELECT count(*) FROM outbound_deliveries").fetchone() == (1,)
    assert len(lab.sent) == 1 and len(lab.calls) == 8
    if source == "desk":
        reply = dict(
            conversation=chat["id"],
            cursor=chat["review"],
            operation=uuid4().hex,
            confirmed=True,
            text="Vera, vou cuidar do seu horário por aqui.",
        )
        for _ in range(2):
            desk.post(API + "reply", json=reply).raise_for_status()
        assert len(lab.sent) == 2 and len(lab.calls) == 8
        assert lab.sent[-1]["text"]["body"] == reply["text"]


@pytest.mark.parametrize("desk_first", [True, False])
def test_last_slot_revalidated_under_the_final_receipt(
    salon, sessions, offer, monkeypatch, desk_first
):
    from test_agenda_pg import item
    from test_agenda_pg import post as occupy

    desk = sessions[1]
    (sol,) = get(desk)["staff"]
    visit = dict(
        day=offer["day"],
        customer=dict(name="Luz Mota", phone="11000000031"),
        items=[item(sol["id"], 900, "s25")],
    )
    infer = salon.model.infer

    def waiting(wire, remaining):
        if desk_first and "verdict" in wire["text"]["format"]["schema"]["properties"]:
            # Another client gets the last spot while the reviewer considers a preview.
            occupied = occupy(desk, "visit", **visit)
            assert len(occupied["visits"]) == 1
        return infer(wire, remaining)

    monkeypatch.setattr(salon.model, "infer", waiting)
    book(salon, offer, stop="interrupted" if desk_first else None)
    if not desk_first:
        occupy(desk, "visit", 409, **visit)
    (saved,) = get(desk)["visits"]
    assert saved["origin"] == ("Recepção" if desk_first else "WhatsApp")
    assert len(salon.sent) == (1 if desk_first else 2)
    with salon.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM outbound_deliveries").fetchone() == (
            len(salon.sent),
        )


def test_new_message_before_context_does_not_hold_newer_turn(salon, sessions, offer, monkeypatch):
    """A second signed inbound can arrive between eligibility and the CRM snapshot."""
    from rj_studio_ai.livia_pg import crm52

    lab = salon
    enrich = crm52.enrich
    calls, sent = len(lab.calls), len(lab.sent)

    def interrupted(*args, **kwargs):
        monkeypatch.setattr(crm52, "enrich", enrich)
        assert post(lab, A, "later-choice", ACCEPT) == 204
        return enrich(*args, **kwargs)

    monkeypatch.setattr(crm52, "enrich", interrupted)
    assert post(lab, A, "fragment", "Pode ser") == 204
    drain(lab, 1)
    assert len(lab.calls) == calls and len(lab.sent) == sent
    with lab.state.store._connect() as db:
        assert not db.execute("SELECT 1 FROM conversation_handoffs WHERE active=1").fetchone()
    assert not get(sessions[1])["visits"]
    assert book(lab, offer, key=None)["completed"] == "book"
    assert len(lab.sent) == sent + 1 and len(get(sessions[1])["visits"]) == 1
