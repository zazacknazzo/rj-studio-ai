"""Generic counterexamples from the first real channel run after CP12."""

import pytest
from test_luna_identity54 import Capture, action
from test_luna_review52 import ACCEPTED_VISIT, answer, data, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


class Composite(Capture):
    def run(self, method, *args):
        state = super().run(method, *args)
        if method == dialogue.agenda52.context:
            state["offers"][0]["stages"].append(dict(id="verb"))
        return state

    def execute(self, job, approved):
        return dict(super().execute(job, approved), visit="Design e coloração")


@pytest.mark.parametrize("complete", [True, False])
def test_uninterrupted_booking_needs_both_visit_assessments_only(complete):
    board = Composite()
    plan = reading(agenda=action(), introduction=dict(value="Mila Santos", value_source="customer"))
    review = vote("customer", "agenda")
    if complete:
        plan["visit_reply"] = ACCEPTED_VISIT
        review["visit_review"] = ACCEPTED_VISIT
    row, calls = run(
        plan,
        review,
        message="fecha os dois pra mim, mila santos",
        tools=board,
        repair=answer("Reservei os dois." if complete else "Vou conferir."),
        again=vote("result", claims=[("operation", "result")], booking_claim="book")
        if complete
        else vote("customer"),
    )
    required = calls["audit"]["text"]["format"]["schema"]["required"]
    assert "visit_review" in required and "sequence_review" not in required
    assert board.calls == ([("book", True)] if complete else [])
    assert bool(row.get("receipt_reported")) == complete
    assert bool(row.get("effects_denied")) != complete


@pytest.mark.parametrize("value", ["200", "199,99", None])
def test_booking_can_report_exact_offer_total_without_a_second_quote_request(value):
    board = Composite()
    proposal = "Reservei os dois." + (f" Fica R$ {value}." if value else "")
    claims = [("operation", "result")]
    if value:
        claims.append(("price", "prices"))
    row, calls = run(
        reading(
            agenda=action(),
            introduction=dict(value="Mila Santos", value_source="customer"),
            visit_reply=ACCEPTED_VISIT,
        ),
        vote("customer", "agenda", visit_review=ACCEPTED_VISIT),
        message="fecha os dois pra mim, mila santos",
        tools=board,
        repair=answer(proposal),
        again=vote("result", claims=claims, booking_claim="book"),
    )
    assert board.calls == [("book", True)]
    for stage in ("correction", "reaudit"):
        payload = data(calls[stage])
        assert payload["prices"][0]["total_cents"] == 20000
        assert not dialogue.option_ids(payload)
    categories = calls["reaudit"]["text"]["format"]["schema"]["$defs"]["Claim"]["properties"]
    assert "appointment_slot" not in categories["category"]["enum"]
    if value == "199,99":
        assert not row["final"] and not row.get("quote")
    else:
        assert row["final"] == proposal and row["receipt_reported"]
        assert bool(row.get("quote")) == bool(value)


@pytest.mark.parametrize("scope", ["asked_to_submit", "general_question", "unclear"])
def test_technical_assessment_requires_permission_to_submit(scope):
    query = dict(
        kind="consultation",
        service="iris",
        value="Avaliar o procedimento?",
        subject="self",
        condition=None,
        when=None,
        field=None,
    )
    submit = scope == "asked_to_submit"
    approval = vote("customer", "consultation", consultation_authorized=scope)
    row, calls = run(
        reading("Posso consultar.", intake=None, events=[query]),
        approval,
        intake=True,
        message="Pode consultar a equipe." if submit else "Vocês avaliam?",
        repair=answer("Quer que eu pergunte à equipe?"),
        again=vote("customer"),
    )
    assert bool(row.get("consultation")) == submit
    assert row["final"] and bool(row.get("effects_denied")) != submit
    assert "consultation_authorized" in calls["audit"]["text"]["format"]["schema"]["required"]


def test_calculation_selection_is_bounded_by_the_visible_catalog():
    row, calls = run(reading("Quer ver um horário?"), vote("customer"))
    assert row["final"]
    selection = calls["generation"]["text"]["format"]["schema"]["properties"]["groups"]
    assert set(selection["items"]["items"]["enum"]) == {"iris", "verb"}
