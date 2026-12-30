"""The ledger follows owner-bound decisions, separately from the words of a reply."""

import os
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company

from rj_studio_ai.livia_pg import crm52, crm_leads

box = inbox
crm_company = company
PG = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
BATCH = SimpleNamespace(customer="owner", now=datetime(2031, 3, 5, tzinfo=UTC))


def emitted(kind, key, **changes):
    return crm52.Event(**change(kind, key, quote="Pedido atual", **changes))


def test_readback_is_not_sales_interest_but_independent_decisions_survive():
    db = SimpleNamespace(execute=lambda *_: [])
    row = dict(reading=dict(agenda=dict(op="list")), evidence=dict(agenda_proof=dict(kind="list")))
    events = [
        emitted("query", "cut"),
        emitted("replace", "cut"),
        emitted("query", "hair"),
        emitted("interest", "nail"),
        emitted("refuse", None),
        emitted("query", "cut", subject="other"),
    ]
    select = crm52._commercial_events
    assert select(db, BATCH, row, events) == events[3:]
    row.update(quote=[dict(items=[dict(service="hair")])], quoted_for="self")
    assert select(db, BATCH, row, events) == events[2:]
    row["quoted_for"] = "unknown"
    assert select(db, BATCH, row, events) == events[3:]
    revised = [emitted("withdraw", "hair"), emitted("replace", "cut")]
    assert select(db, BATCH, row, revised) == revised


def test_add_on_search_does_not_duplicate_the_existing_stage():
    visit = dict(day="2031-03-09", items=[dict(service="cut", start=570)])
    db = SimpleNamespace(execute=lambda *_: [(visit,)])
    job = dict(
        op="slots", day=visit["day"], start="09:30", subject="self", services=["cut", "hair"]
    )
    row = dict(reading=dict(agenda=job), slot_queries=["cut"])
    events = [
        emitted("query", "cut"),
        emitted("query", "hair"),
        emitted("interest", "cut"),
        emitted("callback", "cut"),
    ]
    assert crm52._commercial_events(db, BATCH, row, events) == events[1:]
    for day, start in [(visit["day"], "13:30"), ("2031-03-10", "09:30")]:
        job.update(day=day, start=start)
        assert crm52._commercial_events(db, BATCH, row, events) == events


def test_a_query_on_the_removed_stage_cannot_reopen_it():
    db = SimpleNamespace(execute=lambda *_: [])
    proof = dict(completed="cancel", saved=dict(id="visit"), removed_stage=dict(id="cut"))
    row = dict(evidence=dict(agenda_proof=proof))
    events = [emitted("query", "cut"), emitted("refuse", "cut"), emitted("query", "hair")]
    assert crm52._commercial_events(db, BATCH, row, events) == events[1:]


def test_cancelled_stage_ends_only_its_linked_lead(monkeypatch):
    stamp = BATCH.now.isoformat()
    old = dict(customer="owner", id="booking", items=[dict(service=k) for k in ("cut", "hair")])
    after = dict(old, items=old["items"][1:], history=[dict(at=stamp)])
    lead = dict(customer="owner", visit="booking", service="cut", stage="quoted", version=1)
    linked = [lead, dict(lead, service="hair")]
    db = SimpleNamespace(execute=lambda *_: [(item.copy(),) for item in linked])
    independent = dict(lead, stage="requested", visit=None)
    monkeypatch.setattr(crm_leads, "active", lambda *_: {"cut": independent})
    saved = []
    monkeypatch.setattr(crm_leads, "put", lambda _, item: saved.append(item))
    crm_leads.scheduled(db, after, old, removed_stage="cut")
    assert saved == [
        dict(
            lead, stage="lost", withdrawn=True, version=2, at=stamp, visit=None, action="", due=None
        )
    ]
    assert independent["stage"] == "requested"
    saved.clear()
    crm_leads.scheduled(db, after, old)
    assert saved[0]["superseded"] and not saved[0].get("withdrawn")


def move():
    stages = [dict(id="cut")]
    return dict(
        visits=[dict(id="appointment", status="confirmed", stages=stages)],
        last_shown=["proposed"],
        offers=[
            dict(
                id="proposed",
                action="reschedule",
                visit="appointment",
                subject="self",
                stages=stages,
            )
        ],
    )


def test_only_a_displayed_move_for_the_same_appointment_and_owner_can_be_declined():
    row = dict(events=[change("revoke", "cut")])
    for changes in (
        dict(action="book"),
        dict(visit="stale"),
        dict(subject="other"),
        dict(id="obsolete"),
        dict(stages=[dict(id="hair")]),
    ):
        previous = move()
        previous["offers"][0].update(changes)
        crm52.bind_move_context(row, previous)
        assert "move_services" not in row
    crm52.bind_move_context(row, move())
    assert row["move_services"] == ["cut"]


@PG
def test_declining_a_move_neither_removes_a_memory_nor_requires_a_receipt(box):
    box.turn(
        "Em geral prefiro conversar pouco.",
        change("preference", field="cut", value="prefiro conversar pouco"),
    )
    for value in (None, "horário alternativo"):
        row = box.receive(
            "Prefiro manter o que estava marcado.", change("revoke", "cut", value=value)
        )
        row.update(
            reading=dict(agenda=None),
            reply_review=dict(approved=True),
            evidence=dict(agenda_proof=dict(kind="conversation")),
        )
        crm52.bind_move_context(row, move())
        assert box.apply()["status"] == "approved"
        assert row["crm"]["memory_changes"] == 0
        assert not row["crm"]["blocked"] and not box.active()
    row = box.receive("Outra dúvida", change("revoke", "hair"))
    row.update(
        reply_review=dict(approved=True), evidence=dict(agenda_proof=dict(kind="conversation"))
    )
    crm52.bind_move_context(row, move())
    assert box.apply()["validation"] == "removal_unverified"
    with box.store._connect() as db:
        assert db.execute(
            "SELECT state FROM care_memory WHERE customer=? AND topic='preference:cut'",
            (box.person,),
        ).fetchall() == [("active",)]


@PG
def test_service_correction_is_independent_of_a_general_refusal(box):
    box.turn("Tenho interesse em corte e pedicure", change("query", "cut"), change("query", "nail"))
    box.turn(
        "Em vez do corte vou querer progressiva",
        change("withdraw", "cut"),
        change("replace", "hair"),
    )
    assert set(box.active()) == {"hair", "nail"}
    row = box.receive(
        "Ficou algum corte marcado? E não precisa me chamar.",
        change("query", "cut"),
        change("refuse"),
    )
    row.update(reading=dict(agenda=dict(op="list")), evidence=dict(agenda_proof=dict(kind="list")))
    assert set(box.apply()["crm"]["blocked"]) == {"*", "cut", "hair", "nail"}
    assert set(box.active()) == {"hair", "nail"}
    assert not box.callbacks()
