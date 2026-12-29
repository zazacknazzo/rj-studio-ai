"""Explicit cancellation evidence, one stage per preference and a locked calendar."""

import pytest
from test_luna_cancel59 import RECEIPT, Calendar
from test_luna_cancel_stage61 import NOTICE
from test_luna_partial64 import ORDER, REPLY, treatment
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, cancel_visit

SHORT = dict(consent="customer", op="cancel", subject="self", condition=None)
WHOLE = "Retire por completo meu atendimento de terça, por gentileza."


@pytest.mark.parametrize(
    "team,allowed",
    [
        ([None], True),
        ([1], True),
        ([0], False),
        ([0, 1], True),
        ([1, 0], False),
        ([None, None, None], False),
    ],
)
def test_partial_staff_follows_the_removed_service_in_a_full_request(monkeypatch, team, allowed):
    desk = treatment(monkeypatch)
    stages = desk.context["visits"][0]["stages"]
    staff = [None if i is None else stages[i]["staff"] for i in team]
    desk.scope.update(
        order="Quero retirar a massagem facial",
        locator="a massagem facial",
        services=["massage"],
        service_quotes=["massagem facial"],
        day=desk.visit["day"],
    )
    # Recorded scopes have no weekday. The old request still carries its full constraints.
    row, _ = desk.turn(
        message="Quero retirar a massagem facial do atendimento de amanhã.",
        author=dict(desk.scope, start="13:00"),
        request_changes=dict(
            services=["massage"], staff=staff, day=desk.visit["day"], weekday=2, start="13:00"
        ),
        repair=answer("Retirei a massagem facial. O banho de argila continua às 13h."),
        again=NOTICE,
    )
    assert desk.checked == [("cancel", True)]
    proof = row["evidence"]["agenda_proof"]
    if allowed:
        assert desk.writes == [dict(op="cancel_stage", service="massage", id="visit", version=3)]
        assert row["receipt_reported"]
        assert proof["removed_stage"] == stages[1] and proof["remaining_stages"] == stages[:1]
    else:
        assert proof == {"kind": "scope"} and not desk.writes


@pytest.mark.parametrize("change", [None, "staff", "disagree"])
def test_short_request_keeps_the_reviewed_stage_and_its_team(monkeypatch, change):
    desk = treatment(monkeypatch)
    desk.message = ORDER
    if change == "staff":
        desk.cal.view["staff"][1]["version"] += 1
    second = dict(desk.scope, services=["massage"]) if change == "disagree" else desk.scope
    row, _ = run(
        reading(agenda=SHORT, cancel_scope=desk.scope),
        vote("customer", "agenda", cancel_scope=second),
        message=ORDER,
        tools=desk,
        history=[],
        timestamps=[],
        repair=answer(REPLY),
        again=NOTICE,
    )
    proof = row["evidence"]["agenda_proof"]
    if change:
        assert not desk.writes and not desk.shown
        assert proof["kind"] == ("expired" if change == "staff" else "missing_visit")
    else:
        assert row["receipt_reported"] and proof["removed_stage"]["id"] == "clay"
        assert desk.writes == [dict(op="cancel_stage", service="clay", id="visit", version=3)]


def existing_visit(monkeypatch):
    desk = Calendar(monkeypatch)
    desk.visit.update(day="2032-04-27")
    desk.context["visits"] = desk.cal.visits()
    desk.scope.update(day=None, weekday=2, order=WHOLE, locator="de terça", service_quotes=[])
    return desk


def compact(desk, *, proposal=SHORT, author=None, audit=None):
    desk.message = WHOLE
    return run(
        reading(agenda=proposal, cancel_scope=author or desk.scope),
        audit or vote("customer", "agenda", cancel_scope=desk.scope),
        message=WHOLE,
        tools=desk,
        history=[],
        timestamps=[],
        repair=answer("Retirei seu atendimento de terça."),
        again=RECEIPT,
    )


