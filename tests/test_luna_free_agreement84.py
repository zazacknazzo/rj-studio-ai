"""The two readings are independent. Only the shared interpretation reaches delivery."""

from copy import deepcopy

import pytest
from test_luna_facts77 import lookup
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_free79 import YES
from test_luna_identity54 import action
from test_luna_review52 import ACCEPTED_VISIT, answer, data, run, vote
from test_luna_two_visits67 import ACCEPT, Desk

from rj_studio_ai.livia_pg import free_facts, free_plan, free_reply

protocol = free_protocol


@pytest.mark.parametrize("veto", [False, True])
def test_acceptance_is_shared_only_after_an_independent_vote(veto):
    desk = Desk()
    cmd = desk.previous["options52"]["xy1"]["command"]
    cmd["items"].append(dict(service="iris", name="Design", staff="a", start=945))
    desk.offer.update(stages=desk._stages(cmd["items"]))
    desk.previous["versions"] = desk.versions([cmd])
    original = "  Fechei!\nAté lá.  "
    verdict = dict(issue="Uma condição foi omitida.", retry=False) if veto else "approve"
    review = dict(reported="book", quotes=[], verdict=verdict)
    row, calls = run(
        PLAN | dict(agenda=action(), visit_reply=ACCEPTED_VISIT),
        vote("customer", "agenda", action_allowed="book", visit_review=ACCEPTED_VISIT),
        tools=desk,
        message=ACCEPT,
        repair=answer(original),
        again=review,
    )
    assert list(calls) == ["generation", "audit", "correction", "reaudit"], row
    audit = data(calls["audit"])
    dates = data(calls["generation"])["clock"]["dates"]
    assert len(dates) == 36 and dates == audit["clock"]["dates"]
    assert "visit_reply" not in audit["reading"] and "reviewed_inputs" not in audit
    author = data(calls["correction"])
    assert author["reviewed_inputs"] == dict(
        accepted_visit=dict(
            time_scope="whole_visit",
            start_for_entire_visit="15h00",
            stage_starts=["15h00", "15h45"],
        )
    )
    assert data(calls["reaudit"]) == dict(author, proposal=answer(original))
    assert list(author)[-2:] == ["dialogue", "reviewed_inputs"]
    schema = calls["reaudit"]["text"]["format"]["schema"]
    assert list(schema["properties"]) == schema["required"]
    assert schema["required"][-1] == "verdict"
    assert "reported" in schema["required"][:-1]
    assert not {"approved", "issue", "retry"}.intersection(schema["properties"])
    yes, no = schema["properties"]["verdict"]["anyOf"]
    assert yes["enum"] == ["approve"]
    assert no["required"] == ["issue", "retry"] and not no["additionalProperties"]
    assert row["final"] == (None if veto else original)


@pytest.fixture
def transfer():
    return dict(
        audit=dict(YES, visit_review=dict(ACCEPTED_VISIT, private="not evidence")),
        visit_reply="accepts",
        visit_time_scope="whole_visit",
        action_allowed="reschedule",
        reading=dict(agenda=dict(op="reschedule", offer="destination", subject="self")),
        evidence=dict(
            agenda_proof=dict(
                kind="receipt",
                completed="reschedule",
                offer="destination",
                saved=dict(id="internal", version=2),
                slot=dict(stages=[dict(at="10h15"), dict(at="11h00")]),
            )
        ),
    )


def test_transfer_carries_only_the_new_schedule_and_scope(transfer):
    before = deepcopy(transfer)
    assert free_plan.reviewed_inputs(transfer) == dict(
        accepted_visit=dict(
            time_scope="whole_visit",
            start_for_entire_visit="10h15",
            stage_starts=["10h15", "11h00"],
        )
    )
    assert before == transfer


@pytest.mark.parametrize(
    "path,value",
    [
        ("effects_denied", True),
        ("visit_reply", "changes"),
        ("visit_time_scope", "specific_stage"),
        ("action_allowed", "only_consult"),
        ("audit.authorized", False),
        ("audit.visit_review.change_quote", "Só se for ao mesmo tempo"),
        ("audit.visit_review.time_scope", "not_mentioned"),
        ("audit.visit_review", None),
        ("reading.agenda.subject", "other"),
        ("reading.agenda.condition", "conditional"),
        ("evidence.agenda_proof.completed", "book"),
        ("evidence.agenda_proof.offer", "prior"),
        ("evidence.agenda_proof.kind", "conflict"),
        ("evidence.agenda_proof.saved", None),
        ("evidence.agenda_proof.slot.stages", [dict(at="10h15")]),
    ],
)
def test_no_consensus_without_two_readings_and_the_matching_receipt(transfer, path, value):
    obj = transfer
    *parent, field = path.split(".")
    for key in parent:
        obj = obj[key]
    obj[field] = value
    assert not free_plan.reviewed_inputs(transfer)


