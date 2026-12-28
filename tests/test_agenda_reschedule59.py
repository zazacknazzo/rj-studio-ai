"""A delivered opening can support either an explicit transfer or a new booking."""

import os
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, event, request, setup, tomorrow, trace
from test_agenda_conditional54 import BOOK, BOOKED, complete
from test_agenda_coordinates54 import fixture as coordinates
from test_agenda_identity54 import RECEIPTS, SERVICES, card, offer
from test_agenda_interruption53 import Pair, accepted, count, inject, wait_for
from test_agenda_pg import post
from test_agenda_returns53 import returns
from test_agenda_team53 import fresh as isolated
from test_luna_review52 import reading, vote

from rj_studio_ai.livia_pg import agenda52, crm52, dialogue, slot_proof

fresh = isolated
postgres = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
MOVE = "Pode passar os três pro novo horário."
MOVED = "Transferi sua visita inteira das 10h para as 14h."


def test_a_transfer_is_a_future_choice_not_a_condition_of_the_new_opening():
    from test_luna_review52 import data

    opening = dict(id="a", action="book", day="2027-03-04", arrival="14:30")
    original = dict(opening, move_visits=["visit-v3"])
    result = dict(kind="options", options=[original], exact=True)
    for stage, model in (("answer52", dialogue.SlotAnswer), ("audit52", dialogue.Verdict)):
        payload = dialogue.wire(stage, model, "", dict(result=result))
        assert data(payload)["result"] == dict(result, options=[opening])
    assert result["options"][0]["move_visits"] == ["visit-v3"]
    context = dict(timeline={}, agenda=dict(offers=result["options"]))
    reading = dialogue.wire("reading52", dialogue.Internal, "", context)
    assert data(reading)["agenda"]["offers"] == [original]


def test_conditional_move_can_mention_only_the_selected_version_as_its_origin():
    old = dict(id="v1", day="2027-01-06", stages=[dict(at="10:00")])
    option = dict(action="reschedule", visit="v1", day="2027-01-07", arrival="14:00")
    message = "Passei de quarta às 10h para quinta às 14h."
    check = slot_proof.confirmation_error
    assert check(message, option, visits=[old]) is None
    assert check(message, option, visits=[old, old])
    assert check(message, option, visits=[])
    assert check(message, option, visits=[dict(old, id="v2")])
    assert check(message, option, visits=[dict(old, day="2027-01-05")])
    assert check(message, option, visits=[dict(old, stages=[dict(at="10:15")])])
    assert check(message, dict(option, action="book"), visits=[old])
    assert check(message, option, dict(kind="receipt"), visits=[old])
    stages = [dict(service="Design", at="14:00"), dict(service="Coloração", at="14:45")]
    multiple = dict(option, stages=stages)
    for misleading in (
        "Passei a coloração das 10h para as 14h.",
        "Das 10h para as 14h a coloração.",
    ):
        assert check(misleading, multiple, visits=[old])
        receipt = dict(replaced_slot=dict(day=old["day"], start="10:00"))
        assert check(misleading, multiple, receipt)


def test_transfer_inquiry_preserves_separate_demand_and_the_default_slot_search():
    foot, hand, cut = SERVICES
    visit = dict(id="visit", version=2, items=[dict(service=s) for s in SERVICES])
    batch = SimpleNamespace(customer="owner", now=datetime(2031, 3, 5, tzinfo=UTC))

    def execute(sql, params):
        assert params[0] == batch.customer
        return [(visit,)]

    db = SimpleNamespace(execute=execute)
    option = dict(id="offer", subject="self", action="book", move_visits=[agenda52._ref(visit)])
    row = dict(
        reading=dict(agenda=request("slots", services=SERVICES)),
        slot_queries=[hand],
        shown=["offer"],
        evidence=dict(agenda_proof=dict(kind="options", options=[option])),
    )
    changes = [
        event("query", "Consulta", foot),
        event("query", "Consulta", hand),
        event("interest", "Consulta", foot),
        event("choose", "Consulta", cut),
        event("callback", "Consulta", foot),
        dict(event("query", "Consulta", foot), subject="other"),
    ]
    events = [crm52.Event.model_validate(e) for e in changes]
    assert crm52._commercial_events(db, batch, row, events) == events[1:]
    assert crm52._commercial_events(db, batch, dict(row, shown=[]), events) == events
    visit["version"] += 1
    assert crm52._commercial_events(db, batch, row, events) == events