def test_weekday_can_refer_to_a_later_booking_without_copying_its_date(monkeypatch):
    desk = existing_visit(monkeypatch)
    desk.cal.future.append(dict(desk.visit, id="different", day="2032-04-28"))
    desk.context["visits"] = desk.cal.visits()
    row, calls = compact(desk)
    assert row["receipt_reported"]
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")]
    assert row["reading"]["agenda"]["consent"] == WHOLE
    assert row["reading"]["agenda"]["day"] is None
    audit = data(calls["audit"])["reading"]
    assert audit["agenda"] == {"op": "cancel"} and "cancel_scope" not in audit
    for name in ("generation", "audit"):
        schema = calls[name]["text"]["format"]["schema"]
        order = schema["properties"]["cancel_scope"]["anyOf"][0]
        assert "weekday" in order["required"]
        assert "default" not in order["properties"]["weekday"]
    request = calls["generation"]["text"]["format"]["schema"]["properties"]["agenda"]
    short, full, empty = request["anyOf"]
    assert set(short["required"]) == set(SHORT) and not short["additionalProperties"]
    assert full == {"$ref": "#/$defs/Request"} and empty == {"type": "null"}


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("one_time", [False, True])
def test_one_weekday_cannot_choose_between_weeks_even_with_one_sided_time(
    monkeypatch, late, one_time
):
    desk = existing_visit(monkeypatch)
    later = [dict(item, start=item["start"] + 60) for item in desk.visit["items"]]
    desk.cal.future.append(
        dict(desk.visit, id="also", day="2032-04-13", items=later, start=840, end=915)
    )
    if not late:
        desk.context["visits"] = desk.cal.visits()
    row, _ = compact(desk, author=dict(desk.scope, start="13:00" if one_time else None))
    assert not desk.writes and not row.get("receipt_reported")
    assert desk.checked == ([("cancel", True)] if late else [("check_cancel", False)])
    if late:
        assert row["evidence"]["agenda_proof"] == {"kind": "expired"}


@pytest.mark.parametrize(
    "change",
    ["veto", "day", "weekday", "time", "locked_day", "holder", "version", "no_order", "visit"],
)
def test_compact_request_never_bypasses_review_or_locked_coordinates(monkeypatch, change):
    desk = existing_visit(monkeypatch)
    second = dict(desk.scope)
    if change == "day":
        second["day"] = "2032-04-13"
    elif change == "weekday":
        second["weekday"] = 3
    elif change == "time":
        second["start"] = "13:45"
    elif change == "locked_day":
        desk.visit["day"] = "2032-04-20"
    elif change == "holder":
        desk.visit["customer"] = "different"
    elif change == "version":
        desk.visit["version"] += 1
    elif change == "no_order":
        second = dict(no_order="information")
    elif change == "visit":
        second["visit"] = "other"
    audit = vote("customer", "agenda", authorized=change != "veto", cancel_scope=second)
    row, _ = compact(desk, audit=audit)
    assert not desk.writes and not row.get("receipt_reported")
    if change in {"locked_day", "holder", "version"}:
        assert row["evidence"]["agenda_proof"] == {"kind": "expired"}


@pytest.mark.parametrize(
    "extra",
    [
        dict(op="check_cancel"),
        dict(consent=None),
        dict(subject="other"),
        dict(condition="pending"),
        dict(staff=["wrong"]),
        dict(offer="unsolicited"),
    ],
)
def test_invalid_short_form_or_additional_constraints_cannot_be_filled_in(monkeypatch, extra):
    desk = existing_visit(monkeypatch)
    row, calls = compact(desk, proposal=SHORT | extra)
    assert row["failure"] == "schema" and list(calls) == ["generation"]
    assert not desk.checked and not desk.writes


def test_short_form_requires_current_eligibility_and_an_author_scope(monkeypatch):
    desk = existing_visit(monkeypatch)
    row, _ = compact(desk, author=dict(no_order="unclear"))
    assert row["failure"] == "schema" and not desk.checked
    desk.context["identified"] = False
    assert cancel_visit.expand(SHORT, desk.scope, desk.context) == SHORT
    with pytest.raises(ValueError):
        agenda52.Request.model_validate(SHORT)
