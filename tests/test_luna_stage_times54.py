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


EXPLANATION = (
    "As duas não começam juntas: as luzes começam às 14h e o corte fica em seguida, "
    "às 17h30. Posso reservar nessa sequência?"
)


def delivered():
    return dict(visit(), action="book", id="offered", arrival="14:00")


def test_delivered_choice_can_explain_the_order_without_another_search_or_receipt(monkeypatch):
    from test_luna_review52 import data, reading, run

    from rj_studio_ai.livia_pg import agenda52

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    carried = []

    class Delivered:
        current = True

        def run(self, method, *args):
            if method == agenda52.context:
                return dict(offers=[delivered()])
            assert method == agenda52.carry
            carried.extend(args[1])
            return True

    row, calls = run(
        reading(EXPLANATION, agenda=None, shown=["offered"]),
        vote("customer", "agenda", claims=[("appointment_slot", "agenda")]),
        tools=Delivered(),
        history=[],
        timestamps=[],
        message="Os dois serviços começam juntos?",
    )
    assert row["final"] == EXPLANATION and carried == ["offered"]
    assert list(calls) == ["generation", "audit"] and not row.get("receipt_reported")
    assert data(calls["audit"])["proposal"] == dict(message=EXPLANATION, shown=["offered"])


@pytest.mark.parametrize(
    "text",
    [
        "Luzes às 14h ou corte às 17h30?",
        "Luzes às 14h e corte às 17h45.",
        "Corte às 14h, luzes às 17h30.",
        "Corte às 17h30, luzes às 14h.",
        "Luzes às 14h e corte às 17h30 no dia 31.",
        "Às 14h ou 17h30?",
        "Luzes às 14h e corte às 18h30.",
    ],
)
def test_followup_cannot_reinterpret_stage_starts(text):
    context = dict(agenda=dict(offers=[delivered()]), reading=dict(agenda=None))
    assert slot_proof.bind(text, ["offered"], context)[1]


def test_followup_is_bound_to_one_delivered_choice_and_unchanged_scope():
    option = delivered()
    other = dict(option, id="other")
    context = dict(agenda=dict(offers=[option, other]))
    for invalid in (["unknown"], ["offered", "offered"], ["offered", "other"]):
        assert slot_proof.bind(EXPLANATION, invalid, context)[1]
    for extra in (
        dict(reading=dict(groups=[["alpha"]])),
        dict(reading=dict(agenda=dict(op="slots", services=["alpha"]))),
        dict(result=dict(kind="options", options=[option])),
        dict(result=dict(kind="need_name", options=[option])),
        dict(agenda=dict(offers=[dict(option, arrival="14:30")])),
    ):
        assert slot_proof.bind(EXPLANATION, ["offered"], context | extra)[1]


@pytest.mark.parametrize("fresh", [True, False])
@pytest.mark.parametrize("label", ["Corte masculino", "Corte feminino com escova"])
def test_a_service_cannot_be_extended_using_the_same_prefix(fresh, label):
    option = delivered()
    data = (
        dict(
            result=dict(kind="options", options=[option]),
            reading=dict(agenda=dict(op="slots", services=["alpha", "beta"])),
        )
        if fresh
        else dict(agenda=dict(offers=[option]))
    )
    text = f"Luzes às 14h e {label} às 17h30. Posso reservar?"
    assert slot_proof.confirmation_error(text, option)
    assert slot_proof.bind(text, ["offered"], data)[1]


