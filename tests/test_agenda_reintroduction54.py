"""A fresh declaration and a reference to an old one have distinct lifetimes."""

import os
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, request, setup, tomorrow, trace
from test_agenda_identity54 import NAME, RECEIPTS, card, offer
from test_agenda_interruption53 import Pair, count
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_luna_review52 import reading, vote

from rj_studio_ai.livia_pg import crm

box, crm_company = inbox, company
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


def expire(store, person):
    with store._connect() as db:
        assert (
            db.execute(
                "UPDATE crm_contacts SET declared_at=now()-interval '25 hours' WHERE id=?",
                (person,),
            ).rowcount
            == 1
        )


def test_same_holder_can_identify_again_and_later_accept_without_a_third_declaration(
    tmp_path, monkeypatch
):
    root = tmp_path / "again"
    with client(root) as c:
        d = setup(c, root)
        pair = Pair(monkeypatch)
        ref, oid = offer(d, pair, tomorrow(d))
        pair.plan = reading(
            "Quer reservar?", agenda=None, introduction=dict(value=NAME, value_source="customer")
        )
        d.send("Aqui é inês da luz.", ref)
        initial = card(d)
        assert initial["name"] == NAME and initial["provisional"]
        expire(d.store, initial["id"])
        with d.store._connect() as db:
            assert not crm.declared_name(db, ref)
        pair.plan = reading(
            "E qual horário ficou melhor?",
            agenda=None,
            introduction=dict(value=NAME.lower(), value_source="customer"),
        )
        d.send("é a inês da luz de novo", ref)
        row = trace(d)[-1][0]
        assert row["identity_reconciled"] and not d.agenda()["visits"]
        with d.store._connect() as db:
            assert crm.declared_name(db, ref) == NAME
        pair.calls.clear()
        pair.plan = reading(
            agenda=request("book", services=[], offer=oid, consent="customer"),
            introduction=None,
        )
        pair.reply = "Reservei os três pra amanhã às 10h."
        pair.override[4] = vote("result", claims=[("operation", "result")], booking_claim="book")
        _, reply = d.send("Pode marcar aquele das 10.", ref)
        assert reply == pair.reply and count(d, RECEIPTS) == [(1,)]
        (visit,) = d.agenda()["visits"]
        assert visit["customer"] == card(d)["id"] == initial["id"]


def test_other_person_veto_and_older_source_cannot_refresh_the_card(box):
    event = change("introduction", value=NAME)
    box.turn(NAME, event)
    expire(box.store, box.person)
    box.turn("Minha irmã " + NAME, dict(event, subject="other"))
    box.turn(NAME, event, authorized=False)
    with box.store._connect() as db:
        assert not crm.declared_name(db, box.ref)
    stamp = datetime.now(UTC) - timedelta(hours=2)
    for when in (stamp, stamp - timedelta(hours=1)):
        row = box.receive("Confere lá.", dict(event, value_source="h0"))
        row["verified_introduction"] = dict(name=NAME, source="h0", declared_at=when.isoformat())
        box.apply()
        with box.store._connect() as db:
            assert db.execute(
                "SELECT declared_at FROM crm_contacts WHERE conversation=?", (box.ref,)
            ).fetchone() == (stamp,)
    conflicting = box.turn("Aqui é Ana Souza", change("introduction", value="Ana Souza"))
    assert conflicting["status"] == "review"
    with box.store._connect() as db:
        assert db.execute(
            "SELECT name,declared_at FROM crm_contacts WHERE conversation=?", (box.ref,)
        ).fetchone() == (NAME, stamp)
        assert crm.person(db, box.ref) is None
