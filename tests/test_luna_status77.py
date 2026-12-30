"""Independent customer references, never interpretation of the model's prose."""

import pytest
from test_luna_cancel59 import Calendar
from test_luna_cancel_stage61 import StageCalendar
from test_luna_status76 import presence, turn
from test_luna_status76 import protocol as free_protocol

from rj_studio_ai.livia_pg import cancel_visit, free_cancel

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")


@pytest.mark.parametrize("with_day", [True, False])
@pytest.mark.parametrize("with_time", [True, False])
def test_common_date_even_if_another_visit_is_mentioned(monkeypatch, with_day, with_time):
    desk = Calendar(monkeypatch)
    desk.cal.future.append(dict(desk.visit, id="other", day="2032-04-07"))
    desk.context["visits"] = desk.cal.visits()
    target = "06/04 às 13h" if with_time else "06/04"
    desk.scope.update(order="customer", locator=target, start="13:00" if with_time else None)
    if not with_day:
        desk.scope.update(day=None)
    row, _ = turn(desk, f"Desmarca só {target}. Mantém 07/04.", other=dict(desk.scope, day=None))
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")], row


@pytest.mark.parametrize(
    "labels", [["os dois serviços"], ["f-23", "f-82"], ["pedicure", "manicure"]]
)
def test_composition_is_a_constraint_not_a_locator(monkeypatch, labels):
    desk = Calendar(monkeypatch)
    desk.scope.update(
        order="customer", locator="06/04", services=["f-23", "f-82"], service_quotes=labels
    )
    row, _ = turn(
        desk,
        "Desmarca 06/04, os dois serviços.",
        other=dict(desk.scope, day=None, services=[], service_quotes=[]),
    )
    assert len(desk.writes) == 1, row


@pytest.mark.parametrize(
    "change",
    [
        "year",
        "late",
        "both",
        "different",
        "reverse",
        "subset",
        "labels",
        "invalid",
        "veto",
        "version",
    ],
)
def test_date_does_not_override_conflicting_evidence_or_a_race(monkeypatch, change):
    desk = Calendar(monkeypatch)
    desk.scope.update(order="customer", locator="06/04")
    other = dict(desk.scope, day=None)
    if change in ("year", "late"):
        desk.cal.future.append(dict(desk.visit, id="other", day="2033-04-06"))
        if change == "year":
            desk.context["visits"] = desk.cal.visits()
    elif change == "both":
        other["locator"] = "06/04;07/04"
    elif change == "different":
        other["locator"] = "07/04"
    elif change == "reverse":
        other.update(services=["f-82", "f-23"], service_quotes=["os dois serviços"])
    elif change == "subset":
        other.update(services=["f-23"], service_quotes=["pedicure"])
    elif change == "labels":
        other.update(services=["f-23", "f-82"], service_quotes=["pedicure", "luzes"])
    elif change == "invalid":
        other.update(day="2031-04-06")
    elif change == "veto":
        other = dict(no_order="unclear")
    elif change == "version":
        desk.visit["version"] += 1
    row, _ = turn(
        desk, "Desmarca 06/04, os dois serviços. Mantenha 07/04.", other=other, reported=None
    )
    assert not desk.writes, row


def test_weekday_is_a_weaker_consensus_and_is_rechecked(monkeypatch):
    desk = Calendar(monkeypatch)
    desk.scope.update(order="customer", locator="essa visita")
    desk.cal.future.append(dict(desk.visit, id="other", day="2032-04-13"))
    row, _ = turn(
        desk,
        "Na terça 06/04 não vou. Desmarca essa visita.",
        other=dict(desk.scope, day=None, weekday=2, locator="terça 06/04"),
        reported=None,
    )
    assert not desk.writes and row["evidence"]["agenda_proof"]["kind"] == "expired"


def test_matching_presence_citations_can_independently_identify_the_target(monkeypatch):
    desk = presence(monkeypatch, "pending")
    desk.visit["items"] = desk.visit["items"][:1]
    desk.context["visits"] = desk.cal.visits()
    desk.scope.update(
        order="customer",
        locator="pedicure de 06/04 às 13h",
        start="13:00",
        services=["f-23"],
        service_quotes=["pedicure"],
    )
    other = dict(desk.scope, day=None, weekday=2, locator="minha pedicure de 06/04 às 13h")
    row, _ = turn(
        desk, "Confirmo a pedicure de 06/04 às 13h.", other=other, op="confirm", reported="confirm"
    )
    assert desk.writes == [dict(op="status", id="visit", version=3, status="confirmed")], row


@pytest.mark.parametrize("change", ["ok", "other", "veto", "whole", "late"])
def test_the_two_tools_must_select_the_same_stage(monkeypatch, change):
    desk = StageCalendar(monkeypatch)
    desk.scope.update(
        decision=cancel_visit.STAGE_PREFIX + "f-82",
        order="customer",
        day=None,
        locator="a segunda etapa",
        services=[],
        service_quotes=[],
    )
    other = dict(desk.scope)
    if change == "other":
        other.update(decision=cancel_visit.STAGE_PREFIX + "f-23")
    elif change == "veto":
        other = dict(no_order="unclear")
    elif change == "whole":
        other.update(decision="cancel_my_whole_visit_now")
    elif change == "late":
        desk.cal.future.append(dict(desk.visit, id="other", day="2032-04-07"))
    row, calls = turn(
        desk,
        "Tira só a segunda etapa, mantém o resto.",
        other=other,
        reported="cancel" if change == "ok" else None,
    )
    if change == "ok":
        assert desk.writes == [dict(op="cancel_stage", id="visit", version=3, service="f-82")], row
    else:
        assert not desk.writes and not desk.shown, row
    for key in ("generation", "audit"):
        fields = calls[key]["text"]["format"]["schema"]["properties"]["cancel_scope"]["anyOf"][0][
            "properties"
        ]
        assert fields["order"]["enum"] == ["customer"]
        assert "cancel_my_stage_now" not in fields["decision"]["enum"]
        assert desk.scope["decision"] in fields["decision"]["enum"]


@pytest.mark.parametrize(
    "change", ["ok", "shown", "wrong", "other", "conflict", "more", "no_question"]
)
def test_only_reviewed_current_status_options_survive(change):
    option = dict(id="one", visit="owner", action="confirm")
    result = dict(kind="check", options=[option], requires_acceptance=True)
    if change == "other":
        option.update(subject="other")
    elif change == "more":
        result["options"].append(dict(option, id="two"))
    elif change == "no_question":
        result.update(requires_acceptance=False)
    shown = ["two"] if change == "conflict" else ["one"] if change == "shown" else []
    approved = "two" if change == "wrong" else "one"
    assert free_cancel.status_options(result, shown, approved) == (
        ["one"] if change in ("ok", "shown") else []
    )