def test_full_search_one_visit_may_announce_the_ordered_schedule():
    option = delivered()
    data = dict(
        result=dict(kind="options", options=[option]),
        reading=dict(agenda=dict(op="slots", services=["alpha", "beta"])),
    )
    for msg in [
        "Tenho luzes às 14h e corte feminino às 17h30. Quer reservar?",
        "Consigo as luzes às 14h e o corte em seguida, às 17h30, no dia 30/12. Quer reservar?",
        "Luzes às 14h e corte feminino na sequência, às 17h30.",
        "Luzes às 14h e o corte logo depois às 17h30.",
        "No dia 30/12, luzes às 14h e corte às 17h30. Posso agendar?",
        "14h luzes, 17h30 corte feminino.",
    ]:
        assert slot_proof.bind(msg, ["offered"], data) == (msg, None)
    for msg in [
        "Luzes às 14h e corte feminino às 17h45.",
        "Luzes às 14h e corte em seguida, às 17h45.",
        "Luzes às 14h e corte em camadas às 17h30.",
        "Luzes às 14h e corte em seguida com escova às 17h30.",
        "Luzes às 14h ou corte em seguida às 17h30.",
        "Corte às 14h e luzes em seguida às 17h30.",
        "Luzes às 14h ou corte às 17h30?",
        "Tenho às 14h e às 17h30.",
        "Corte às 14h e luzes às 17h30.",
    ]:
        assert slot_proof.bind(msg, ["offered"], data)[1]
    for services in (["beta"], ["beta", "alpha"], [], ["alpha", "beta", "other"]):
        partial = data | dict(reading=dict(agenda=dict(op="slots", services=services)))
        assert slot_proof.bind("Luzes às 14h e corte às 17h30.", ["offered"], partial)[1]


def test_trailing_placeholder_does_not_repeat_a_verified_arrival():
    option = delivered()
    data = dict(
        result=dict(kind="options", options=[option]),
        reading=dict(agenda=dict(op="slots", services=["alpha", "beta"])),
    )
    for message in (
        "Tenho esse encaixe no dia 30/12, começando às 14h. Quer que eu reserve?",
        "As luzes começam às 14h e o corte às 17h30, na mesma visita. Quer reservar assim?",
    ):
        assert slot_proof.bind(message + " [[vaga]]", ["offered"], data) == (message, None)
    for wrong in (
        "Às 15h. [[vaga]]",
        "Às 14h ou [[vaga]]",
        "Às 14h. [[vaga]] [[vaga]]",
        "Às 14h. [[etapas]]",
        "Corte às 14h e luzes às 17h30. [[vaga]]",
        "Luzes às 14h e corte às 17h45. [[vaga]]",
        "No dia 31/12 às 14h. [[vaga]]",
    ):
        assert slot_proof.bind(wrong, ["offered"], data)[1]


@pytest.mark.parametrize(
    "text",
    [
        "Às 14h começam as luzes; o corte fica às 17h30. Posso reservar nesse formato?",
        "14h luzes. Corte feminino às 17h30.",
        "Às 14h começam as luzes, e o corte começa às 17h30.",
        "30/12, às 14h começam as luzes\nO corte será às 17h30.",
    ],
)
def test_mixed_clock_positions_require_distinct_clauses(text):
    context = dict(agenda=dict(offers=[delivered()]), reading=dict(agenda=None))
    assert slot_proof.bind(text, ["offered"], context) == (text, None)
    assert slot_proof.confirmation_error(text, delivered()) is None


@pytest.mark.parametrize(
    "text",
    [
        "Às 14h começam as luzes e o corte fica às 17h30.",
        "Às 14h começam as luzes; ou o corte fica às 17h30?",
        "Duas opções: às 14h começam as luzes; o corte fica às 17h30.",
        "Às 14h começam as luzes; o corte fica às 17h30. Qual das alternativas?",
        "Às 14h começam as luzes; o corte fica às 17h45.",
        "Às 17h30 começam as luzes; o corte fica às 14h.",
        "Às 14h começa o corte; as luzes ficam às 17h30.",
        "Às 14h começam as luzes; o corte masculino fica às 17h30.",
        "Às 14h começam as luzes; o corte feminino com escova fica às 17h30.",
        "Às 14h começam as luzes com escova; o corte fica às 17h30.",
        "Às 14h começam as luzes; a escova fica às 17h30.",
        "Às 14h começam as luzes; o corte fica às 17h30 do dia 31.",
        "Às 14h começam as luzes; o corte fica às 17h30 em 31/12.",
    ],
)
def test_mixed_clock_positions_cannot_supply_a_different_offer(text):
    context = dict(agenda=dict(offers=[delivered()]), reading=dict(agenda=None))
    assert slot_proof.bind(text, ["offered"], context)[1]
    assert slot_proof.confirmation_error(text, delivered())
