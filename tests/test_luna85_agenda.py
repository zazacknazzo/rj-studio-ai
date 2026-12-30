"""Separate pending decisions, tool intake and conversation, without proposing text."""

import pytest
from test_luna_cancel81 import BODY, pending
from test_luna_decisions54 import event
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, data, run, vote
from test_luna_status76 import turn

from rj_studio_ai.livia_pg import dialogue

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")


def two_visits(monkeypatch, *, same_date=False):
    desk = pending(monkeypatch)
    second = dict(desk.visit, id="another")
    if not same_date:
        second.update(day="2032-04-08")
    desk.cal.future.append(second)
    visits = desk.cal.visits()
    other = next(v["id"] for v in visits if v["id"] != desk.scope["visit"])
    desk.context.update(visits=visits, offers=[dict(id="question", action="cancel", visit=other)])
    return desk, other


def test_new_order_for_another_target_has_two_independent_scope_checks(monkeypatch):
    desk, other = two_visits(monkeypatch)
    row, calls = turn(desk, BODY)
    for stage in ("generation", "audit"):
        spec = calls[stage]["text"]["format"]["schema"]["properties"]
        direct = spec["cancel_scope"]["anyOf"][0]["properties"]
        assert direct["visit"]["enum"] == [desk.scope["visit"]]
        assert len(data(calls[stage])["agenda"]["visits"]) == 2
    offered = calls["generation"]["text"]["format"]["schema"]["properties"]["agenda"]["anyOf"][0]
    assert offered["properties"]["offer"]["enum"] == ["question"]
    assert offered["properties"]["visit"]["enum"] == [other]
    assert data(calls["audit"])["reading"]["agenda"] == {"op": "cancel"}
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")], row


@pytest.mark.parametrize("case", ["old_target", "ambiguous", "disagree", "stale", "changed"])
def test_pending_target_never_supplies_consent_or_disambiguates(monkeypatch, case):
    desk, other = two_visits(monkeypatch, same_date=case == "ambiguous")
    if case == "old_target":
        desk.context["offers"][0]["visit"] = desk.scope["visit"]
    if case == "stale":
        desk.context["offers"][0]["visit"] = "absent"
    if case == "changed":
        desk.visit["version"] += 1
    audit = dict(desk.scope, visit=other) if case == "disagree" else desk.scope
    turn(desk, BODY, other=audit, reported=None)
    assert not desk.writes


def test_examples_are_never_evidence_of_customer_requests():
    phrase = "Pode deixar, já te respondo por aqui!"
    row, calls = run(PLAN, vote("customer"), repair=answer(phrase), again=OK)
    assert "voice" not in data(calls["generation"])
    assert "voice" in data(calls["correction"])
    assert row["final"] == row["original"] == phrase
    assert row["free_crm"] is True


@pytest.mark.parametrize("free", [True, False])
def test_only_the_free_plan_may_propose_the_new_commercial_events(free):
    payload = dialogue.wire("reading52", dialogue.Internal, "", dict(timeline={}), free=free)
    kinds = payload["text"]["format"]["schema"]["$defs"]["Event"]["properties"]["kind"]["enum"]
    assert ({"defer", "supersede"} & set(kinds)) == ({"defer", "supersede"} if free else set())


def test_private_request_summary_cannot_assign_an_effect_or_change_the_message():
    proposal = answer("  A Eva!  ") | dict(pedido_agora="book", shown=[])
    row, calls = run(PLAN, vote("customer"), repair=proposal, again=OK)
    spec = calls["correction"]["text"]["format"]["schema"]
    assert spec["required"][0] == "pedido_agora"
    assert "default" not in spec["properties"]["pedido_agora"]
    assert row["final"] == row["original"] == "  A Eva!  "
    assert data(calls["reaudit"])["proposal"] == answer(row["final"])
    assert not row["events"]


def test_additive_interest_has_a_computable_total_without_inventing_a_quote():
    row, calls = run(
        PLAN | dict(events=[event("interest"), event("interest", "verb")], quote_subject="self"),
        vote("customer"),
        repair=answer("Quando seria?") | dict(quoted=[]),
        again=OK,
    )
    assert [p["total_cents"] for p in data(calls["correction"])["prices"]] == [6300, 13700, 20000]
    assert not row.get("quote")