def query_alternative(d, pair, ref, booked):
    before = card(d)
    pair.calls.clear()
    pair.override.clear()
    text = "E se eu for à tarde, tem as mesmas profissionais?"
    pair.plan = reading(
        agenda=request("slots", services=SERVICES, day=booked["day"], start="14:00"),
        events=[event("query", text, key) for key in SERVICES],
    )
    pair.reply = "Tenho vaga para os três às 14h."
    assert d.send(text, ref)[1] == pair.reply
    assert d.agenda()["visits"] == [booked]
    assert card(d)["leads"] == before["leads"]
    row, state, *_ = trace(d)[-1]
    assert [e["service"] for e in row["events"]] == SERVICES
    assert not row["quote_subjects"] and not row["crm"]["changes"]
    (choice,) = row["evidence"]["agenda_proof"]["options"]
    assert state["shown"] == [choice["id"]]
    assert choice["action"] == "book" and choice["move_visits"] == [agenda52._ref(booked)]
    assert "visit" not in choice and "id" not in state["options52"][choice["id"]]["command"]
    pair.calls.clear()
    return choice


def alternative(d, pair):
    ref, oid = offer(d, pair, tomorrow(d))
    booked = complete(d, pair, ref, "book", oid, BOOK, BOOKED)
    return ref, booked, query_alternative(d, pair, ref, booked)


def decide(pair, choice, action, *, conditional=True):
    move = action == "reschedule"
    pair.reply = MOVED if move else "Marquei outra visita às 14h."
    job = request(
        action,
        services=[],
        offer=choice["id"],
        visit=choice["move_visits"][0] if move else None,
        consent="customer",
    )
    pair.plan = reading(pair.reply if conditional else "", agenda=job)
    source = "conditional" if conditional else "result"
    pair.override[2 if conditional else 4] = vote(
        "customer", source, claims=[("operation", source)], booking_claim=action
    )


@postgres
@pytest.mark.parametrize(
    "action,conditional", [("reschedule", True), ("reschedule", False), ("book", True)]
)
def test_same_opening_respects_the_authorized_operation(fresh, monkeypatch, action, conditional):
    root = fresh("choice")
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        ref, original, choice = alternative(d, pair)
        decide(pair, choice, action, conditional=conditional)
        body = MOVE if action == "reschedule" else "Quero outra visita, mantendo a primeira."
        assert d.send(body, ref)[1] == pair.reply
        assert len(pair.calls) == (2 if conditional else 4)
        review = pair.calls[1][1]
        assert review["agenda"]["offers"] == [choice]
        plan = review["reading"]["agenda"]
        assert plan["op"] == action and plan["consent"] == body
        assert plan["services"] == SERVICES and plan["offsets"] == [0, 45, 75]
        assert plan["staff"] == [s["staff"] for s in choice["stages"]]
        assert plan["start"] == "14:00" and plan["day"] == original["day"]
        assert "result" not in review
        row, state, *_ = trace(d)[-1]
        proof = row["evidence"]["agenda_proof"]
        assert (
            row["receipt_reported"]
            and proof["completed"] == state["receipt"]["completed"] == action
        )
        assert proof["offer"] == choice["id"] and proof["kind"] == "receipt"
        visits = d.agenda()["visits"]
        customer = card(d)
        assert customer["id"] == original["customer"]
        assert sorted((i["service"], i["visit"], i["stage"]) for i in customer["leads"]) == sorted(
            (key, v["id"], "booked") for v in visits for key in SERVICES
        )
        assert not returns(d)
        if action == "book":
            assert review["conditional"] == choice and plan["visit"] is None
            assert len(visits) == 2 and original in visits
            assert proof["saved"]["id"] != original["id"]
            return
        assert plan["visit"] == agenda52._ref(original)
        if conditional:
            assert review["conditional"] == dict(choice, action=action, visit=plan["visit"])
        (saved,) = visits
        assert saved["customer"] == original["customer"] and saved["id"] == original["id"]
        assert proof["saved"] == dict(id=saved["id"], version=original["version"] + 1)
        assert proof["replaced_slot"] == dict(day=original["day"], start="10:00", finish="11:45")
        assert (saved["start"], saved["end"]) == (840, 945)
        assert [item["service"] for item in saved["items"]] == SERVICES
        assert [i["staff"] for i in original["items"]] == [i["staff"] for i in saved["items"]]


