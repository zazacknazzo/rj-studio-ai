"""Replay typed decisions and their receipts. No generated reply is parsed here."""

import os
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_memory_pg import visit

from rj_studio_ai.livia_pg import crm52, crm_leads

box = inbox
crm_company = company
PG = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
BODY = "Mensagem da titular"
NOW = datetime(2031, 3, 5, tzinfo=UTC)
SERVICES = {key: dict(id=key, name=key) for key in ("cut", "hair", "nail")}


def event(kind, key=None, **extra):
    return crm52.Event(**change(kind, key, quote=BODY, **extra))


def decision(kind, job=None, **extra):
    return dict(reading=dict(agenda=job), evidence=dict(agenda_proof=dict(kind=kind)), **extra)


def batch(**prior):
    return SimpleNamespace(customer="owner", now=NOW, current={}, body=BODY, prior=prior)


@pytest.mark.parametrize("kind", ["list", "conversation"])
def test_repeated_booking_does_not_duplicate_the_opportunity(kind):
    records = [(dict(items=[dict(service="cut:short")]),)]
    db = SimpleNamespace(execute=lambda *_: records)
    job = dict(op="list", subject="self") if kind == "list" else None
    row = decision(kind, job)
    events = [
        event("choose", "cut:short"),
        event("choose", "cut"),
        event("choose", "hair"),
        event("interest", "cut"),
        event("refuse", "cut"),
        event("choose", "cut", subject="other"),
    ]
    assert crm52._commercial_events(db, batch(), row, events) == events[2:]
    slots = decision("options", dict(op="slots", services=["cut"], subject="self"))
    assert crm52._commercial_events(db, batch(), slots, events) == events
    records.clear()
    assert crm52._commercial_events(db, batch(), row, events) == events


def test_an_unrelated_receipt_cannot_reopen_an_old_selection():
    prior = batch(blocked=["cut"], events=[dict(kind="withdraw", service="cut")])
    db = SimpleNamespace(execute=lambda *_: [])
    booking = decision("receipt", dict(op="book", services=["nail"], subject="self"))
    events = [event("replace", "cut"), event("choose", "nail")]
    assert crm52._commercial_events(db, prior, booking, events) == events[1:]
    revised = [event("withdraw", "nail"), event("replace", "cut")]
    assert crm52._commercial_events(db, prior, decision("conversation"), revised) == revised
    again = decision("options", dict(op="slots", services=["cut"], subject="self"))
    inquiry = [event("query", "cut")]
    assert crm52._commercial_events(db, prior, again, inquiry) == inquiry
    # A restriction on contact alone cannot erase interest.
    assert crm52._commercial_events(db, batch(blocked=["cut"]), booking, inquiry) == inquiry


def test_only_the_new_service_can_receive_a_reviewed_conditional_price():
    row = dict(reply_review=dict(approved=True))
    events = [event("withdraw", "cut"), event("replace", "hair", condition="em sequência")]
    assert crm52._needs_quote_query(row, events, "hair")
    assert not crm52._needs_quote_query({}, events, "hair")
    assert not crm52._needs_quote_query(row, events, "cut")
    assert not crm52._needs_quote_query(row, events, "nail")
    variant = event("choose", "cut:short", condition="se couber")
    assert not crm52._needs_quote_query(row, [*events, variant], "cut:short")
    companion = event("replace", "nail", condition="se couber", subject="other")
    assert not crm52._needs_quote_query(row, [*events, companion], "nail")


def test_refusal_and_withdrawal_require_an_exact_owner_vote_even_on_a_held_reply():
    events = [event("withdraw", "hair"), event("refuse")]
    raw = [e.model_dump() for e in events]
    row = decision("conversation", events=raw, status="review", reply_review=dict(approved=False))
    row["reading"]["events"] = raw
    vote = dict(
        approved=True,
        authorized=True,
        coherent=True,
        contact=True,
        suspend=False,
        decisions=dict(e0="end_interest", e1="customer_decision"),
    )
    verify = crm52._protective_withdrawal
    assert verify(row, batch(), events, vote, SERVICES)
    assert not verify(dict(row, effects_denied=True), batch(), events, vote, SERVICES)
    assert not verify(dict(row, reading={}), batch(), events, vote, SERVICES)
    for changes in (
        dict(contact=False),
        dict(authorized=False),
        dict(suspend=True),
        dict(decisions=dict(e0="end_interest")),
        dict(decisions=dict(e0="selection_only", e1="customer_decision")),
        dict(decisions=dict(e1="end_interest", e0="customer_decision")),
    ):
        assert not verify(row, batch(), events, vote | changes, SERVICES)
    for changes in (
        dict(subject="other"),
        dict(subject="unknown"),
        dict(condition="se der"),
        dict(quote="trecho"),
        dict(service="nonexistent"),
        dict(kind="callback"),
    ):
        mixed = [events[0].model_copy(update=changes), events[1]]
        assert not verify(row, batch(), mixed, vote, SERVICES)


