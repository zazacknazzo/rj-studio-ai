"""Operational vetoes are not contact decisions. Quote scope needs independent proof."""

from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from test_luna_crm76 import move
from test_luna_crm77 import PG, SERVICES, batch, change, decision, event, search_veto
from test_luna_crm77 import box as inbox
from test_luna_crm77 import crm_company as company

from rj_studio_ai.livia_pg import crm52, crm_leads

box = inbox
crm_company = company


def moved(row, day):
    calendar = move()
    calendar["offers"][0]["day"] = day
    row.update(decision("conversation"), reply_review=dict(approved=True))
    crm52.bind_move_context(row, calendar)


@PG
def test_dated_condition_on_move_never_grants_contact_or_overrides_a_callback(box):
    day = (date.today() + timedelta(days=3)).isoformat()
    box.turn("Não me procure", change("refuse", "hair"))

    def condition():
        row = box.receive(
            "Se não pagar mais",
            change("uncertain", "cut", when=day, condition="preço"),
            suspend=False,
        )
        moved(row, day)
        return box.apply()["crm"]

    first = condition()
    assert first["blocked"] == ["hair"] and not first["hold"] and not box.active()
    box.turn("Me avisa do corte", change("callback", "cut", when=day))
    assert box.callbacks() == [day]
    second = condition()
    assert "cut" in second["hold"] and not box.callbacks()
    assert box.active()["cut"]["stage"] == "requested"
    assert second["blocked"] == ["hair"]


def alternative_price(row):
    option = dict(id="option", subject="self", action="book", stages=[dict(id="nail")])
    job = dict(op="slots", subject="self", services=["nail"])
    row.update(
        decision("options", job),
        shown=["option"],
        quoted_for="unknown",
        quote=[dict(items=[dict(service="nail")])],
        reply_review=dict(approved=True, quote_subject="self", quotes=[dict(cents=4500)]),
    )
    row["evidence"]["agenda_proof"]["options"] = [option]
    return row


@PG
def test_confirmed_price_for_a_displaced_owner_binds_only_after_review(box):
    box.turn("Quero pedicure", change("interest", "nail"))
    row = box.receive("Pode reservar?", change("choose", "nail", condition="horário ocupado"))
    alternative_price(row)
    row.update(
        final="Esse horário não está disponível. A pedicure custa R$ 45.",
        version=str(box.store.profile.version),
    )
    assert box.apply()["quote_subjects"] == ["nail"]
    with box.store._connect() as db:
        assert list(crm_leads.bind_quote(db, box.inbound, row)["leads"]) == ["nail"]
    assert box.active()["nail"]["stage"] == "interest"
    assert box.active()["nail"]["cents"] is None


@PG
def test_operational_veto_does_not_change_previous_restrictions_or_register_interest(box):
    box.turn("Sem retorno para o corte", change("refuse", "cut"))
    for op, proof, changes in [
        ("list", "list", []),
        (None, "conversation", []),
        (
            None,
            "conversation",
            [
                change("interest", "hair"),
                change("introduction", value="Iara Moreti", value_source="customer"),
            ],
        ),
        ("slots", "options", [change("choose", "nail", condition="se sair a tempo")]),
    ]:
        row = search_veto(box.receive("Só uma consulta", *changes), slots=False)
        row["reading"]["agenda"] = dict(op=op, subject="self", services=["nail"]) if op else None
        row["audit"].update(
            references=["customer", "clock"],
            claims=[dict(category="visit_status", references=["agenda"])],
        )
        row["evidence"]["agenda_proof"]["kind"] = proof
        outcome = box.apply()["crm"]
        assert outcome["blocked"] == ["cut"] and not outcome["hold"] and not outcome["changes"]
        assert not box.active() and not box.callbacks()


def test_a_repeated_replacement_skips_only_the_previously_closed_and_inactive_service():
    events = [event("withdraw", "hair"), event("replace", "nail"), event("choose", "nail")]
    row = decision("receipt", dict(op="book", subject="self", services=["nail"]))
    row["evidence"]["agenda_proof"].update(completed="book", saved=dict(id="visit"))
    old = batch(blocked=["hair"], withdrawn=["hair"])
    select = crm52._commercial_events
    assert select(None, old, row, events) == events[2:]
    assert select(None, batch(blocked=["hair"]), row, events) == events
    for stop in (
        event("refuse"),
        event("callback", "hair"),
        event("withdraw", "nail"),
        event("uncertain", "hair"),
    ):
        assert select(None, old, row, [*events, stop]) == [*events, stop]
    old.current["hair:short"] = dict(stage="requested")
    assert select(None, old, row, events) == events


def test_an_uncertain_condition_requires_the_exact_displayed_offer_and_no_contact_event():
    day = "2031-03-11"
    condition = event("uncertain", "cut", when=day, condition="horário")
    row = dict(events=[condition.model_dump()])
    moved(row, "2031-03-12")
    assert "move_condition" not in row
    moved(row, day)
    assert row["move_condition"] == ["cut", day]
    verify = crm52._move_condition_only
    proof = dict(kind="conversation")
    assert not verify(None, batch(generic=dict(due=day)), row, [condition], proof, SERVICES)
    assert not verify(None, batch(), row, [condition, event("refuse")], proof, SERVICES)
    assert not verify(None, batch(), row, [condition, event("callback", "cut")], proof, SERVICES)
    for changes in (
        dict(subject="other"),
        dict(service="hair"),
        dict(field="other"),
        dict(when=None),
    ):
        assert not verify(
            None, batch(), row, [condition.model_copy(update=changes)], proof, SERVICES
        )


def test_independent_quote_scope_cannot_assign_prices_to_another_person():
    owner = batch()
    owner.current["nail"] = dict(stage="interest")
    request = event("choose", "nail", condition="vaga ocupada")
    row = alternative_price({})
    verify = crm52._reviewed_owner_price
    assert verify(row, [request], owner)
    assert not verify(row, [request], batch())
    assert not verify(row, [request, event("query", "nail", subject="other")], owner)
    assert not verify(dict(row, quoted_for="other"), [request], owner)
    assert not verify(dict(row, shown=[]), [request], owner)
    for changes in (
        dict(quote_subject="unknown"),
        dict(quote_subject="other"),
        dict(approved=False),
        dict(quotes=[]),
    ):
        assert not verify(dict(row, reply_review=row["reply_review"] | changes), [request], owner)
    row["evidence"]["agenda_proof"]["options"][0]["subject"] = "other"
    assert not verify(row, [request], owner)
