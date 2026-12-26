"""Read results are evidence, never authority to perform an operation."""

import pytest
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


class Availability:
    current = True

    def run(self, fn, *args):
        if fn == dialogue.agenda52.context:
            return dict(offers=[])
        assert fn == dialogue.agenda52.carry and args[1] == self.offered
        return True

    def execute(self, job, approved):
        assert job.op == "slots" and not approved
        return dict(kind="options", options=[dict(id=self.offered[0], action="book")])


@pytest.mark.parametrize("authorized,valid", [(True, True), (True, False), (False, True)])
def test_wide_search_can_support_a_narrower_audited_reply(monkeypatch, authorized, valid):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    board = Availability()
    board.services = ["iris"]
    board.offered = ["opt-1"]
    plan = reading(agenda=request("slots", services=board.services, day="2027-01-07"))
    row, calls = run(
        plan,
        vote("result", issue="Pesquisa mais ampla que o pedido.", authorized=authorized),
        message="Quinta de manhã.",
        tools=board,
        repair=dict(message="Tenho às nove.", shown=board.offered),
        again=vote(
            "result",
            claims=[("appointment_slot", "result")],
            issue=None if valid else "Horário errado.",
        ),
    )
    assert row["effects_denied"]
    assert bool(row["final"]) == (authorized and valid)
    for stage in ("correction", "reaudit"):
        payload = data(calls[stage])
        assert ("result" in payload) == authorized
        assert payload["reading"]["events"] == [] and not payload["reading"].get("agenda")
        assert not payload["capabilities"]["can_book_for_others"]
        assert not payload["capabilities"]["can_forward_booking_to_staff"]


@pytest.mark.parametrize("action", ["book", "confirm", "cancel", "reschedule"])
def test_status_change_requires_its_own_delivered_option(action):
    context = dict(timeline={}, agenda=dict(offers=[dict(action=action, id="abc")]))
    wire = dialogue.wire("reading52", dialogue.Internal, dialogue.AUTHOR, context)
    props = wire["text"]["format"]["schema"]["$defs"]["Request"]["properties"]
    choices = props["op"]["enum"]
    assert {"slots", "check_confirm", "check_cancel"} <= set(choices)
    assert set(choices) & {"confirm", "cancel"} == {action} & {"confirm", "cancel"}


def test_empty_source_cannot_authorize_a_fact():
    assert dialogue.evidence_keys(dict(service_guidance={}, can_pay=False)) == {"can_pay"}


def test_calendar_pairs_in_local_time_and_literal_source_for_auditor(monkeypatch):
    from datetime import date, timedelta

    from test_luna_identity54 import Capture, action
    from test_luna_review52 import answer

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    board = Capture()
    row, calls = run(
        reading(agenda=action(), introduction=dict(value="sueli dias", value_source="customer")),
        vote("customer", "agenda", issue="Autorização incerta", authorized=False),
        message="sueli dias",
        tools=board,
        repair=answer("Quer reservar?"),
        again=vote("customer"),
    )
    assert not board.calls and row["effects_denied"]
    clock = data(calls["generation"])["clock"]
    today = date.fromisoformat(clock["local"][:10])
    mapping = clock["next_weekday"]
    assert len(mapping) == 7
    assert date.fromisoformat(mapping[clock["hoje"]]["day"]) == today + timedelta(days=7)
    assert date.fromisoformat(mapping[clock["amanha"]]["day"]) == today + timedelta(days=1)
    assert mapping["quinta-feira"]["weekday"] == 4
    payload = data(calls["audit"])
    assert payload["customer"] == "sueli dias"
    assert dialogue._current_introduction(payload)
    assert not dialogue._current_introduction(dict(payload, customer="outra pessoa"))
    assert "presença literal" in calls["audit"]["instructions"]
    assert "sueli dias" not in calls["audit"]["instructions"]
