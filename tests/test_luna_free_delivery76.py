"""Test only authorization and integrity. Both text drafts are opaque."""

import json
from types import SimpleNamespace

import pytest
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_identity54 import action
from test_luna_review52 import answer, data, run, vote
from test_luna_two_visits67 import ACCEPT, Desk

from rj_studio_ai.livia_pg import free_facts, free_reply
from rj_studio_ai.livia_pg.agenda_delivery import PreparedVisit

protocol = free_protocol


def test_first_review_is_not_the_transcript():
    row, calls = run(PLAN, vote("customer"), repair=answer("   É isso\n   "), again=OK)
    frame = data(calls["reaudit"])
    assert list(frame)[-1] == "proposal"
    assert frame["dialogue"]["customer"]
    assert frame["dialogue"]["history"]
    assert frame["proposal"]["message"] == row["final"] == "   É isso\n   "
    assert len(calls["reaudit"]["input"]) == 1


def test_amounts_and_weekday_attached_to_the_option():
    slot = dict(day="2027-01-06", arrival="14:00", total_cents=47500, stages=[dict(cents=38000)])
    result = free_facts.annotate(dict(options=[slot]))
    option = result["options"][0]
    assert option["total_brl"] == "R$ 475,00"
    assert option["stages"][0]["brl"] == "R$ 380,00"
    assert option["weekday_name"].startswith("quarta")
    assert "total_brl" not in slot


def test_read_only_explanation_never_executes_an_action():
    desk = Desk()
    row, calls = run(
        PLAN | dict(agenda=action()),
        vote("customer", "agenda", action_allowed="only_consult", can_answer_without_action=True),
        tools=desk,
        message=ACCEPT,
        repair=answer("Quer comparar?"),
        again=OK,
    )
    assert row["final"] == "Quer comparar?", row
    assert row["effects_denied"] and not desk.calls
    assert data(calls["correction"])["operation_now"] is None
    assert "action_allowed" in calls["audit"]["text"]["format"]["schema"]["required"]


@pytest.mark.parametrize("action_allowed", [None, "reschedule", "unclear", "only_consult"])
def test_missing_or_inconsistent_authority_denies_write(action_allowed):
    raw = json.dumps(vote("customer", action_allowed=action_allowed))
    checked = free_reply.decision(
        raw, {}, SimpleNamespace(op="book"), message=ACCEPT, required=True
    )
    assert json.loads(checked)["authorized"] is False


@pytest.mark.parametrize("ok", [True, False])
def test_only_reviewer_can_request_one_new_unmodified_draft(ok):
    veto = OK | dict(approved=False, issue="Erro factual.", retry=True)
    output = iter([answer("Um"), veto, answer(" Dois \n "), OK if ok else veto])
    wires = []

    def invoke(stage, wire):
        wires.append((stage, wire))
        return json.dumps(next(output))

    row = dict(evidence=dict(agenda_proof=None))
    value = free_reply.compose(
        invoke, row, {}, [dict(role="user", content="Olá")], {}, None, lambda: True
    )
    assert [stage for stage, _ in wires] == ["correction", "reaudit"] * 2
    assert row["first_review"]["issue"] == "Erro factual."
    assert row["original"] == "Um"
    assert row["correction"] == " Dois \n "
    assert data(wires[3][1]) == dict(data(wires[0][1]), proposal=answer(" Dois \n "))
    if ok:
        assert value[0].message == row["correction"]
    else:
        assert value is None


def test_prepared_receipt_matches_only_the_same_visit():
    proof = dict(kind="receipt", completed="book", saved=dict(id="preview", version=1), day="d")
    draft = PreparedVisit(None, proof)
    actual = dict(proof, saved=dict(id="new", version=1))
    assert draft.matches(actual)
    assert not draft.matches(dict(actual, day="changed"))
    assert not draft.matches(dict(actual, saved=dict(id="new", version=2)))
    assert not draft.matches(dict(kind="unavailable"))
    assert proof["saved"]["id"] == "preview"
    cancel = PreparedVisit(None, dict(proof, completed="cancel"))
    assert not cancel.matches(dict(actual, completed="cancel"))


@pytest.mark.parametrize(
    "change",
    [
        dict(offer=None),
        dict(consent=None),
        dict(consent="customer"),
        dict(consent="outra"),
        dict(condition="if"),
        dict(subject="other"),
        {},
    ],
)
def test_operation_selector_does_not_supply_authority(change):
    job = SimpleNamespace(
        **(dict(op="book", offer="id", consent=ACCEPT, subject="self", condition=None) | change)
    )
    raw = json.dumps(vote("customer", action_allowed="book"))
    checked = free_reply.decision(raw, {}, job, message=ACCEPT, required=True)
    assert json.loads(checked)["authorized"] is (not change)


def test_second_luna_checks_authority_after_the_message_reference_is_bound():
    desk = Desk()
    row, _ = run(
        PLAN | dict(agenda=action()),
        vote("customer", "agenda", action_allowed="book", can_answer_without_action=False),
        tools=desk,
        message=ACCEPT,
        repair=answer("Tudo certo!"),
        again=OK | dict(reported="book"),
    )
    assert desk.calls == [("book", True)], row
    assert row["final"] == "Tudo certo!"
    assert row["audit"]["authorized"]
