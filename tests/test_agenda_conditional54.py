"""A single scripted Luna pair, actual PostgreSQL effects and captured outbound turns."""

import os

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, request, setup, tomorrow, trace
from test_agenda_identity54 import NAME, RECEIPTS, SERVICES, card, offer
from test_agenda_interruption53 import Pair, accepted, count, inject, wait_for
from test_agenda_pg import post
from test_agenda_team53 import fresh as isolated
from test_luna_review52 import answer, reading, vote

from rj_studio_ai.livia_pg import agenda52

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
fresh = isolated
BOOK = "Pode marcar os três. Sou inês da luz."
BOOKED = "Inês, te espero amanhã às 10h pra fazer pé, mão e corte!"


def prepare(pair, op, oid, message):
    pair.calls.clear()
    pair.override.clear()
    pair.plan = reading(
        message,
        agenda=request(op, services=[], offer=oid, consent="customer"),
        introduction=dict(value=NAME, value_source="customer") if op == "book" else None,
    )
    pair.override[2] = vote(
        "customer", "agenda", "conditional", claims=[("operation", "conditional")], booking_claim=op
    )


def complete(d, pair, ref, op, oid, text, message):
    prepare(pair, op, oid, message)
    before = accepted(d)
    _, sent = d.send(text, ref)
    assert sent == message and accepted(d) == [*before, (message,)]
    assert [stage for stage, *_ in pair.calls] == ["reading52", "audit52"]
    review = pair.calls[1][1]
    assert review["phase"] == "conditional" and review["proposal"] == answer(message)
    (chosen,) = [o for o in pair.calls[0][1]["agenda"]["offers"] if o["id"] == oid]
    assert review["conditional"] == chosen and chosen["action"] == op
    assert "result" not in review and "command" not in chosen
    assert review["reading"]["agenda"]["consent"] == text
    row, state, *_ = trace(d)[-1]
    proof = row["evidence"]["agenda_proof"]
    (visit,) = d.agenda()["visits"]
    assert row["status"] == "approved" and row["receipt_reported"]
    assert proof["kind"] == "receipt" and proof["completed"] == state["receipt"]["completed"] == op
    assert proof["saved"] == dict(id=visit["id"], version=visit["version"])
    assert proof["status"] == visit["status"] and proof["finish"] == chosen["finish"]
    return visit


def test_two_calls_per_write_from_booking_through_cancellation(fresh, monkeypatch):
    root = fresh("cycle")
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        ref, oid = offer(d, pair, day)
        original = card(d)["id"]
        booked = complete(d, pair, ref, "book", oid, BOOK, BOOKED)
        person = card(d)
        assert original == person["id"] == booked["customer"]
        assert person["name"].casefold() == NAME.casefold() and not person["provisional"]
        assert {lead["visit"] for lead in person["leads"]} == {booked["id"]}
        assert [item["service"] for item in booked["items"]] == SERVICES
        assert booked["start"] == 600 and booked["end"] == 705 and booked["version"] == 1

        def check(visit, text, reply, action, **coordinates):
            pair.calls.clear()
            pair.override.clear()
            pair.plan = reading(
                agenda=request(action, services=SERVICES, visit=agenda52._ref(visit), **coordinates)
            )
            pair.reply = reply
            if action in ("check_cancel", "check_confirm"):
                pair.override[4] = vote(
                    "customer", "result", status_question=action.replace("check_", "ask_")
                )
            assert d.send(text, ref)[1] == reply
            assert d.agenda()["visits"] == [visit]
            (choice,) = trace(d)[-1][1]["shown"]
            return choice

        move = check(
            booked,
            "Dá pra passar tudo pras duas?",
            "Dá sim! Quer que eu troque pras 14h?",
            "slots",
            day=day,
            start="14:00",
        )
        moved = complete(d, pair, ref, "reschedule", move, "Isso!", "Passei os três pras 14h.")
        assert moved["id"] == booked["id"] and moved["version"] == 2
        assert moved["start"] == 840 and moved["end"] == 945
        presence = check(moved, "Vou amanhã", "Confirmo sua presença?", "check_confirm")
        confirmed = complete(d, pair, ref, "confirm", presence, "Sim!", "Presença confirmada!")
        assert confirmed == moved  # Already confirmed, no version increment.
        stop = check(confirmed, "Preciso cancelar", "Cancelo os três?", "check_cancel")
        cancelled = complete(d, pair, ref, "cancel", stop, "Sim, tudo.", "Cancelei os três.")
        assert cancelled["id"] == booked["id"] and cancelled["version"] == 3
        assert cancelled["status"] == "cancelled" and count(d, RECEIPTS) == [(2,)]


@pytest.mark.parametrize("failure", ["veto", "conflict"])
def test_approved_wording_cannot_replace_a_receipt(fresh, monkeypatch, failure):
    root = fresh(failure)
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        ref, oid = offer(d, pair, day)
        before = accepted(d)
        prepare(pair, "book", oid, BOOKED)
        if failure == "veto":
            pair.override[2] = vote("customer", issue="Sem autorização.", authorized=False)
            pair.reply = "Vou aguardar sua confirmação."
        else:
            pair.reply = "Esse horário acabou de ficar ocupado. Quer ver outro?"
            pair.override[3] = dict(message=pair.reply, shown=[])
        pair.stop = 2
        try:
            inject(d, BOOK, ref)
            assert pair.first.wait(15)
            assert pair.calls[1][1]["phase"] == "conditional"
            assert not d.agenda()["visits"] and accepted(d) == before
            if failure == "conflict":
                # A second relative date can point to a different day after midnight.
                chosen = pair.calls[1][1]["conditional"]
                assert chosen["id"] == oid and chosen["day"] == day
                first = chosen["stages"][0]
                assert first["at"] == "10:00" and first["professional"] == "Oriana Melo"
                (staff,) = (
                    s["id"] for s in d.agenda()["staff"] if s["name"] == first["professional"]
                )
                post(c, "block", staff=staff, day=day, start=600, end=660, reason="Pausa")
                assert any(
                    b["staff"] == staff and b["day"] == day and b["start"] == 600
                    for b in d.agenda()["blocks"]
                )
        finally:
            pair.release.set()
        wait_for(lambda: len(accepted(d)) == 2)
        assert accepted(d) == [*before, (pair.reply,)]
        assert not d.agenda()["visits"] and count(d, RECEIPTS) == [(0,)]
        row = trace(d)[-1][0]
        assert not row.get("receipt_reported")
        if failure == "veto":
            assert row["effects_denied"]
        else:
            assert row["evidence"]["agenda_proof"]["conflict"]
