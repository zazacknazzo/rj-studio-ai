"""Free planning of an owner-scoped status command, independent of the reply text."""

from copy import deepcopy

import pytest
from test_luna_cancel59 import Calendar
from test_luna_cancel_stage61 import StageCalendar
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, data, run, vote

from rj_studio_ai.livia_pg import dialogue, free_reply

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")


def turn(desk, body, *, op="cancel", other=None, reported="cancel", name=None):
    desk.message = body
    plan = PLAN | dict(
        agenda=dict(op=op, consent="customer", condition=None, subject="self"),
        cancel_scope=desk.scope,
    )
    if name:
        plan["introduction"] = dict(value=name, value_source="customer")
    return run(
        plan,
        vote("customer", "agenda", cancel_scope=other or desk.scope),
        tools=desk,
        message=body,
        history=[],
        timestamps=[],
        repair=answer("Texto do modelo"),
        again=OK | dict(reported=reported),
    )


def presence(monkeypatch, status):
    desk = Calendar(monkeypatch)
    desk.visit["status"] = status
    desk.context["visits"] = desk.cal.visits()
    desk.scope.update(decision="confirm_my_presence_now", order="Confirmo")
    return desk


@pytest.mark.parametrize("status", ["pending", "booked"])
def test_presence_without_requiring_another_message(monkeypatch, status):
    desk = presence(monkeypatch, status)
    row, calls = turn(desk, "Confirmo minha presença amanhã.", op="confirm", reported="confirm")
    assert desk.writes == [dict(op="status", id="visit", version=3, status="confirmed")], row
    assert row["final"] == "Texto do modelo" and row["receipt_reported"]
    assert data(calls["audit"])["reading"]["agenda"] == {"op": "confirm"}
    assert "cancel_scope" not in data(calls["audit"])["reading"]
    for stage in ("generation", "audit"):
        props = calls[stage]["text"]["format"]["schema"]["properties"]
        branch = props["cancel_scope"]["anyOf"][0]["properties"]
        assert "confirm_my_presence_now" in branch["decision"]["enum"]
        if stage == "generation":
            assert "confirm" in props["agenda"]["anyOf"][0]["properties"]["op"]["enum"]


@pytest.mark.parametrize("change", ["no_order", "operation", "version", "sender", "day", "status"])
def test_presence_requires_two_matching_orders_on_a_pending_visit(monkeypatch, change):
    desk = presence(monkeypatch, "confirmed" if change == "status" else "pending")
    other = dict(desk.scope)
    if change == "no_order":
        other = dict(no_order="unclear")
    if change == "operation":
        other["decision"] = "cancel_my_whole_visit_now"
    if change == "version":
        desk.visit["version"] += 1
    if change == "sender":
        desk.visit["sender"] = "not-owner"
    if change == "day":
        other["day"] = "2032-04-07"
    row, _ = turn(desk, "Confirmo minha presença amanhã.", op="confirm", other=other, reported=None)
    assert not desk.writes
    assert row["evidence"]["agenda_proof"]["kind"] in {"scope", "expired"}


@pytest.mark.parametrize("other_clock", [None, "13:45"])
def test_stage_clock_is_not_the_arrival(monkeypatch, other_clock):
    desk = StageCalendar(monkeypatch)
    desk.scope.update(services=["f-82"], service_quotes=["mão"], start="13:45", locator="mão")
    row, _ = turn(
        desk, "Desmarca só a mão de amanhã às 13:45.", other=dict(desk.scope, start=other_clock)
    )
    assert desk.writes == [dict(op="cancel_stage", id="visit", version=3, service="f-82")], row
    proof = row["evidence"]["agenda_proof"]
    assert proof["removed_stage"]["at"] == "13:45"
    assert [s["id"] for s in proof["remaining_stages"]] == ["f-23"]


@pytest.mark.parametrize("name, allowed", [("Vera Luz", True), ("Joana Luz", False)])
def test_repeated_literal_name_is_checked_against_the_owner(monkeypatch, name, allowed):
    desk = StageCalendar(monkeypatch)
    row, _ = turn(
        desk,
        f"Sou {name}. Desmarca só o pé de amanhã.",
        name=name,
        reported="cancel" if allowed else None,
    )
    assert bool(desk.writes) is allowed, row
    if allowed:
        assert desk.writes[0]["op"] == "cancel_stage"
    else:
        assert row["evidence"]["agenda_proof"]["kind"] == "expired"


@pytest.mark.parametrize("other", [dict(no_order="unclear"), dict(decision="cancel_my_stage_now")])
def test_single_stage_does_not_offer_partial_or_invent_missing_visit(monkeypatch, other):
    desk = Calendar(monkeypatch)
    desk.visit["items"] = desk.visit["items"][:1]
    desk.context["visits"] = desk.cal.visits()
    row, calls = turn(desk, "Desmarca a visita de amanhã.", other=other, reported=None)
    assert not desk.writes and not desk.shown
    assert row["evidence"]["agenda_proof"] == dict(kind="scope", requires_clarification=True)
    for stage in ("generation", "audit"):
        props = calls[stage]["text"]["format"]["schema"]["properties"]
        branch = props["cancel_scope"]["anyOf"][0]["properties"]
        assert branch["decision"]["enum"] == ["cancel_my_whole_visit_now"]


def test_only_delivered_capabilities_are_executable(monkeypatch):
    desk = Calendar(monkeypatch)

    def fields(offers):
        context = dict(agenda=dict(desk.context, offers=deepcopy(offers)), timeline={})
        payload = free_reply.plan_wire(dialogue.wire("reading52", dialogue.Internal, "", context))
        schema = payload["text"]["format"]["schema"]
        fields = schema["$defs"]["Request"]["properties"]
        if offers:
            return schema["properties"]["agenda"]["anyOf"][-2]["properties"]
        return fields

    none = fields([])
    assert none["offer"] == dict(type="null")
    assert not {"book", "reschedule", "confirm"}.intersection(none["op"]["enum"])
    assert none["visit"]["anyOf"][0]["enum"] == [desk.scope["visit"]]
    option = dict(id="current", action="book")
    ordinary = fields([option])
    assert ordinary["offer"]["enum"] == ["current"]
    assert "book" in ordinary["op"]["enum"] and "reschedule" not in ordinary["op"]["enum"]
    movable = fields([dict(option, move_visits=[desk.scope["visit"]])])
    assert {"book", "reschedule"}.issubset(movable["op"]["enum"])


def test_no_private_authority_or_foreign_choice_in_acceptance(monkeypatch):
    desk = Calendar(monkeypatch)
    offers = [
        dict(id="current", action="book", move_visits=["old"]),
        dict(id="for-other", action="book", subject="other"),
        dict(id="stale", action="cancel", visit="old"),
    ]
    context = dict(agenda=dict(desk.context, offers=offers), timeline={})
    payload = free_reply.plan_wire(dialogue.wire("reading52", dialogue.Internal, "", context))
    schema = payload["text"]["format"]["schema"]
    fields = schema["properties"]["agenda"]["anyOf"][-2]["properties"]
    assert fields["offer"] == dict(type="string", enum=["current"])
    assert fields["op"] == dict(type="string", enum=["book"])
    assert fields["consent"] == dict(type="string", enum=["customer"])
    assert fields["subject"] == dict(type="string", enum=["self"])
    assert fields["condition"] == dict(type="null")
    assert not any(k.startswith("_") for k in fields)
    assert "name" not in fields
