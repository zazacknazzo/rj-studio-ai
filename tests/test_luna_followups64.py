"""Let the reviewer read a follow-up, and prove its dates against live data."""

import json

import pytest
from test_luna_bindings62 import OPT, V1, V2

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def fields(data):
    audit = dialogue.wire("audit52", dialogue.Verdict, "", data)
    return audit["text"]["format"]["schema"]["properties"]


def offer(text, **kwargs):
    return dict(
        agenda=dict(offers=[OPT], last_shown=["x"], **kwargs),
        reading=dict(groups=[["b"]], agenda=None),
        proposal=dict(shown=["x"], message=text),
    )


FINISH = dict(
    clock_roles=["departure"],
    finish_requested=True,
    claims=[dict(category="appointment_slot", references=["agenda"])],
)


def test_previous_choice_can_answer_a_question_without_another_search():
    text = "Você termina às 16h30."
    data = offer(text)
    assert "finish_requested" in fields(data)
    visible, problem = proof.bind(text, ["x"], data)
    assert visible == text and problem
    assert not proof.review_offer(problem, FINISH, data)
    assert not dialogue.operational_error(FINISH, data)
    for bad in (
        dict(finish_requested=False),
        dict(claims=[]),
        dict(clock_roles=["arrival"]),
        dict(clock_roles=["duration"]),
        dict(clock_roles=["departure", "departure"]),
    ):
        assert proof.review_offer(problem, dict(FINISH, **bad), data)
    assert proof.review_offer(None, dict(FINISH, finish_requested=False), data)
    data["agenda"]["last_shown"].append("y")
    assert "finish_requested" not in fields(data)
    assert proof.review_offer(problem, FINISH, data)


@pytest.mark.parametrize(
    "text",
    [
        "Até 16h.",
        "Dia 10 às 16h30.",
        "Termina às 16h30 ou às 16h35.",
        "Termina às 16h30, antes das 16h30.",
        "Termina às 16h30 ou na sexta.",
    ],
)
def test_finish_review_does_not_certify_unrelated_facts(text):
    data = offer(text)
    _, error = proof.bind(text, ["x"], data)
    assert error and proof.review_offer(error, FINISH, data)


def move(text):
    last = dict(
        completed="reschedule",
        status="confirmed",
        finish="16:30",
        slot=dict(day=V2["day"], stages=[dict(at="15h00", professional="Iara")]),
        replaced_slot=dict(day=V1["day"], start="08:30", finish="09:30"),
    )
    return dict(
        agenda=dict(last_operation=last),
        result=dict(kind="list", visits=[dict(V2, status="confirmed")]),
        proposal=dict(shown=[], message=text),
    )


MOVED = dict(
    date_roles=["current", "destination"],
    clock_roles=["arrival"],
    claims=[
        dict(category="operation", references=["agenda"]),
        dict(category="visit_status", references=["result"]),
    ],
)
TEXT = "A do dia 10 foi substituída. Agora é dia 11 às 15h."


@pytest.mark.parametrize("claim", [None, "reschedule"])
def test_explain_the_replaced_day_with_both_sources(claim):
    data = move(TEXT)
    assert "date_roles" in fields(data)
    vote = dict(MOVED, booking_claim=claim)
    assert not proof.report_error(TEXT, vote, data)
    assert not dialogue.operational_error(vote, data)
    for bad in (
        dict(date_roles=["destination", "current"]),
        dict(claims=MOVED["claims"][:1]),
        dict(claims=MOVED["claims"][1:]),
        dict(clock_roles=["previous"]),
    ):
        assert proof.report_error(TEXT, dict(vote, **bad), data)
    text = "Mudou do dia 10 às 8h30 para o dia 11 às 15h."
    assert not proof.report_error(text, dict(vote, clock_roles=["previous", "arrival"]), move(text))


@pytest.mark.parametrize("bad", ["dia 12", "dia 10 às 15h", "dia 11 às 16h", "dia 11 às 8h30"])
def test_explanation_cannot_invent_the_original_or_move_the_new_visit(bad):
    text = (
        TEXT.replace("dia 10", "dia 12") if bad == "dia 12" else TEXT.replace("dia 11 às 15h", bad)
    )
    assert proof.report_error(text, MOVED, move(text))


@pytest.mark.parametrize(
    "changes", [dict(finish="17:00"), dict(status="cancelled"), dict(stages=V1["stages"])]
)
def test_no_reuse_of_receipt_for_other_visits(changes):
    data = move(TEXT)
    data["result"]["visits"][0].update(changes)
    assert not proof.move_labels(data)
    assert proof.report_error(TEXT, MOVED, data)