@postgres
def test_transfer_keeps_the_same_owners_independent_interest_and_callback(fresh, monkeypatch):
    root = fresh("independent")
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        ref, oid = offer(d, pair, day)
        booked = complete(d, pair, ref, "book", oid, BOOK, BOOKED)
        foot, _, cut = SERVICES
        text = "Também quero outro corte. Me chamem amanhã às 16h sobre outra pedicure."
        pair.calls.clear()
        pair.override.clear()
        pair.plan = reading(
            "Anotei seu pedido de retorno.",
            agenda=None,
            events=[
                event("interest", text, cut),
                dict(event("callback", text, foot, "16:00"), when=day),
            ],
        )
        pair.override[2] = vote("customer", "callback", claims=[("callback_record", "callback")])
        assert d.send(text, ref)[1] == pair.plan["message"]
        before = card(d)
        independent = {lead["service"]: lead for lead in before["leads"] if not lead["visit"]}
        assert independent[cut]["stage"] == "interest"
        assert independent[foot]["stage"] == "requested" and independent[foot]["due"] == day
        assert independent[foot]["callbackPreferredTime"] == "16:00"
        (task,) = returns(d)
        choice = query_alternative(d, pair, ref, booked)
        decide(pair, choice, "reschedule")
        assert d.send(MOVE, ref)[1] == MOVED
        after = card(d)
        assert after["id"] == before["id"] == booked["customer"]
        assert after["leads"] == before["leads"]
        (retained,) = returns(d)
        assert retained["id"] == task["id"] and retained["due"] == day
        assert retained["action"] == task["action"] and "16:00" in retained["action"]
        (changed,) = d.agenda()["visits"]
        assert changed["id"] == booked["id"] and changed["start"] == 840


@postgres
@pytest.mark.parametrize("failure", ["veto", "conflict"])
def test_refused_move_preserves_visit_and_conflict_retries_only_as_move(
    fresh, monkeypatch, failure
):
    root = fresh(failure)
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        ref, original, choice = alternative(d, pair)
        decide(pair, choice, "reschedule")
        before = accepted(d)
        if failure == "veto":
            pair.override[2] = vote("customer", issue="Falta confirmação.", authorized=False)
            pair.reply = "Você quer trocar a visita ou marcar outra?"
        else:
            pair.reply = "Esse horário acabou de ficar ocupado. Quer ver outro?"
            pair.override[3] = dict(message=pair.reply, shown=[])
        pair.stop = 2
        try:
            inject(d, MOVE if failure == "conflict" else "Talvez.", ref)
            assert pair.first.wait(15) and pair.calls[1][1]["phase"] == "conditional"
            assert accepted(d) == before and d.agenda()["visits"] == [original]
            if failure == "conflict":
                post(
                    c,
                    "block",
                    staff=original["items"][0]["staff"],
                    day=original["day"],
                    start=840,
                    end=870,
                    reason="Pausa",
                )
        finally:
            pair.release.set()
        wait_for(lambda: len(accepted(d)) > len(before))
        assert accepted(d) == [*before, (pair.reply,)]
        assert d.agenda()["visits"] == [original] and count(d, RECEIPTS) == [(1,)]
        row = trace(d)[-1][0]
        assert not row.get("receipt_reported")
        if failure == "veto":
            assert row["effects_denied"]
        else:
            result = row["evidence"]["agenda_proof"]
            assert result["conflict"] and result["options"]
            assert all(
                o["action"] == "reschedule" and o["visit"] == agenda52._ref(original)
                for o in result["options"]
            )