def test_revision_has_the_draft_but_neither_reviewer_nor_customer_inherits_it():
    import json

    from rj_studio_ai.livia_pg import free_reply

    veto = dict(OK, approved=False, issue="Trajeto invertido.", retry=True)
    outputs = iter([answer("Antes"), veto, answer("Agora"), OK])
    calls = []

    def invoke(stage, wire):
        calls.append(data(wire))
        return json.dumps(next(outputs))

    row = dict(evidence=dict(agenda_proof=None))
    draft, _ = free_reply.compose(
        invoke, row, {}, [dict(role="user", content="E o tempo de viagem?")], {}, None, lambda: True
    )
    assert calls[2]["unpublished_draft"] == "Antes"
    assert "unpublished_draft" not in calls[3]
    assert "review_observation" not in calls[3] and calls[3]["proposal"] == answer("Agora")
    assert draft.message == "Agora"


def test_price_catalog_remains_evidence_even_without_crm_attribution():
    row, calls = run(
        PLAN | dict(groups=[["iris"]], quote_subject="self"),
        vote("customer", "prices"),
        repair=answer("Tenho às 16h.") | dict(quoted=[]),
        again=dict(quotes=[], conferencia="Horário coincide com a oferta", verdict="approve"),
    )
    schema = calls["reaudit"]["text"]["format"]["schema"]
    assert schema["required"][-2:] == ["conferencia", "verdict"]
    assert schema["properties"]["quotes"]["maxItems"] == 0
    assert data(calls["reaudit"])["prices"]
    assert row["final"] == "Tenho às 16h." and not row.get("quote")


@pytest.mark.parametrize("twice", [True, False])
def test_one_metered_truncation_retry_even_on_a_coordinated_reread(monkeypatch, twice):
    import json

    from test_luna_coordination81 import ACCEPT, ALLOW, FACTS, LOOK, PAIR, RECONSIDER, WRITE, Desk
    from test_luna_exhaustion62 import stopped

    from rj_studio_ai.livia_pg import free_reply

    desk = Desk()
    stages = [
        LOOK,
        RECONSIDER,
        None,
        None if twice else WRITE,
        ALLOW,
        answer(PAIR),
        dict(OK, reported="book"),
    ]
    calls = []

    def call(stage, wire):
        proposal = stages[len(calls)]
        calls.append((stage, wire))
        if len(calls) <= 5:
            assert not desk.calls
        if proposal is None:
            raise stopped()
        return json.dumps(proposal), None

    row = dialogue.converse(
        company="ficticia",
        version="5",
        facts=FACTS,
        voice={},
        history=[],
        message=ACCEPT,
        call=call,
        source="simulation",
        current=lambda: True,
        intake=False,
        timestamps=[],
        pending_request=None,
        zone="America/Sao_Paulo",
        tools=desk,
        reply_protocol=free_reply,
    )
    assert row["plan_truncated"] and calls[2] == calls[3]
    assert len(calls) == (4 if twice else 7)
    assert desk.calls == ([] if twice else [("book", True)])
    assert row.get("final") == (None if twice else PAIR)


def test_a_factual_note_is_never_authority_to_ignore_a_veto():
    from rj_studio_ai.livia_pg.free_reply import Review

    vote = Review.model_validate(
        dict(
            quotes=[],
            conferencia="Sem divergência.",
            verdict=dict(issue="Outro fato não confirmado.", retry=False),
        )
    )
    assert not vote.approved and not vote.retry


def test_full_first_turn_calendar_includes_the_requested_day_across_new_year(monkeypatch):
    from datetime import datetime

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 30, 12, tzinfo=tz)

    monkeypatch.setattr(dialogue, "datetime", Frozen)
    desk = pending(monkeypatch)
    desk.context.update(visits=[], today="2026-12-30")
    row, calls = run(
        dict(PLAN, agenda=None),
        vote("customer"),
        message="Na quinta, dia 28?",
        history=[],
        timestamps=[],
        tools=desk,
        repair=answer("Qual serviço?"),
        again=OK,
    )
    for stage in ("generation", "audit", "correction", "reaudit"):
        clock = data(calls[stage])["clock"]
        assert ["2027-01-28", 4] in clock["dates"]
        assert clock["next_weekday"]["quinta-feira"]["day"] == "2026-12-31"
    assert row["final"] == "Qual serviço?"