def test_moved_itinerary_must_be_bound_before_audit_and_verified_afterwards():
    source = "A de 10/02 foi substituída. Ficou assim, [[etapas]]."
    data = move(source)
    current = data["result"]["visits"][0]
    current["stages"] = current["stages"] + [
        dict(id="c", service="Escova", professional="Iara", at="16:00")
    ]
    data["agenda"]["last_operation"]["slot"]["stages"].append(dict(at="16h00", professional="Iara"))
    visible, error = proof.bind(source, [], data)
    assert (
        not error
        and visible
        == "A de 10/02 foi substituída. Ficou assim, "
        "11/02/2027, Tonalização às 15h e Escova às 16h."
    )
    data.update(authored=source, proposal=dict(message=visible, shown=[]))
    vote = dict(MOVED, clock_roles=["arrival", "arrival"])
    assert not proof.report_error(visible, vote, data)
    for changed in (
        visible.replace("16h", "17h"),
        visible.replace("11/02", "10/02"),
        visible.replace("Escova", "Corte"),
    ):
        assert proof.report_error(changed, vote, data)
    assert proof.bind(source.replace("10/02", "09/02"), [], data)[1]
    assert proof.report_error(visible, MOVED, data)
    reverse = "Dia 11, [[etapas]] com a Iara. O horário de 10/02 foi substituído."
    line, issue = proof.bind(reverse, [], data)
    assert not issue and "[[" not in line
    reversed_vote = dict(vote, date_roles=["destination", "current"])
    proof_data = dict(data, authored=reverse, proposal=dict(message=line, shown=[]))
    assert not proof.report_error(line, reversed_vote, proof_data)
    assert proof.report_error(line, vote, proof_data)
    assert proof.report_error(line.replace("15h", "14h"), reversed_vote, proof_data)
    assert proof.bind(reverse.replace("Dia 11", "Dia 10"), [], data)[1]
    data["agenda"]["last_operation"]["slot"]["stages"].pop()
    assert proof.bind(source, [], data)[1]


def test_missing_visit_never_promises_to_expand_times():
    data = dict(
        agenda=dict(visits=[V2]),
        result=dict(kind="missing_visit"),
        reading=dict(agenda=dict(op="cancel")),
    )
    answer = dialogue.wire("answer52", dialogue.Answer, "", data)
    assert dialogue.VISIT_TIMES not in answer["instructions"]
    assert "sem marcadores" in answer["instructions"]


def test_conflicting_read_only_review_is_a_veto_never_an_approval():
    conflict = dict(
        coherent=False,
        authorized=True,
        contact=True,
        suspend=False,
        claims=[],
        references=["customer"],
        issue="Falta conferir.",
        approved=True,
    )
    result, _ = dialogue._check(json.dumps(conflict), {"customer"}, listing=True)
    assert result["approved"] is False
    assert result["issue"] == conflict["issue"]
    with pytest.raises(ValueError, match="audit_decision"):
        dialogue._check(json.dumps(conflict), {"customer"})
    with pytest.raises(ValueError, match="audit_decision"):
        dialogue._check(json.dumps(dict(conflict, issue=None)), {"customer"}, listing=True)
    wire = dialogue.wire(
        "audit52",
        dialogue.Verdict,
        "",
        dict(reading=dict(agenda=dict(op="list")), agenda=dict(visits=[V2])),
    )
    assert "Não recebe filtro" in wire["instructions"]


def test_move_arrival_refers_to_entire_visit_but_does_not_erase_a_stage():
    first = dict(V1["stages"][0])
    second = dict(V2["stages"][0], at="09:00")
    visit = dict(V1, stages=[first, second], finish="10:30")
    target = dict(
        OPT,
        action="reschedule",
        visit=visit["id"],
        finish="17:00",
        stages=[dict(first, at="15:00"), dict(second, at="15:30")],
    )
    data = dict(
        agenda=dict(visits=[visit]),
        capabilities=dict(agenda="internal"),
        result=dict(kind="options", options=[target]),
    )
    text = "Segue dia 10 às 8h30. Posso passar para o dia 11 às 15h."
    visible, issue = proof.bind(text, ["x"], data)
    assert visible == text and issue
    data["proposal"] = dict(message=visible, shown=["x"])
    check = dict(
        MOVED,
        clock_roles=["previous", "arrival"],
        references=["result", "agenda"],
        claims=[dict(category="appointment_slot", references=["result"])],
    )
    assert not proof.review_offer(issue, check, data)
    wire = dialogue.wire("audit52", dialogue.Verdict, "", data)
    assert "só pela chegada" in wire["instructions"]
    assert "se foi pedido" in wire["instructions"]
    bad = text.replace("15h", "15h30")
    _, err = proof.bind(bad, ["x"], data)
    assert err and proof.review_offer(
        err, check, dict(data, proposal=dict(message=bad, shown=["x"]))
    )


def test_both_readers_get_sources_for_literal_reports_in_either_order():
    text = "Na quinta, dia 11, a Tonalização ficou às 15h e a Escova às 16h. A de 10/02 saiu."
    data = move(text)
    current = data["result"]["visits"][0]
    current["stages"] = current["stages"] + [
        dict(id="c", service="Escova", professional="Iara", at="16:00")
    ]
    data["agenda"]["last_operation"]["slot"]["stages"].append(dict(at="16h00", professional="Iara"))
    answer = dialogue.wire("answer52", dialogue.Answer, "", data)
    assert "[[anterior]]" not in answer["instructions"]
    assert "sem marcadores" in answer["instructions"]
    assert fields(data)["stage_ids"]["minItems"] == 2
    vote = dict(
        MOVED,
        clock_roles=["arrival", "arrival"],
        date_roles=["destination", "destination", "current"],
        stage_ids=["b", "c"],
    )
    assert not proof.report_error(text, vote, data)
    for ids in (["c", "b"], ["b", "?"], ["b", "b"]):
        assert proof.report_error(text, dict(vote, stage_ids=ids), data)
    for changed in (
        text.replace("15h", "15h15"),
        text.replace("Tonalização", "X").replace("Escova", "Tonalização").replace("X", "Escova"),
        text.replace(" e a ", " ou a "),
        text.replace("16h.", "16h com a Vera."),
        text.replace("10/02", "12/02"),
    ):
        assert proof.report_error(
            changed, vote, dict(data, proposal=dict(shown=[], message=changed))
        )
