"""Denied operational effects cannot authorize contact or create a refusal."""

from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_luna_crm76 import move
from test_luna_crm77 import SERVICES, batch, event, search_veto

from rj_studio_ai.livia_pg import crm52

DAY = "2031-03-10"
NAME = "Lia Cortes"


def reviewed(*events, job=None, kind="conversation", **changes):
    row = search_veto(
        dict(
            status="approved",
            events=[e.model_dump() for e in events],
            audit=dict(authorized=True, contact=True),
            history=["h0", "h1"],
            identity_on_file=True,
        ),
        slots=False,
    )
    row["reading"]["agenda"] = job
    row["evidence"]["agenda_proof"]["kind"] = kind
    row["audit"].update(changes)
    return row


def neutral(row, *, owner=None, stored=NAME, scheduled=False):
    owner = owner or batch(cancelled_visit="old")
    owner.opaque = "conversation"

    def execute(sql, args):
        assert sql.lstrip().startswith("SELECT")
        if "care_tasks" in sql:
            answer = (1,) if scheduled else None
        elif "crm_contacts" in sql:
            assert args == ("owner", "conversation") * 2
            answer = (stored,) if stored else None
        else:
            assert "agenda_records" in sql and "cancelled" in sql
            answer = (1,) if args == ("old", "owner", DAY, "cut") else None
        return SimpleNamespace(fetchone=lambda: answer)

    return crm52._search_only_veto(
        SimpleNamespace(execute=execute),
        owner,
        row,
        [crm52.Event(**e) for e in row["events"]],
        row["audit"],
        row["evidence"]["agenda_proof"],
        SERVICES,
    )


def repeated(kind):
    identity = event("introduction", value=NAME, value_source="h0")
    if kind == "cancel":
        row = reviewed(
            event("withdraw", "cut", when=DAY),
            identity,
            authorized=False,
            decisions={"e0": "selection_only"},
        )
    else:
        row = reviewed(
            event("choose", "cut", when=DAY),
            identity,
            job=dict(op="slots", subject="self", services=["cut"]),
            kind="options",
        )
    row.update(identity_source="history")
    row["audit"].update(identity_confirmed=True, references=["customer", "agenda", "h0"])
    return row


@pytest.mark.parametrize("kind", ["cancel", "slots"])
def test_redundant_identity_needs_matching_record_and_independent_proof(kind):
    row = repeated(kind)
    assert neutral(row)
    assert not neutral(row, stored=None)
    assert not neutral(row, stored="Lia Esteves")
    assert not neutral(dict(row, history=[]))
    assert not neutral(dict(row, identity_source=None))
    assert not neutral(dict(row, identity_echo_verified=False))
    assert not neutral(dict(row, identity_on_file=False))
    assert not neutral(dict(row, audit=dict(row["audit"], identity_confirmed=None)))
    before = batch(cancelled_visit="old")
    before.current["cut"] = dict(stage="quoted")
    assert neutral(row, owner=before) is (kind == "slots")
    assert before.current == {"cut": {"stage": "quoted"}}
    before.current["cut"]["due"] = DAY
    assert not neutral(row, owner=before)


def test_cancel_requires_owner_receipt_and_exact_decision_index_even_without_claims():
    row = reviewed(event("withdraw", "cut", when=DAY), decisions={"e0": "unsupported"}, claims=[])
    assert neutral(row)
    assert not neutral(row, owner=batch(cancelled_visit="other"))
    assert not neutral(row, owner=batch())
    for wrong in (dict(e1="unsupported"), dict(e0="end_interest"), dict(e0="customer_decision")):
        row["audit"]["decisions"] = wrong
        assert not neutral(row)


def test_deadline_without_start_only_refers_to_a_single_displayed_option():
    job = dict(
        op="reschedule",
        subject="self",
        visit="appointment",
        day=DAY,
        services=["cut"],
        departure="11:30",
    )
    row = reviewed(job=job, authorized=False)
    row["action_allowed"] = "only_consult"
    calendar = move()
    calendar["offers"][0].update(day=DAY, arrival="11:15", finish="11:45")
    crm52.bind_move_context(row, calendar)
    assert neutral(row)
    calendar["last_shown"].append("other")
    crm52.bind_move_context(row, calendar)
    assert not neutral(row)
    query = reviewed(event("query", "cut"), job=job, authorized=False)
    query["action_allowed"] = "only_consult"
    crm52.bind_move_context(query, calendar)
    assert neutral(query)
    calendar["visits"][0]["status"] = "cancelled"
    crm52.bind_move_context(query, calendar)
    assert not neutral(query)


def test_proposed_status_check_is_not_authority_or_a_callback():
    job = dict(op="check_confirm", visit="appointment", subject="self")
    row = reviewed(job=job, kind="check", authorized=False)
    option = dict(visit="appointment", action="confirm")
    row["evidence"]["agenda_proof"].update(requires_acceptance=True, options=[option])
    assert neutral(row)
    option["visit"] = "other"
    assert not neutral(row)


def test_no_effect_cannot_remove_an_existing_restriction_or_ignore_a_mixed_request():
    prior = batch(hold=["hair"], blocked=["cut"], withdrawn=["cut"])
    row = reviewed(references=["customer"])
    assert neutral(row, owner=prior)
    assert prior.prior == dict(hold=["hair"], blocked=["cut"], withdrawn=["cut"])
    assert not neutral(row, scheduled=True)
    assert not neutral(row, owner=batch(callback_record=dict(day=DAY)))
    assert not neutral(row, owner=batch(pending=True))
    assert not neutral(dict(row, status="review"))
    for key in ["contact", "identity_confirmed", "refusals_respected", "removals_confirmed"]:
        assert not neutral(dict(row, audit=dict(row["audit"], **{key: False})))
    assert not neutral(reviewed(claims=[dict(category="privacy")]))
    assert not neutral(reviewed(suspend=True))
    for kind in ("callback", "refuse", "uncertain", "withdraw", "revoke", "handoff", "field"):
        mixed = repeated("slots")
        mixed["events"].append(event(kind, "cut").model_dump())
        assert not neutral(mixed)


def test_offer_and_calendar_disputes_do_not_imply_a_contact_decision():
    row = reviewed(
        claims=[
            dict(category="visit_status", references=["agenda"]),
            dict(category="appointment_slot", references=["agenda", "h1"]),
            dict(category="no_booking", references=["agenda", "h1"]),
        ]
    )
    assert neutral(row)
    row["audit"]["claims"].append(dict(category="privacy", references=["customer"]))
    assert not neutral(row)
    conflict = reviewed(
        event("choose", "cut", when=DAY, condition="data"),
        references=["customer", "clock"],
        claims=[dict(category="fact", references=["clock", "customer"])],
    )
    assert neutral(conflict)
    conflict["audit"]["references"] = ["customer", "agenda"]
    assert not neutral(conflict)
