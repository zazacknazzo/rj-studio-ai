"""Each Luna chooses its own literal evidence. A delivered offer stays explicit."""

import pytest
from test_luna_cancel59 import Calendar
from test_luna_free_cancel74 import wire
from test_luna_status76 import protocol as free_protocol
from test_luna_status76 import turn

from rj_studio_ai.livia_pg import cancel_visit, free_cancel

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")
BODY = "Na terça 06/04 não vou conseguir ir. Desmarca meu horário das 13h."


def pending(monkeypatch):
    desk = Calendar(monkeypatch)
    desk.visit.update(status="pending")
    desk.context["visits"] = desk.cal.visits()
    desk.scope.update(order="customer", locator=["terça 06/04", "13h"], start="13:00")
    return desk


def test_independent_fragments_can_differ_without_losing_any_constraint(monkeypatch):
    desk = pending(monkeypatch)
    row, calls = turn(desk, BODY, other=dict(desk.scope, locator=["06/04", "das 13h"]))
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")], row
    for stage in ("generation", "audit"):
        fields = calls[stage]["text"]["format"]["schema"]["properties"]["cancel_scope"]["anyOf"][0]
        assert fields["properties"]["locator"]["type"] == "array"
    assert row["final"] == "Texto do modelo"


@pytest.mark.parametrize(
    "parts",
    [
        ["terça 06/04 das 13h"],
        ["13h", "06/04"],
        ["06/04", "13h", "13h"],
        ["06/04", "15h"],
        ["06/04;13h"],
        [],
        ["06/04", ""],
    ],
)
def test_both_locators_must_be_exact_non_overlapping_and_ordered(monkeypatch, parts):
    desk = pending(monkeypatch)
    turn(desk, BODY, other=dict(desk.scope, locator=parts), reported=None)
    assert not desk.writes


def test_no_disagreement_or_race_is_resolved_by_the_new_format(monkeypatch):
    for case in ("other", "version", "ambiguous", "no_order"):
        desk = pending(monkeypatch)
        second = dict(desk.scope)
        if case == "other":
            second.update(visit="other")
        if case == "version":
            desk.visit["version"] += 1
        if case == "ambiguous":
            desk.cal.future.append(dict(desk.visit, id="other"))
        if case == "no_order":
            second = dict(no_order="unclear")
        turn(desk, BODY, other=second, reported=None)
        assert not desk.writes


def test_offer_branch_requires_a_current_status_id_and_preserves_other_actions(monkeypatch):
    desk = pending(monkeypatch)
    key = desk.scope["visit"]
    offer = dict(id="status", action="cancel", visit=key)
    desk.context["offers"] = [
        offer,
        dict(offer, visit="stale", id="old"),
        dict(id="free", action="book"),
    ]
    schema = wire(desk.context, False)["text"]["format"]["schema"]
    status = schema["properties"]["agenda"]["anyOf"][0]
    assert status["properties"]["offer"] == dict(type="string", enum=["status"])
    assert status["properties"]["visit"]["enum"] == [key]
    assert status["properties"]["op"]["enum"] == ["cancel"]
    assert set(status["required"]) == set(schema["$defs"]["Request"]["required"])
    generic = schema["$defs"]["Request"]["properties"]["op"]["enum"]
    assert "cancel" not in generic and {"check_cancel", "book", "list", "slots"} <= set(generic)
    assert "cancel_scope" not in schema["properties"]
    # A model that omits the delivered choice still cannot execute by visit alone.
    raw = dict(
        op="cancel", subject="self", condition=None, visit=key, offer=None, consent="customer"
    )
    assert cancel_visit.expand(raw, None, desk.context, free=True) == raw
    assert not free_cancel.status_options({}, [], None)


@pytest.mark.parametrize(
    "case", ["valid", "version", "consent", "condition", "not_displayed", "foreign", "scope"]
)
def test_repeated_order_needs_the_delivered_cancellation_and_current_consent(monkeypatch, case):
    from test_agenda52 import request

    from rj_studio_ai.livia_pg import agenda52

    desk = pending(monkeypatch)
    cal = desk.cal
    cal.customer["version"] = 1
    cal.view.update(pairsVersion=1, now=600, revision=1)
    offered = cal._status_entry(desk.visit, "cancel", "status")
    cal.previous = dict(
        owner=cal.owner(),
        subject_id=cal.person,
        options52={"status": offered},
        shown=[] if case == "not_displayed" else ["status"],
        versions=cal.versions([offered["command"]]),
    )
    message = "Pode cancelar a visita desse dia mesmo."
    job = agenda52.Request(
        **request("cancel", visit=desk.scope["visit"], services=[], consent=message, offer="status")
    )
    job._selection = agenda52.bind_offer(job, dict(offers=[offered["public"]]))
    if case == "version":
        desk.visit["version"] += 1
    if case == "consent":
        job.consent = None
    if case == "condition":
        job.condition = "se não tiver custo"
    if case == "foreign":
        job.subject = "other"
    if case == "scope":
        job.services = job.services[:1]
    proof = cal.commit(job, message)
    assert bool(desk.writes) == (case == "valid"), proof
