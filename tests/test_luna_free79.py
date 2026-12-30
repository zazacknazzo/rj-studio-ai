"""The models get the same business evidence. Delivery never edits their wording."""

from copy import deepcopy

import pytest
from test_luna_decisions54 import event
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, data, run, vote

from rj_studio_ai.livia_pg import free_plan, free_reply

protocol = free_protocol
YES = dict(authorized=True, coherent=True, approved=True, contact=True, suspend=False)
OWNER = dict(
    kind="introduction",
    value_source="customer",
    value="Luana Costa",
    quote="Sou Luana Costa",
    subject="self",
    condition=None,
)
STOP = dict(kind="refuse", subject="self", service=None, condition=None)
VERDICT = YES | dict(decisions={"e1": "customer_decision"})


def test_name_and_contact_are_decisions_not_an_agenda_operation():
    row = dict(audit=VERDICT, events=[OWNER, STOP])
    original = deepcopy(row)
    assert free_plan.reviewed_inputs(row) == dict(
        name_received_in_chat=True, unsolicited_outreach_declined=["*"]
    )
    assert row == original


@pytest.mark.parametrize(
    "change",
    [
        dict(suspend=True),
        dict(contact=False),
        dict(authorized=False),
        dict(approved=False),
        dict(coherent=False),
        dict(suspend=None),
    ],
)
def test_undecided_input_is_not_evidence(change):
    row = dict(audit=VERDICT | change, events=[OWNER, STOP])
    assert free_plan.reviewed_inputs(row) == {}


@pytest.mark.parametrize("change", [dict(effects_denied=True), dict(plan_veto="hold")])
def test_declined_effect_does_not_reach_author_as_an_accepted_input(change):
    assert free_plan.reviewed_inputs(dict(audit=VERDICT, events=[OWNER, STOP], **change)) == {}


@pytest.mark.parametrize(
    "change",
    [
        dict(subject="other"),
        dict(condition="se puder"),
        dict(value_source="h3"),
        dict(quote="Quero marcar"),
    ],
)
def test_a_name_is_never_recovered_from_an_unverified_declaration(change):
    assert free_plan.reviewed_inputs(dict(audit=YES, events=[OWNER | change])) == {}


def test_contact_decision_is_bound_to_an_exact_scope_and_index():
    row = dict(audit=VERDICT, events=[STOP, STOP | dict(service="verb")])
    assert free_plan.reviewed_inputs(row) == dict(unsolicited_outreach_declined=["verb"])
    row["events"][1] = STOP | dict(subject="other")
    assert not free_plan.reviewed_inputs(row)


def test_author_and_reviewer_see_the_same_contact_restriction():
    text = "  Combinado.\n Tudo bem! "
    row, calls = run(
        PLAN | dict(events=[event("refuse", None)]),
        vote("customer", decisions=dict(e0="customer_decision")),
        message="Não me chame mais.",
        repair=answer(text),
        again=OK,
    )
    assert row["final"] == text
    for phase in ("correction", "reaudit"):
        frame = data(calls[phase])
        assert frame["reviewed_inputs"] == dict(unsolicited_outreach_declined=["*"])
        assert frame["operation_now"] is None
        assert "quote_subject" not in calls[phase]["text"]["format"]["schema"]["properties"]


@pytest.mark.parametrize("who", ["self", "unknown", "other"])
def test_quote_ownership_is_a_separate_judgment(who):
    price = "1xverb=13700"
    text = "R$ 137,00  "
    row, calls = run(
        PLAN | dict(groups=[["verb"]], quote_subject="unknown"),
        vote("customer", "prices"),
        message="E a coloração?",
        repair=answer(text) | dict(quoted=[price]),
        again=OK
        | dict(quote_subject=who, quotes=[dict(ref=price, cents=13700, excerpt=text.strip())]),
    )
    schema = calls["reaudit"]["text"]["format"]["schema"]
    assert "quote_subject" in schema["required"]
    assert "default" not in schema["properties"]["quote_subject"]
    assert row["reply_review"]["quote_subject"] == who
    assert row["final"] == text and row["quoted_for"] == "unknown"
    assert "quote_subject" not in data(calls["reaudit"])["proposal"]


def test_missing_quote_scope_has_no_implicit_owner():
    assert free_reply.Review.model_validate(OK).quote_subject == "unknown"
