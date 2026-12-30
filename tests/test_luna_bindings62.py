"""Calendar assertions stay bound across punctuation, owners and multiple days."""

import pytest

from rj_studio_ai.livia_pg import slot_proof as proof

V1 = dict(
    id="v1",
    day="2027-02-10",
    stages=[dict(id="a", service="Penteado", professional="Vera", at="08:30")],
    finish="09:30",
)
V2 = dict(
    id="v2",
    day="2027-02-11",
    stages=[dict(id="b", service="Tonalização", professional="Iara", at="15:00")],
    finish="16:30",
)
OPT = dict(V2, id="x", action="book", arrival="15:00")
MOVE = dict(
    OPT, action="reschedule", visit="v1", stages=[dict(V1["stages"][0], at="15:00")], finish="16:00"
)
VOTE = dict(
    claims=[dict(category="appointment_slot", references=["result"])],
    references=["result", "agenda"],
)


@pytest.mark.parametrize("date", ["11/02", "11/02/27", "11/02/2027"])
def test_date_does_not_consume_the_next_time(date):
    line = f"Na quinta, {date}: 15h."
    assert proof.review_clocks(line) == ["15:00"]
    assert proof.bind(line, ["x"], dict(result=dict(kind="options", options=[OPT]))) == (line, None)


def test_each_professional_is_checked_against_the_stage():
    both = dict(V1, stages=V1["stages"] + [V2["stages"][0]], finish="16:30")
    line = "Penteado com a Vera às 8h30 e Tonalização com a Iara às 15h."
    assert proof.confirmation_error(line, both) is None
    for changed in (
        line.replace("Iara", "Vera"),
        line.replace("Vera", "Iara"),
        line.replace("15h", "14h"),
    ):
        assert proof.confirmation_error(changed, both)


@pytest.mark.parametrize("source", ["h1", "h2", "customer", None])
def test_deadlines_quoted_from_a_previous_message_need_the_actual_user_source(source):
    data = dict(
        result=dict(kind="options", options=[OPT]),
        h1=dict(role="user", content="Preciso sair antes das 16h50."),
        h2=dict(role="assistant", content="16h50."),
        customer="E se eu fizer só a cor?",
    )
    text = "Pode vir às 15h, termina às 16h30. Dá tempo antes das 16h50."
    line, problem = proof.bind(text, ["x"], data)
    assert problem
    evidence = dict(data, proposal=dict(shown=["x"], message=line))
    vote = dict(VOTE, clock_roles=["arrival", "departure", "limit"], references=["result", source])
    assert (proof.review_offer(problem, vote, evidence) is None) == (source == "h1")
    for other in ("16h10", "17h10"):
        bad = text.replace("16h50", other)
        line, issue = proof.bind(bad, ["x"], data)
        assert issue and proof.review_offer(
            issue, vote, dict(evidence, proposal=dict(shown=["x"], message=line))
        )


def test_old_day_with_existing_arrival_and_destination_can_both_be_visible():
    text = "Já está marcado dia 10 às 8h30. Dá pra mudar pro dia 11 às 15h."
    data = dict(agenda=dict(visits=[V1]), result=dict(kind="options", options=[MOVE]))
    vote = dict(VOTE, clock_roles=["previous", "arrival"], date_roles=["current", "destination"])
    message, problem = proof.bind(text, ["x"], data)
    evidence = dict(data, proposal=dict(shown=["x"], message=message))
    assert problem and not proof.review_offer(problem, vote, evidence)
    for override in (
        dict(date_roles=["destination", "current"]),
        dict(clock_roles=["arrival", "arrival"]),
        dict(references=["result"]),
    ):
        assert proof.review_offer(problem, dict(vote, **override), evidence)


@pytest.mark.parametrize(
    "a,b,ok",
    [
        ("[[inicio:2]]", "[[inicio:1]]", True),
        ("[[inicio]]", "[[inicio]]", True),
        ("[[inicio:1]]", "[[inicio:2]]", False),
        ("[[inicio:2]]", "[[inicio:2]]", False),
        ("[[inicio:3]]", "[[inicio:1]]", False),
    ],
)
def test_list_in_any_order_with_a_separate_binding_per_day(a, b, ok):
    line = f"11/02 às {a}.\n10/02 às {b}."
    data = dict(result=dict(kind="list", visits=[V1, V2]), proposal=dict(shown=[]), authored=line)
    vote = dict(claims=[dict(category="visit_status", references=["result"])])
    text, error = proof.bind(line, [], data)
    assert (error is None) == ok
    if ok:
        assert text == "11/02 às 15h.\n10/02 às 8h30."
        assert proof.report_error(text, vote, data) is None
        assert proof.report_error(text.replace("15h", "17h"), vote, data)


