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


@pytest.mark.parametrize("closed,allowed", [(True, True), (False, True), (True, False)])
def test_already_closed_service_does_not_own_an_independent_booking(closed, allowed):
    from test_luna_identity54 import action
    from test_luna_review52 import FACTS
    from test_luna_two_visits67 import ACCEPT, Desk

    desk = Desk()
    care = dict(blocked=["iris"], closed_interests=["iris"] if closed else [])
    plan = PLAN | dict(agenda=action(), events=[event("withdraw", "iris"), event("choose", "verb")])
    decision = vote(
        "customer",
        "agenda",
        action_allowed="book" if allowed else "only_consult",
        can_answer_without_action=False,
        decisions={} if closed else {"e0": "selection_only"},
    )
    row, calls = run(
        plan,
        decision,
        tools=desk,
        message=ACCEPT,
        facts=dict(FACTS, care_context=care),
        repair=answer("Tudo certo!"),
        again=OK | dict(reported="book"),
    )
    assert row["reading"]["events"][0]["kind"] == "withdraw"
    assert [x["kind"] for x in data(calls["audit"])["reading"]["events"]] == (
        ["choose"] if closed else ["withdraw", "choose"]
    )
    assert desk.calls == ([("book", True)] if allowed and closed else []), row
    assert care["blocked"] == ["iris"]


@pytest.mark.parametrize(
    "protected", ["variant", "active", "refuse", "different", "condition", "same"]
)
def test_current_or_conflicting_restrictions_remain_in_review(protected):
    job = SimpleNamespace(
        op="book",
        subject="self",
        offer="existing",
        services=[
            "iris:1" if protected == "variant" else "iris" if protected == "same" else "verb"
        ],
    )
    change = event("refuse" if protected == "refuse" else "withdraw", "iris")
    if protected == "different":
        change["subject"] = "other"
    if protected == "condition":
        change["condition"] = "x"
    care = dict(
        blocked=["iris"],
        closed_interests=["iris"],
        interests=[dict(service="iris")] if protected == "active" else [],
    )
    events = [SimpleNamespace(**change)]
    assert free_plan.current_events(events, job, care) == events


def test_upcoming_list_keeps_source_ids_and_sort_order_separate_from_vacancies():
    from rj_studio_ai.livia_pg import free_facts

    visits = [
        dict(id=k, day=d, stages=[dict(at=h)])
        for k, d, h in [
            ("last", "2031-03-13", "09:15"),
            ("later", "2031-03-12", "15:00"),
            ("first", "2031-03-12", "10:00"),
        ]
    ]
    data = free_facts.present(dict(result=dict(kind="list", visits=visits)), None)
    assert data["result"]["chronological_ids"] == ["first", "later", "last"]
    assert data["result"]["visit_count"] == 3
    assert visits[0]["id"] == "last" and "weekday_name" not in visits[0]
    empty = free_facts.present(dict(result=dict(kind="list", visits=[])), None)
    assert empty["result"]["visit_count"] == 0 and "search" not in empty
    unknown = free_facts.present(dict(result=dict(kind="list")), None)
    assert "visit_count" not in unknown["result"]


@pytest.mark.parametrize("case", ["complete", "twice", "unknown", "changed", "veto"])
def test_settled_plan_length_limit_happens_before_any_effect(case):
    from test_luna_exhaustion62 import stopped
    from test_luna_review52 import FACTS

    from rj_studio_ai.generation import GenerationFailure
    from rj_studio_ai.livia_pg import luna

    attempts = []

    def call(stage, wire):
        attempts.append(stage)
        if len(attempts) == 1:
            if case == "unknown":
                raise GenerationFailure("provider_incomplete")
            raise stopped()
        if stage == "generation" and case == "twice":
            raise stopped()
        if stage == "audit" and case == "veto":
            raise stopped()
        outputs = dict(
            generation=PLAN, audit=vote("customer"), correction=answer("Oi!"), reaudit=OK
        )
        return json.dumps(outputs[stage]), None

    row = luna.run_turn(
        company="ficticia",
        version="5",
        facts=FACTS,
        message="Oi!",
        history=[],
        timestamps=[],
        voice={},
        call=call,
        current=lambda: case != "changed" or not attempts,
    )
    assert attempts == ["generation"] * (1 if case in ("unknown", "changed") else 2) + (
        ["audit", "correction", "reaudit"]
        if case == "complete"
        else ["audit"]
        if case == "veto"
        else []
    )
    assert bool(row.get("final")) == (case == "complete")
    assert not row.get("appointment")
    if case == "complete":
        assert row["plan_truncated"] and row["final"] == "Oi!" and len(row["stages"]) == 5
