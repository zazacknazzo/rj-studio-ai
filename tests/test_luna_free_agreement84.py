"""The two readings are independent. Only the shared interpretation reaches delivery."""

from copy import deepcopy

import pytest
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_free79 import YES
from test_luna_identity54 import action
from test_luna_review52 import ACCEPTED_VISIT, answer, data, run, vote
from test_luna_two_visits67 import ACCEPT, Desk

from rj_studio_ai.livia_pg import free_plan

protocol = free_protocol


@pytest.mark.parametrize("veto", [False, True])
def test_acceptance_is_shared_only_after_an_independent_vote(veto):
    desk = Desk()
    cmd = desk.previous["options52"]["xy1"]["command"]
    cmd["items"].append(dict(service="iris", name="Design", staff="a", start=945))
    desk.offer.update(stages=desk._stages(cmd["items"]))
    desk.previous["versions"] = desk.versions([cmd])
    original = "  Fechei!\nAté lá.  "
    review = OK | dict(reported="book")
    if veto:
        review.update(approved=False, issue="Uma condição foi omitida.")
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
