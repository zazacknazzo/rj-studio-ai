"""The free-reply reviewer can veto a preview before a booking or delivery exists."""

import os

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import request, setup, tomorrow, trace
from test_agenda_interruption53 import INTRO, YES, Pair, accepted, count, one
from test_agenda_pg import client
from test_agenda_team53 import fresh as isolated
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import vote

fresh = isolated
protocol = free_protocol
pytestmark = [
    pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only"),
    pytest.mark.usefixtures("protocol"),
]


@pytest.mark.parametrize("approved", [False, True])
def test_booking_and_reply_follow_the_same_verdict(fresh, monkeypatch, approved):
    pair = Pair(monkeypatch)
    root = fresh("atomic")
    with client(root) as c:
        d = setup(c, root)
        pair.plan = PLAN | dict(agenda=request("slots", day=tomorrow(d), start="14:00"))
        pair.override[2] = vote("customer", "agenda", can_answer_without_action=False)
        pair.override[4] = OK
        offer = pair.reply = "Consigo às 14h."
        ref, _ = d.send("Tem horário pra pé e mão amanhã às 14h?")
        (choice,) = trace(d)[-1][1]["shown"]
        pair.calls.clear()
        pair.plan = PLAN | dict(
            agenda=request("book", services=[], consent=YES, offer=choice), events=[INTRO]
        )
        pair.override[2] = vote(
            "customer", "agenda", action_allowed="book", can_answer_without_action=False
        )
        pair.override[4] = (
            OK | dict(reported="book")
            if approved
            else OK | dict(approved=False, issue="Inconsistência simulada.")
        )
        pair.reply = "Ficou marcado."
        receipts = "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
        before_review = []
        pair.before[4] = lambda: before_review.append(count(d, receipts))

        _, answer = d.send(YES, ref, hold=not approved)
        row = trace(d)[-1][0]
        assert before_review == [[]]
        assert pair.calls[2][1]["operation_now"] == "book"
        proof = row["evidence"]["agenda_proof"]
        if approved:
            visit = one(d)
            assert proof["saved"] == dict(id=visit["id"], version=visit["version"])
            assert row["receipt_reported"] and row["final"] == answer == pair.reply
            assert accepted(d) == [(offer,), (pair.reply,)]
        else:
            assert row["status"] == "review" and row["final"] is answer is None
            assert proof["kind"] == "not_committed"
            assert row["agenda_preview"]["completed"] == "book"
            assert not d.agenda()["visits"] and not count(d, receipts)
            assert count(d, "SELECT state FROM outbound_deliveries") == [("accepted",)]
            assert accepted(d) == [(offer,)]