def test_the_new_result_and_prior_options_have_separate_scopes():
    facts = lookup("15:00")
    prior = lookup("10:00")["result"]["options"]
    facts["agenda"].update(offers=prior, last_shown=[prior[0]["id"]])
    original = deepcopy(facts)
    frame = free_facts.present(facts, None)
    assert frame["result"]["options"][0]["arrival"] == "15:00"
    assert frame["agenda"]["offers"][0]["arrival"] == "10:00"
    assert "current_offer_times" not in frame["agenda"]
    assert frame["agenda"]["offers_scope"] == "before_lookup"
    assert original == facts


def test_pending_attendance_is_not_a_pending_write():
    visits = [dict(id="a", status="pending"), dict(id="b", status="confirmed")]
    facts = dict(
        agenda=dict(visits=visits, identity=dict(source="linked_customer")),
        result=dict(kind="list", visits=visits),
    )
    before = deepcopy(facts)
    for view in (free_facts.planning(facts), free_facts.present(facts, None)):
        for source in ("agenda", "result"):
            assert view[source]["awaiting_attendance_confirmation"] == ["a"]
    assert free_facts.present(facts, None)["operation_now"] is None
    assert facts == before


@pytest.mark.parametrize(
    "invalid",
    [
        dict(verdict="approve", issue="disputed"),
        dict(verdict="approve", retry=True),
        dict(verdict="approve", approved=False),
        dict(verdict="yes"),
        dict(verdict=dict(issue=None, retry=False)),
        dict(verdict=dict(issue="wrong", retry=True, approved=True)),
    ],
)
def test_malformed_or_ambiguous_ballots_never_release_text(invalid):
    with pytest.raises(ValueError):
        free_reply.Review.model_validate(dict(quotes=[], **invalid))


def test_objection_is_not_overridden_even_when_its_explanation_looks_positive():
    verdict = dict(issue="Está tudo certo", retry=True)
    vote = free_reply.Review.model_validate(dict(verdict=verdict, quotes=[]))
    assert vote.retry and not vote.approved
    assert free_reply.verify(vote, {}, {}, {}) == verdict["issue"]
    old = free_reply.Review.model_validate(OK | dict(issue="conflict"))
    assert free_reply.verify(old, {}, {}, {}) == "conflict"


def test_both_reviews_and_author_keep_zero_minutes_and_the_actual_other_margins():
    facts = lookup("17:45", departure="18:30", strict_departure=False)
    early = deepcopy(facts["result"]["options"][0])
    early.update(id="early", arrival="17:25", finish="18:10")
    facts["result"]["options"].append(early)
    before = deepcopy(facts)
    for view in (free_facts.planning(facts), free_facts.present(facts, None)):
        assert view["result"]["minutes_to_deadline"] == {
            facts["result"]["options"][0]["id"]: 0,
            "early": 20,
        }
    assert facts == before


@pytest.mark.parametrize("found", [True, False])
def test_reference_space_is_identical_even_after_an_empty_lookup(found):
    from rj_studio_ai.livia_pg import dialogue

    available = [dict(id="new")] if found else []
    facts = dict(
        agenda=dict(offers=[dict(id="old")]),
        result=dict(kind="options", options=available),
        operation_now=None,
    )
    turns = [dict(role="user", content="E se for de outro jeito?")]
    author = free_reply.packet("answer52", dialogue.Answer, "", facts, turns)
    review = free_reply.packet(
        "audit52", free_reply.Review, "", dict(facts, proposal=answer("Vou conferir.")), turns
    )
    ids = ["new"] if found else []
    assert data(author)["selectable_now"] == data(review)["selectable_now"] == ids
    spec = author["text"]["format"]["schema"]["properties"]["shown"]
    assert spec["items"].get("enum", []) == ids and spec["maxItems"] == len(ids)
    assert facts["agenda"]["offers"] == [dict(id="old")]
