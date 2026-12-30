"""Reproduce tool and review conflicts using opaque, unedited author drafts."""

import json
from types import SimpleNamespace

import pytest
from test_luna_decisions54 import event
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, data, run, vote

from rj_studio_ai.livia_pg import free_plan, free_reply

protocol = free_protocol


@pytest.mark.parametrize(
    "kind,decision", [("withdraw", "selection_only"), ("objection", "unclear")]
)
def test_disputed_commercial_inference_preserves_public_arithmetic_only(kind, decision):
    events = [event("query", "verb"), event(kind)]
    text = "  Sem o design fica R$ 137.  "
    row, calls = run(
        PLAN | dict(events=events, quote_subject="self", groups=[["verb"]]),
        vote("customer", can_answer_without_action=True, decisions={"e1": decision}),
        repair=answer(text) | dict(quoted=["1xverb=13700"]),
        again=OK | dict(quotes=[dict(ref="1xverb=13700", cents=13700, excerpt="R$ 137")]),
        message="Sem o design quanto fica?",
    )
    assert row["commercial_read_only"] and row["effects_denied"]
    assert not row.get("quote") and not row.get("appointment")
    assert row["final"] == text
    for phase in ("correction", "reaudit"):
        packet = data(calls[phase])
        assert not packet["reading"]["events"]
        assert packet["prices"][0]["total_cents"] == 13700
        assert packet["operation_now"] is None


@pytest.mark.parametrize("flag", [dict(contact=False), dict(suspend=True), {}])
def test_no_permission_to_answer_means_no_fallback(flag):
    row, calls = run(
        PLAN | dict(events=[event("withdraw")]),
        vote(
            "customer",
            can_answer_without_action=bool(flag),
            decisions={"e0": "selection_only"},
            **flag,
        ),
    )
    assert "correction" not in calls and not row["final"]


def test_unverified_refusal_is_not_a_price_question():
    row, calls = run(
        PLAN | dict(events=[event("refuse", None)]),
        vote("customer", can_answer_without_action=True, decisions={"e0": "unclear"}),
    )
    assert "correction" not in calls and not row["final"]
    assert row["events"][0]["kind"] == "uncertain"


def test_only_catalog_arithmetic_survives_a_read_only_fallback():
    published = dict(parts=[dict(service="service:cut")], total_cents=30)
    personal = dict(parts=[dict(service="service:offer")], total_cents=20)
    assert free_plan.published_only(
        [
            published,
            personal,
            dict(published, visit="v"),
            dict(published, historical_reference="h0"),
        ],
        {"service:cut": {}, "service:offer": dict(personal=True)},
    ) == [published]


def test_two_current_individual_queries_can_be_quoted_without_a_total():
    row, calls = run(
        PLAN | dict(events=[event("query"), event("query", "verb")], quote_subject="self"),
        vote("customer"),
        repair=answer("O design sai a 63.") | dict(quoted=["1xiris=6300"]),
        again=OK | dict(quotes=[dict(ref="1xiris=6300", cents=6300, excerpt="63")]),
    )
    assert [p["total_cents"] for p in data(calls["correction"])["prices"]] == [6300, 13700]
    assert len(row["quote"]) == 1 and row["quote"][0]["total"] == 6300


@pytest.mark.parametrize("case", ["ok", "foreign", "current", "absent", "pending", "third_party"])
def test_wrong_name_index_can_only_drop_an_already_verified_echo(case):
    name = "Ilana Estavin"
    intro = SimpleNamespace(value=name, value_source="h2")
    plan = SimpleNamespace(
        introduction=intro,
        agenda=SimpleNamespace(subject="other" if case == "third_party" else "self"),
        events=[],
    )
    refs = dict(h0=dict(role="assistant" if case == "absent" else "user", content=name))
    agenda = dict(
        identity=dict(full_name_on_file=True), unanswered=["h0"] if case == "pending" else []
    )
    tools = SimpleNamespace(run=lambda fn, value: case != "foreign" and value == name)
    assert free_plan.old_declaration(
        plan, name if case == "current" else "Pode fechar", refs, agenda, tools
    ) is (case == "ok")


@pytest.mark.parametrize("decision", ["other", "accepts", "changes", "undecided"])
def test_no_retry_of_refusals_or_changes(decision):
    request = dict(op="book", offer="o", consent="customer", subject="self")
    raw = dict(agenda=request, visit_reply=dict(decision=decision, change_quote=None))
    assert free_plan.inconsistent_acceptance(json.dumps(raw)) is (decision == "other")
    raw.update(events=[event("refuse")])
    assert not free_plan.inconsistent_acceptance(json.dumps(raw))


@pytest.mark.parametrize("proposed", ["id", None])
def test_only_the_reviewed_question_can_carry_status(proposed):
    result = dict(
        kind="check",
        requires_acceptance=True,
        options=[dict(id="id", visit="v", action="cancel")],
    )
    draft = answer("Posso desmarcar essa visita?")
    wires = []
    outputs = iter([draft, OK | dict(status_option=proposed)])

    def invoke(_, wire):
        wires.append(wire)
        return json.dumps(next(outputs))

    outcome, _ = free_reply.compose(
        invoke,
        dict(evidence=dict(agenda_proof=result)),
        dict(result=result),
        [dict(role="user", content="Dia 12?")],
        {},
        None,
        lambda: True,
    )
    assert outcome.message == draft["message"]
    assert outcome.shown == (["id"] if proposed else [])
    schema = wires[1]["text"]["format"]["schema"]
    assert "status_option" in schema["required"]
    assert data(wires[1])["proposal"] == draft
