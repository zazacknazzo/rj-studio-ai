"""Structured keys for direct cancellation never imply consent."""

from copy import deepcopy

import pytest

from rj_studio_ai.livia_pg import cancel_visit, dialogue, free_cancel, free_reply


@pytest.fixture
def agenda():
    return dict(
        today="2032-04-05",
        identified=True,
        identity=dict(name_required=False, source="linked_customer", full_name_on_file=True),
        visits=[
            dict(
                id="v1", day="2032-04-08", stages=[dict(id="a", service="Hidratação", at="14:30")]
            ),
            dict(
                id="v2",
                day="2032-04-09",
                stages=[
                    dict(id="b", service="Corte", at="13:00"),
                    dict(id="a", service="Hidratação", at="14:00"),
                ],
            ),
        ],
        offers=[],
    )


def wire(agenda, auditor):
    data = dict(agenda=agenda, timeline={})
    if auditor:
        data.update(phase="plan", reading=dict(agenda=dict(op="cancel")), customer="uma mensagem")
        return dialogue.wire("audit52", dialogue.Verdict, "", data)
    return free_reply.plan_wire(dialogue.wire("reading52", dialogue.Internal, "", data))


@pytest.mark.parametrize("auditor", [False, True])
def test_plan_and_blind_audit_use_only_owner_keys(agenda, auditor):
    original = deepcopy(agenda)
    payload = wire(agenda, auditor)
    before = deepcopy(payload)
    assert free_cancel.constrain(payload, agenda) is payload
    assert original == agenda
    assert payload["input"] == before["input"]
    assert cancel_visit.GUIDE in payload["instructions"]
    branch, abstain = payload["text"]["format"]["schema"]["properties"]["cancel_scope"]["anyOf"]
    fields = branch["properties"]
    assert list(fields) == branch["required"]
    assert list(fields)[-2:] == ["service_quotes", "services"]
    assert fields["visit"]["enum"] == ["v1", "v2"]
    assert fields["services"]["items"]["enum"] == ["a", "b"]
    assert "minItems" not in fields["services"]
    assert "enum" not in fields["service_quotes"]["items"]
    assert "no_order" in abstain["required"]
    assert (
        "enum"
        not in before["text"]["format"]["schema"]["properties"]["cancel_scope"]["anyOf"][0][
            "properties"
        ]["visit"]
    )


@pytest.mark.parametrize("auditor", [False, True])
def test_not_exposed_when_no_direct_cancellation_is_available(agenda, auditor):
    agenda["identified"] = False
    payload = wire(agenda, auditor)
    before = deepcopy(payload)
    assert free_cancel.constrain(payload, agenda) == before
    assert "cancel_scope" not in payload["text"]["format"]["schema"]["properties"]


def test_correct_keys_alone_cannot_resolve_ambiguous_visits(agenda):
    scope = cancel_visit.Scope(
        decision="cancel_my_whole_visit_now",
        order="Cancela a hidratação",
        locator="a hidratação",
        visit="v1",
        day=None,
        start=None,
        services=["a"],
        service_quotes=["hidratação"],
    )
    assert scope.grounded("Cancela a hidratação")
    assert scope.target(agenda["visits"]) is None
    assert scope.target(agenda["visits"][:1]) == agenda["visits"][0]