def test_current_stages_and_one_proposed_arrival_need_both_dates_and_proof():
    old = dict(V1, stages=V1["stages"] + [dict(V2["stages"][0], at="09:30")])
    move = dict(MOVE, stages=MOVE["stages"] + [dict(V2["stages"][0], at="16:00")])
    data = dict(agenda=dict(visits=[old]), result=dict(kind="options", options=[move]))
    text = "Dia 10 tem penteado às 8h30 e tonalização às 9h30. Posso mudar pro dia 11 às 15h."
    vote = dict(
        VOTE, clock_roles=["previous", "previous", "arrival"], date_roles=["current", "destination"]
    )

    def accepted(line, ballot):
        shown, error = proof.bind(line, ["x"], data)
        evidence = dict(data, proposal=dict(shown=["x"], message=shown))
        return proof.review_offer(error, ballot, evidence) is None

    assert accepted(text, vote)
    assert not accepted(text.replace("9h30", "9h45"), vote)
    assert not accepted(text, dict(vote, references=["result"]))
    assert not accepted(text, dict(vote, clock_roles=["previous", "arrival", "arrival"]))


def test_calculating_another_service_does_not_expand_a_specific_offer():
    data = dict(
        result=dict(kind="options", options=[OPT]),
        reading=dict(groups=[["a"], ["b"]], agenda=dict(op="slots", services=["b"])),
        prices=[dict(parts=[dict(service="service:" + s)]) for s in ("a", "b")],
    )
    text = "Tonalização fica R$ 90. Tenho quinta às 15h."
    line, error = proof.bind(text, ["x"], data)
    assert not error
    claims = [*VOTE["claims"], dict(category="price", references=["prices"])]
    vote = dict(VOTE, claims=claims, quoted=[1])
    evidence = dict(data, proposal=dict(shown=["x"], message=line))
    assert not proof.review_offer(error, vote, evidence)
    for change in (dict(quoted=[0]), dict(quoted=[0, 1]), dict(claims=VOTE["claims"])):
        assert proof.review_offer(error, dict(vote, **change), evidence)
    for change in (
        dict(prices=data["prices"][::-1]),
        dict(prices=[]),
        dict(reading=dict(data["reading"], agenda=None)),
    ):
        assert proof.bind(text, ["x"], dict(data, **change))[1]


def test_empty_schedule_requires_an_actual_search_and_a_negative_statement():
    from rj_studio_ai.livia_pg.dialogue import operational_error

    data = dict(
        result=dict(kind="list", visits=[]),
        proposal=dict(shown=[], message="Não encontrei nenhuma visita."),
    )
    vote = dict(claims=[dict(category="visit_status", references=["result"])], empty_schedule=True)
    assert not operational_error(vote, data)
    assert operational_error(dict(vote, empty_schedule=False), data)
    assert operational_error(vote, dict(data, result=dict(kind="list")))
    assert operational_error(vote, dict(data, proposal=dict(shown=[], message="Você tem às 10h.")))
    assert operational_error(dict(vote, booking_claim="book"), data)


def test_deadline_and_repeated_arrival_never_create_a_second_opening():
    data = dict(result=dict(kind="options", options=[OPT]), customer="Tenho até 17h.")
    text = "Às 15h dá tempo antes das 17h. Posso reservar às 15h?"
    line, error = proof.bind(text, ["x"], data)
    evidence = dict(data, proposal=dict(shown=["x"], message=line))
    vote = dict(
        VOTE, clock_roles=["arrival", "limit", "arrival"], references=["result", "customer"]
    )
    assert error and not proof.review_offer(error, vote, evidence)
    assert proof.review_offer(
        error, dict(vote, clock_roles=["arrival", "departure", "arrival"]), evidence
    )
    assert proof.review_offer(error, vote, dict(evidence, customer="Quero de tarde."))


