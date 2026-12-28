"""A routine desk question is not a technical decision or a grant to call a client."""

import os

import pytest
from test_luna_review52 import answer, data, reading, run, vote
from test_pg_pilot import salon as isolated

from rj_studio_ai.livia_pg import crm52, dialogue, team_review

salon = isolated
TEXT = "Pode consultar a recepção por aqui sobre o estacionamento? Não quero telefonema."
NOTE = "Checar se há estacionamento. Somente por mensagem."
REPLY = "Deixei a dúvida sobre estacionamento com a recepção, com sua preferência por mensagem."
ASK = dict(
    kind="consultation",
    subject="self",
    service=None,
    when=None,
    condition=None,
    field=None,
    value=NOTE,
)
APPROVED = vote(
    "consultation",
    "customer",
    claims=[("operation", "consultation")],
    consultation_authorized="asked_to_submit",
)


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def test_general_question_does_not_mint_an_unpublished_service():
    row, calls = run(reading(REPLY, intake=None, events=[ASK]), APPROVED, intake=True, message=TEXT)
    assert row["final"] == REPLY
    assert row["consultation"] == {"service": None, "question": NOTE}
    assert not row.get("callback_plan")
    proof = data(calls["audit"])
    assert proof["consultation"]["destination"] == "reception_queue"
    assert proof["before_send"]["effects"] == ["consultation"]
    assert not proof["consultation"]["receipt_by_staff"]


@pytest.mark.parametrize("case", ["general_question", "unclear", None])
def test_desk_needs_independent_permission(case):
    row, calls = run(
        reading(REPLY, intake=None, events=[ASK]),
        vote("customer", consultation_authorized=case),
        intake=True,
        message="Vocês têm estacionamento?",
        repair=answer("Posso perguntar à recepção?"),
        again=vote("customer"),
    )
    assert row["effects_denied"] and not row.get("consultation") and row["final"]
    assert not data(calls["reaudit"]).get("consultation")


@pytest.mark.parametrize(
    "value", ["nome@example.test", "Telefone 21999990000", "Há uma condição de saúde"]
)
def test_private_data_does_not_reach_reception_task(value):
    item = crm52.Event(**dict(ASK, quote=TEXT, value=value))
    context = dict(capabilities={"can_ask_reception": True})
    restricted = item.model_copy(update={"kind": "refuse", "value": None})
    task = team_review.scope([item, restricted], context)
    assert value not in task["question"] and "restrições de contato" in task["question"]
    with pytest.raises(ValueError, match="decision_scope"):
        team_review.scope([item], {})
    with pytest.raises(ValueError, match="decision_scope"):
        team_review.scope([item, restricted.model_copy(update={"kind": "callback"})], context)


@pytest.mark.parametrize("changed", ["notice", "operation", "whole", "none"])
def test_a_partial_receipt_does_not_prove_the_whole_visit_was_cancelled(changed):
    data = dict(
        result={"kind": "receipt", "completed": "cancel", "removed_stage": {"id": "item"}},
        proposal=answer("Alterei a visita."),
    )
    proof = vote(
        "result", claims=[("operation", "result")], booking_claim="cancel", partial_notice=True
    )
    assert not dialogue.operational_error(proof, data)
    if changed == "notice":
        proof["partial_notice"] = False
    elif changed == "operation":
        proof["claims"] = []
    elif changed == "whole":
        proof["claims"].append(dict(category="no_booking", references=["result"]))
    else:
        proof["booking_claim"] = None
    assert dialogue.operational_error(proof, data)


@pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated database and signed channel",
)
@pytest.mark.parametrize("salon", ["owner"], indirect=True)
@pytest.mark.parametrize("held", [True, False])
def test_desk_receipt_bound_to_one_inbound(salon, tmp_path, monkeypatch, held):
    from test_luna_owner54 import setup
    from test_pg_pilot import A, drain, post

    lab = setup(salon, tmp_path, monkeypatch)
    plan = reading(REPLY, agenda=None, events=[ASK])
    lab.answers.append(("reading52", plan))
    if held:
        veto = vote(
            "customer",
            "consultation",
            issue="A fala promete retorno.",
            consultation_authorized=True,
        )
        lab.answers.extend([("audit52", veto), ("answer52", answer(REPLY)), ("audit52", veto)])
    else:
        lab.answers.append(("audit52", APPROVED))
    for _ in range(2):
        assert post(lab, A, "parking", TEXT) == 204
        drain(lab, 1)
    assert not lab.answers
    with lab.state.store._connect() as db:
        (task,) = db.execute("SELECT body FROM care_tasks WHERE source LIKE 'desk:%'").fetchone()
        assert task["action"] == NOTE and task["kind"] == "manual" and task["status"] == "open"
        assert task["version"] == 1 and task["owner"]
        assert not db.execute("SELECT * FROM agenda_records WHERE kind='visits'").fetchall()
    assert len(lab.sent) == (0 if held else 1)