def proposed(**changes):
    cal, ref = coordinates()
    (old,) = cal.future
    old.update(customer="owner", sender=None, status="confirmed")
    items = [dict(i, start=i["start"] + 120) for i in old["items"]]
    option = dict(
        action="book",
        subject="self",
        id="opening",
        day=old["day"],
        arrival="15:00",
        stages=cal._stages(items),
        finish="16:15",
        move_visits=[ref["visit"]],
    )
    command = dict(op="visit", customer="owner", items=items, day=old["day"])
    cal.delivered = lambda: {"opening": dict(public=option, command=command)}
    job = agenda52.Request.model_validate(
        request("reschedule", services=[], offer="opening", visit=ref["visit"], consent=MOVE)
        | changes
    )
    job._selection = agenda52.bind_offer(job, dict(offers=[option], visits=cal.visits()))
    return cal, job, command


def test_only_the_selected_live_version_can_move_and_the_opening_survives_changes():
    cal, job, command = proposed()
    cal.person = "owner"
    cal.customer = dict(id=cal.person, version=1)
    cal.today = "2032-04-05"
    cal.view.update(now=600, pairsVersion=1)
    entries = cal.delivered()
    original = entries[job.offer]["public"]
    second = dict(cal.future[0], id="second", day="2032-04-08")
    cal.future.append(second)
    original["move_visits"].append(agenda52._ref(second))
    state = dict(
        subject_id=cal.person,
        owner=cal.owner(),
        options52=entries,
        versions=cal.versions([command]),
    )
    job.visit = agenda52._ref(second)
    selected = agenda52.bind_offer(job, dict(offers=[original], visits=cal.visits()))
    assert selected["visit"] == job.visit and selected["action"] == "reschedule"
    second["version"] += 1
    live = cal.valid(state)[job.offer]["public"]
    assert live["move_visits"] == [agenda52._ref(cal.future[0])]
    assert agenda52.bind_offer(job, dict(offers=[live], visits=cal.visits())) is None
    assert len(original["move_visits"]) == 2 and live["action"] == original["action"] == "book"


@pytest.mark.parametrize(
    "change",
    [
        dict(visit=None),
        dict(visit="another"),
        dict(offer="unseen"),
        dict(services=["f-23"]),
        dict(subject="other"),
        dict(condition="Depende do horário"),
        dict(consent=None),
        dict(consent="Pode passar"),
        dict(start="15:01"),
        dict(day="2032-04-07"),
        dict(departure="16:14"),
        dict(staff=[None, "another"]),
        dict(offsets=[0, 30]),
    ],
)
def test_target_never_supplies_consent_or_overrides_constraints(change):
    cal, job, _ = proposed(**change)
    assert cal.commit(job, MOVE)["kind"] in {"expired", "not_authorized", "scope"}


@pytest.mark.parametrize("change", ["owner", "version", "order", "staff", "offset", "selection"])
def test_locked_command_and_version_must_still_match_the_reviewed_visit(change):
    cal, job, command = proposed()
    assert job._selection["action"] == "reschedule" and job._selection["visit"] == job.visit
    if change == "owner":
        command["customer"] = "someone_else"
    elif change == "version":
        cal.future[0]["version"] += 1
    elif change == "order":
        command["items"].reverse()
    elif change == "staff":
        command["items"][0]["staff"] = "b"
    elif change == "offset":
        command["items"][1]["start"] += 15
    else:
        job._selection["day"] = "2032-04-07"
    assert cal.commit(job, MOVE)["kind"] == "expired"