def test_unknown_substitution_neither_hides_a_real_refusal_nor_suspends_unrelated_interest():
    prior = batch()
    prior.current["nail"] = dict(automatic=True, stage="interest")

    def policy(stop, *more):
        return crm52._commercial(
            None,
            prior,
            SERVICES,
            [event("interest", "nail"), stop, *more],
            approved=True,
            contact=True,
            booked=set(),
        )

    unknown = event("withdraw", "unpublished")
    assert not policy(unknown)["hold"]
    assert policy(event("withdraw", "unpublished", subject="unknown"))["hold"]
    assert policy(event("refuse", "unpublished"))["hold"]
    assert policy(unknown, event("refuse"))["blocked"] == ["*", "nail"]
    assert policy(unknown, event("callback", "nail", when="2031-03-08"))["hold"]
    prior.current["nail"]["stage"] = "requested"
    assert policy(unknown)["hold"] == ["*", "nail"]


@PG
def test_conversation_and_list_replay_with_the_real_agenda(box):
    box.turn("Olá")
    with box.store._connect() as db:
        visit(db, box.person, "Corte", ago=-6, status="confirmed")
        visit(db, "another", "Corte", ago=-4, status="confirmed")
        for kind, job in (("conversation", None), ("list", dict(op="list"))):
            assert not crm52._commercial_events(
                db, batch_for(box), decision(kind, job), [event("choose", "svc")]
            )
        other = batch_for(box)
        other.customer = "unrelated"
        events = [event("choose", "svc")]
        assert crm52._commercial_events(db, other, decision("conversation"), events) == events


def batch_for(box, **prior):
    return SimpleNamespace(customer=box.person, now=datetime.now(UTC), prior=prior)


@PG
def test_immediate_check_on_cancelled_day_does_not_create_a_new_sale(box):
    box.turn("Olá")
    day = (date.today() + timedelta(days=4)).isoformat()
    with box.store._connect() as db:
        key = visit(db, box.person, "Corte", ago=-4, status="cancelled")
        job = dict(op="slots", services=["svc"], subject="self", day=day)
        events = [event("query", "svc"), event("interest", "svc"), event("choose", "svc")]

        def after(previous, **changes):
            row = decision("options", job | changes)
            return crm52._commercial_events(
                db, batch_for(box, cancelled_visit=previous), row, events
            )

        assert after(key) == events[1:]
        assert after("other") == events
        assert after(key, day="2032-04-07") == events
        assert after(key, start="15:00") == events


@PG
def test_general_refusal_and_query_keep_withdrawn_leads_closed_until_new_demand(box):
    box.turn("Quanto?", change("query", "cut"), change("query", "hair"))
    row = box.turn(
        "Nenhum dos dois. Sem retorno.",
        change("query", "cut"),
        change("query", "hair"),
        change("withdraw", "cut"),
        change("withdraw", "hair"),
        change("refuse"),
    )
    assert not box.active()
    assert row["crm"]["blocked"] == ["*", "cut", "hair"]
    box.turn("Obrigada")
    box.turn("Só uma dúvida sobre duração", change("query", "cut"), change("refuse"))
    assert not box.active() and not box.callbacks()
    row = box.receive("Quero um horário pro corte", change("query", "cut"))
    row.update(decision("options", dict(op="slots", subject="self", services=["cut"])))
    assert box.apply()["crm"]["blocked"] == ["*", "cut", "hair"]
    assert set(box.active()) == {"cut"} and not box.callbacks()


@PG
def test_verified_withdrawal_survives_rejection_of_only_the_reply(box):
    box.turn(
        "Tenho interesse no corte e nas unhas", change("query", "cut"), change("query", "nail")
    )
    for denied in (True, False):
        row = box.receive(
            "Do corte desisti. Não me chamem.",
            change("withdraw", "cut"),
            change("refuse"),
            decisions=dict(e0="end_interest", e1="customer_decision"),
            suspend=False,
        )
        row.update(
            decision("conversation"),
            status="review",
            effects_denied=denied,
            reply_review=dict(approved=False),
        )
        row["reading"]["events"] = row["events"]
        assert box.apply()["status"] == "review"
        assert set(box.active()) == ({"cut", "nail"} if denied else {"nail"})
        assert row["crm"]["blocked"] == ["*", "cut", "nail"] and not box.callbacks()


@PG
def test_condition_on_the_visit_does_not_block_the_reviewed_quote(box):
    row = box.receive(
        "Quanto fica corte e unhas se der pra fazer em sequência?",
        change("choose", "cut", condition="em sequência"),
        change("choose", "nail", condition="em sequência"),
    )
    row.update(
        quoted_for="self",
        quote=[dict(items=[dict(service=k) for k in ("cut", "nail")])],
        reply_review=dict(approved=True),
        final="Orçamento conferido",
        version=str(box.store.profile.version),
    )
    box.apply()
    assert row["quote_subjects"] == ["cut", "nail"]
    with box.store._connect() as db:
        assert set(crm_leads.bind_quote(db, box.inbound, row)["leads"]) == {"cut", "nail"}
    assert all(v["stage"] == "interest" and v["cents"] is None for v in box.active().values())
    assert not box.callbacks()
