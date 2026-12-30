"""A day without a commitment is distinct from a day without salon vacancies."""

from functools import partial

import pytest
from test_luna_evidence81 import both
from test_luna_free73 import OK, PLAN
from test_luna_prices65 import ReadDesk, query
from test_luna_review52 import answer, data, run, vote
from test_luna_visits79 import visit

from rj_studio_ai.livia_pg import dialogue, free_reply


def test_owner_lookup_reaches_both_lunas_with_current_dates_and_attendance(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    monkeypatch.setattr(dialogue, "converse", partial(dialogue.converse, reply_protocol=free_reply))
    desk = ReadDesk()
    desk.cal.future[0].update(day="2027-02-04", status="pending")
    text = "Pra quarta não ficou nada. A de quinta ainda espera sua confirmação."
    row, calls = run(
        dict(PLAN, agenda=query("list"), goal="existing", quote_subject="self"),
        vote("customer", "result"),
        message="Então quarta não tenho nada? E quinta, falta eu confirmar?",
        history=[
            dict(role="user", content="E se eu fizer os dois na quarta dia 3?"),
            dict(role="assistant", content="Consigo encaixar na quarta."),
        ],
        tools=desk,
        repair=answer(text),
        again=OK,
    )
    assert row["original"] == row["final"] == text
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    for stage in ("audit", "correction", "reaudit"):
        payload = data(calls[stage])
        proof = payload["result"]
        assert proof["lookup_now"] == "owner_visits" and proof["visit_count"] == 1
        assert proof["owner_schedule"] == dict(
            scope="all_upcoming_for_owner",
            days_with_visits=["2027-02-04"],
            other_days="no_upcoming_visit_for_owner",
            salon_availability="not_evaluated_by_this_list",
        )
        (appointment,) = proof["visits"]
        assert appointment["scheduled"] and appointment["service_count"] == 2
        assert appointment["attendance_confirmation"] == "awaiting_customer"
        assert proof["awaiting_attendance_confirmation"] == [appointment["id"]]
        assert not payload.get("operation_now") and "search" not in payload
    assert desk.cited["visits"] == desk.cal.visits()


@pytest.mark.parametrize("denied", [True, False])
def test_counts_visits_separately_from_days_and_ignores_unbooked_options(denied):
    visits = [visit("v1"), visit("v2", start="15:00")]
    facts = dict(agenda=dict(visits=visits, offers=[dict(day="2027-01-09")]))
    if denied:
        facts.update(effects_denied=True)
    else:
        facts.update(result=dict(kind="list", visits=visits))
    for projection in both(facts):
        source = projection["agenda" if denied else "result"]
        assert source["owner_schedule"]["days_with_visits"] == ["2027-01-08"]
        assert source["visit_count"] == 2
        assert "awaiting_attendance_confirmation" not in source
        assert "search" not in projection


@pytest.mark.parametrize("linked", [True, False])
def test_no_absolute_statement_about_an_unlinked_empty_profile(linked):
    identity = dict(source="linked_customer" if linked else "declared_contact")
    facts = dict(agenda=dict(visits=[], identity=identity), result=dict(kind="list", visits=[]))
    for projection in both(facts):
        source = projection["result"]
        assert ("owner_schedule" in source) == linked
        if linked:
            assert source["owner_schedule"]["days_with_visits"] == []


@pytest.mark.parametrize("kind", ["receipt", "restricted", "options"])
def test_before_image_cannot_become_a_list_read(kind):
    facts = dict(agenda=dict(visits=[visit()]), result=dict(kind=kind))
    for projection in both(facts):
        assert "owner_schedule" not in projection["agenda"]
        assert "owner_schedule" not in projection["result"]


@pytest.mark.parametrize("action", ["book", "reschedule", "cancel", "confirm"])
def test_recheck_is_scoped_to_delivered_slots_before_a_new_operation(action):
    from rj_studio_ai.livia_pg import free_visits

    option = dict(id="choice", action=action, stages=[dict(at="10:00")], day="2031-01-08")
    facts = dict(agenda=dict(offers=[option]))
    for frame in both(facts):
        live = frame["agenda"]["offers"][0]
        assert bool(live.get("still_available")) == (action in ("book", "reschedule"))
        assert live["id"] == option["id"]
    assert "still_available" not in option
    for override in (dict(effects_denied=True), dict(result=dict(kind="list", visits=[]))):
        assert "still_available" not in free_visits.project(facts | override)["agenda"]["offers"][0]
