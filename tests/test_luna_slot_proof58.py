"""Outbound calendar literals must refer to the same dated visit and stage."""

import pytest

from rj_studio_ai.livia_pg import slot_proof

FIRST = dict(
    id="one",
    day="2026-12-30",
    stages=[
        dict(id="color", service="Coloração", at="14:00"),
        dict(id="design", service="Design", at="17:30", professional="Joana Lima"),
    ],
    action="book",
    arrival="14:00",
    finish="18:30",
)
SECOND = dict(day="2026-12-31", stages=[dict(id="trim", service="Corte", at="10:00")])


def report(text, visits):
    result = dict(kind="list", visits=visits)
    return slot_proof.report_error(text, {}, dict(result=result, proposal=dict(shown=[])))


@pytest.mark.parametrize(
    "text, valid",
    [
        ("Dia 30/12 às 14h e dia 31/12 às 10h.", True),
        ("Dia 31/12 às 10h e 30/12 às 14h.", True),
        ("Às 10h do dia 31 e às 14h do dia 30.", True),
        ("Quarta às 14h, quinta às 10h.", True),
        ("Às 10h e às 14h.", True),
        ("Dia 31/12 às 10h.", True),
        ("Tem visita em 30/12 e em 31/12.", True),
        ("Dia 30/12 às 10h e dia 31/12 às 14h.", False),
        ("Às 10h do dia 30 e às 14h do dia 31.", False),
        ("Quinta às 14h, quarta às 10h.", False),
        ("Dia 29/12 às 14h.", False),
        ("Tem visita em 29/12.", False),
        ("Tem visita no dia 30/11.", False),
        ("31/12 às 10h e 31/12 às 10h.", False),
        ("Tem visita às 15h5.", False),
    ],
)
def test_visits_are_not_a_bag_of_hours(text, valid):
    assert (report(text, [FIRST, SECOND]) is None) is valid


def test_same_arrival_on_different_dates_can_only_be_used_once_per_visit():
    other = dict(FIRST, day="2026-12-31")
    assert report("Às 14h e no dia 30 às 14h.", [FIRST, other]) is None
    assert report("Dia 30 às 14h e no dia 30 às 14h.", [FIRST, other])


@pytest.mark.parametrize(
    "text, valid",
    [
        ("Remarquei de 30/12 às 14h para 31/12 às 10h.", True),
        ("Mudei das 14h do dia 30 para as 10h do dia 31.", True),
        ("Mudei das 14h para as 10h.", True),
        ("Ficou para 31/12 às 10h.", True),
        ("Remarquei de 31/12 às 14h para 31/12 às 10h.", False),
        ("Mudei das 14h do dia 30 para as 10h do dia 30.", False),
        ("Remarquei de 30/12 às 15h para 31/12 às 10h.", False),
        ("Mudei das 14h para as 15h5.", False),
    ],
)
def test_transfer_uses_both_dates_including_recovered_receipt(text, valid):
    option = dict(SECOND, action="reschedule")
    result = dict(replaced_slot=dict(day=FIRST["day"], start=FIRST["arrival"]))
    assert (slot_proof.confirmation_error(text, option, result) is None) is valid
    slot = dict(day=SECOND["day"], stages=[dict(at="10h00")])
    last = dict(result, completed="reschedule", slot=slot)
    data = dict(proposal=dict(shown=[]), agenda=dict(last_operation=last))
    vote = dict(booking_claim="reschedule")
    assert (slot_proof.report_error(text, vote, data) is None) is valid


@pytest.mark.parametrize(
    "text, valid",
    [
        ("Reservei o design às 14h.", False),
        ("Design às 14h e coloração depois.", False),
        ("Às 14h começa o design.", False),
        ("Reservei a coloração às 14h.", True),
        ("Reservei coloração e design às 14h.", True),
        ("Sua visita começa às 14h.", True),
        ("Chegue às 14h. O design vem depois.", True),
        ("Reservei às 15h5.", False),
        ("Reservei às 14h e às 15h5.", False),
        ("Reservei às 14h0.", False),
        ("Às 14h começa a coloração. O design fica às 17h30 com escova.", False),
        ("Coloração às 14h e design e escova às 17h30.", False),
        ("Coloração às 14h e design e a escova às 17h30.", False),
        ("Às 14h coloração e às 17h30 design.", True),
        ("Coloração às 14h e design às 17h30 com a Joana.", True),
        ("Às 14h começa a coloração. O design fica às 17h30 com Joana Lima.", True),
        ("Coloração às 14h e design às 17h30. Posso reservar?", True),
    ],
)
def test_offer_and_confirmation_share_stage_checks(text, valid):
    context = dict(agenda=dict(offers=[FIRST]))
    authored, error = slot_proof.bind(text, ["one"], context)
    assert authored == text
    assert (error is None) is valid
    assert (slot_proof.confirmation_error(text, FIRST) is None) is valid


def test_inserting_arrival_cannot_assign_it_to_the_second_stage():
    ctx = dict(agenda=dict(offers=[FIRST]))
    assert slot_proof.bind("Tenho design às [[vaga]].", ["one"], ctx)[1]
    assert slot_proof.bind("Os dois às [[vaga]].", ["one"], ctx) == ("Os dois às 14h.", None)


@pytest.mark.parametrize(
    "services,text,valid",
    [
        (
            ["Pedicure", "Manicure", "Corte feminino"],
            "Inês, te espero amanhã às 10h pra fazer pé, mão e corte!",
            True,
        ),
        (["Pedicure", "Corte feminino"], "Reservei pé e corte às 10h.", True),
        (["Pedicure", "Corte feminino"], "Às 10h fazemos o pé e o corte.", True),
        (["Pedicure", "Corte feminino"], "Às 10h fazemos o corte e o pé.", True),
        (["Coloração", "Design de sobrancelhas"], "Cor + design às 10h.", True),
        (["Coloração", "Design de sobrancelhas"], "Reservei o design às 10h.", False),
        (["Coloração", "Design de sobrancelhas"], "Reservei o design e te espero às 10h.", False),
        (["Coloração", "Design de sobrancelhas"], "Cheguei e o design começa às 10h.", False),
        (["Pedicure", "Corte feminino"], "Inês, corte às 10h.", False),
        (["Pedicure", "Corte feminino"], "Às 10h começa o corte.", False),
        (["Pedicure", "Corte feminino"], "Corte às 10h e pé depois.", False),
        (["Pedicure", "Manicure", "Corte feminino"], "Às 10h, o corte feminino.", False),
    ],
)
def test_visit_arrival_can_name_the_group_with_familiar_short_names(services, text, valid):
    stages = [
        dict(id=str(i), service=service, at=f"{10 + i}:00") for i, service in enumerate(services)
    ]
    option = dict(FIRST, arrival="10:00", stages=stages)
    context = dict(agenda=dict(offers=[option]))
    authored, error = slot_proof.bind(text, ["one"], context)
    assert authored == text
    assert (error is None) is valid
    assert (slot_proof.confirmation_error(text, option) is None) is valid
