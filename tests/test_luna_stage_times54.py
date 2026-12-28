"""A visit has ordered, named stage times. It is not a list of alternative arrivals."""

import pytest
from test_luna_check_status54 import Pending, ask
from test_luna_review52 import vote

from rj_studio_ai.livia_pg import slot_proof

STAGES = [
    dict(id="alpha", service="Luzes", at="14:00"),
    dict(id="beta", service="Corte feminino", at="17:30"),
]
QUESTION = (
    "Posso cancelar sua visita de 30/12, com luzes às 14h e corte às 17h30, "
    "sem remarcar por enquanto?"
)


def visit(stages=STAGES):
    return dict(day="2026-12-30", stages=stages, finish="18:30")


@pytest.mark.parametrize(
    "action,text,valid",
    [
        ("cancel", QUESTION, True),
        ("confirm", "Luzes 14:00, corte feminino 17:30. Confirma presença?", True),
        ("cancel", "Cancelo as luzes às 17h30 e o corte às 14h?", False),
        ("cancel", "Cancelo o corte às 14h e as luzes às 17h30?", False),
        ("cancel", "Cancelo as luzes às 14h e o corte às 17h45?", False),
        ("cancel", "Cancelo as luzes às 14h e o corte às 18h30?", False),
        ("cancel", "Cancelo às 14h ou às 17h30?", False),
        ("cancel", "Cancelo luzes e corte às 14h e às 17h30?", False),
        ("cancel", "Cancelo luzes às 14h e corte às 17h30 no dia 31?", False),
    ],
)
def test_status_stage_times_are_bound_before_carry(monkeypatch, action, text, valid):
    execute = Pending.execute

    def appointment(self, job, approved):
        check = execute(self, job, approved)
        check["options"][0].update(visit())
        return check

    monkeypatch.setattr(Pending, "execute", appointment)
    row, _, desk = ask(
        monkeypatch, action, text, ["pending"], vote("result", status_question="ask_" + action)
    )
    assert not row.get("receipt_reported")
    if valid:
        assert row["final"] == text and desk.shown == ["pending"]
    else:
        assert row["status"] == "review" and not row["final"] and not desk.shown


def test_detail_is_not_an_offer_of_multiple_arrivals():
    option = dict(visit(), action="book", id="x", arrival="14:00")
    data = dict(result=dict(kind="options", options=[option]))
    assert slot_proof.bind("Luzes às 14h e corte às 17h30.", ["x"], data)[1]
    assert slot_proof.bind("Às 14h ou às 17h30?", ["x"], data)[1]
    assert slot_proof.bind("[[etapas]]", ["x"], data) == (
        "Luzes às 14h e Corte feminino às 17h30",
        None,
    )


def test_uses_the_current_catalogue_and_all_stages_in_order():
    stages = [
        dict(service="Design de sobrancelha", at="08:10"),
        dict(service="Design de unhas", at="08:40"),
        dict(service="Finalização", at="09:30"),
    ]
    proof = visit(stages)
    valid = "08:10 Design de sobrancelha, 8h40 design de unhas e 9h30 finalização."
    assert slot_proof.confirmation_error(valid, proof) is None
    for wrong in (
        valid.replace("Design de sobrancelha", "Design"),
        valid.replace("design de unhas", "Design de sobrancelha"),
        valid.replace("8h40", "8h45"),
        valid.replace("8h40 design de unhas e ", ""),
        valid.replace(", 8h40", " ou 8h40"),
        valid + " E também às 10h.",
    ):
        assert slot_proof.confirmation_error(wrong, proof)


def test_unlabelled_proof_never_proves_distinct_named_stages():
    proof = visit([dict(at="14:00"), dict(at="17:30")])
    assert slot_proof.confirmation_error(QUESTION, proof)
    assert slot_proof.confirmation_error(QUESTION, dict(visit(), arrival="12:00"))
    assert slot_proof.confirmation_error("Cancelo a visita das 14h às 18h30?", proof) is None