def test_report_may_give_each_stage_of_one_visit_and_the_arrival_of_another():
    first = dict(V1, stages=V1["stages"] + [dict(V2["stages"][0], at="09:30")])
    line = "Dia 10, penteado às 8h30 e tonalização às 9h30. Dia 11, tonalização às 15h."
    data = dict(result=dict(kind="list", visits=[V2, first]), proposal=dict(shown=[]))
    vote = dict(claims=[dict(category="visit_status", references=["result"])])
    assert proof.report_error(line, vote, data) is None
    for wrong in (
        line.replace("9h30", "9h15"),
        line.replace("Dia 10", "Dia 11"),
        line.replace("tonalização", "penteado"),
        line.replace(" e ", " ou "),
    ):
        assert proof.report_error(wrong, vote, data)


def test_both_sides_of_a_transfer_can_include_their_itineraries():
    old = dict(V1, stages=V1["stages"] + [dict(V2["stages"][0], at="09:30")])
    move = dict(MOVE, stages=MOVE["stages"] + [dict(V2["stages"][0], at="16:00")])
    line = (
        "Dia 10, penteado às 8h30 e tonalização às 9h30. "
        "Dia 11, penteado às 15h e tonalização às 16h."
    )
    data = dict(agenda=dict(visits=[old]), result=dict(kind="options", options=[move]))
    roles = ["previous", "previous", "arrival", "arrival"]
    vote = dict(VOTE, clock_roles=roles, date_roles=["current", "destination"])

    def accepted(text, ballot):
        msg, issue = proof.bind(text, ["x"], data)
        return (
            proof.review_offer(issue, ballot, dict(data, proposal=dict(shown=["x"], message=msg)))
            is None
        )

    assert accepted(line, vote)
    assert not accepted(line, dict(vote, clock_roles=roles[::-1]))
    assert not accepted(line, dict(vote, references=["result"]))
    for wrong in (
        line.replace("16h", "16h05"),
        line.replace("9h30", "16h"),
        line.replace("tonalização", "penteado"),
        line.replace(" e ", " ou "),
    ):
        assert not accepted(wrong, vote)


def test_a_second_draft_supplies_its_own_words_around_each_start():
    from rj_studio_ai.livia_pg.dialogue import SlotText

    option = dict(OPT, stages=OPT["stages"] + [dict(V1["stages"][0], at="16:30")], finish="17:30")
    data = dict(
        result=dict(kind="options", options=[option]),
        reading=dict(agenda=dict(op="slots", services=["b", "a"])),
    )
    parts = dict(
        before="Na quinta a tonalização começa às",
        detail=[" e o penteado às "],
        after=". Te atende?",
    )
    text = SlotText(**parts).phrase(["x"], data)
    assert text == "Na quinta a tonalização começa às 15h e o penteado às 16h30. Te atende?"
    _, error = proof.bind("Às 14h.", ["x"], data)
    assert proof.alternative(text, ["x"], data, error) == text
    for invalid in (
        dict(detail=[]),
        dict(detail=[" ou o penteado às"]),
        dict(detail=[" e o penteado às 14h e às"]),
        dict(detail=[" e penteado às", "e às"]),
        dict(after="[[vaga]]"),
        dict(after="30 minutos"),
        dict(before="Penteado às"),
    ):
        assert not SlotText(**(parts | invalid)).phrase(["x"], data)
    assert not SlotText(**parts).phrase(["x", "x"], data)
    assert not SlotText(**parts).phrase(["x"], dict(agenda=dict(offers=[option])))


def test_new_offers_let_the_author_choose_the_words_around_numeric_insertions():
    from rj_studio_ai.livia_pg import dialogue

    wire = dialogue.wire(
        "answer52", dialogue.SlotAnswer, "", dict(result=dict(kind="options", options=[OPT]))
    )
    fields = wire["text"]["format"]["schema"]["$defs"]["SlotText"]["properties"]
    enum, gaps = fields["detail"]["anyOf"]
    assert enum["enum"] == ["arrivals"]
    assert gaps["type"] == "array" and gaps["items"]["type"] == "string" and gaps["minItems"] == 1
