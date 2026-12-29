"""The same clock can describe two visits, a deadline or a fact from a receipt."""

from copy import deepcopy

import pytest
from test_luna_bindings62 import MOVE, V1, VOTE
from test_luna_followups64 import FINISH, offer

from rj_studio_ai.livia_pg import agenda52, dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def test_move_may_keep_the_arrival_when_both_dates_and_the_original_are_proven():
    same = dict(MOVE, arrival="08:30", stages=V1["stages"], finish=V1["finish"])
    vote = dict(
        VOTE,
        clock_roles=["arrival", "arrival"],
        date_roles=["current", "destination"],
        claims=[*VOTE["claims"], dict(category="visit_status", references=["agenda"])],
    )
    text = "Seu penteado é quarta, 10/02, às 8h30. Posso mudar pra quinta, 11/02, às 8h30."

    def check(line, ballot, option=same):
        data = dict(agenda=dict(visits=[V1]), result=dict(kind="options", options=[option]))
        visible, problem = proof.bind(line, ["x"], data)
        assert problem
        return proof.review_offer(
            problem, ballot, dict(data, proposal=dict(message=visible, shown=["x"]))
        )

    assert not check(text, vote)
    assert not check(text, dict(vote, clock_roles=["previous", "arrival"]))
    assert check(text, dict(vote, claims=VOTE["claims"]))
    assert check(text, dict(vote, references=["result"]))
    assert check(text, dict(vote, date_roles=["destination", "current"]))
    assert check(text.replace("11/02", "12/02"), vote)
    assert check(text.replace("11/02, às 8h30", "11/02, às 15h"), vote, MOVE)


def test_customer_deadline_alone_does_not_need_a_repeated_arrival():
    text = "Dá tempo sim, você sai antes das 17h."
    data = offer(text)
    data["customer"] = "Consigo sair até as 17h?"
    vote = dict(
        FINISH, clock_roles=["limit"], finish_requested=False, references=["agenda", "customer"]
    )
    visible, error = proof.bind(text, ["x"], data)
    assert visible == text and error
    assert not proof.review_offer(error, vote, data)
    assert not dialogue.operational_error(vote, data)
    for changed in (
        dict(references=["agenda"]),
        dict(claims=[]),
        dict(clock_roles=["arrival"]),
        dict(clock_roles=["departure"]),
    ):
        assert proof.review_offer(error, dict(vote, **changed), data)
    assert proof.review_offer(error, vote, dict(data, customer="Preciso sair às 16h."))
    assert proof.review_offer(error, vote, dict(data, agenda=dict(data["agenda"], last_shown=[])))
    assert not proof.bind("Dá tempo, sim!", ["x"], data)[1]
    assert proof.bind("Dá tempo, sim!", ["x"], dict(data, reading=dict(groups=[["a"]])))[1]
    bad = "Termina às 16h30."
    feedback = proof.review_offer(
        proof.bind(bad, ["x"], data)[1], dict(FINISH, finish_requested=False), offer(bad)
    )
    assert "não pediu" in feedback


@pytest.mark.parametrize(
    "change",
    [
        {},
        dict(status="confirmed"),
        dict(cancelled=False),
        dict(removed_stage={"id": "b"}),
        dict(completed="book"),
        dict(slot={}),
        dict(slot=dict(day="2027-02-10", stages=[dict(at="15h00", professional="Eva")])),
    ],
)
def test_empty_list_and_prior_full_cancellation_have_independent_sources(change):
    last = dict(
        completed="cancel",
        status="cancelled",
        cancelled=True,
        slot=dict(day="2027-02-11", stages=[dict(at="15h00", professional="Eva")]),
        visit="Corte em 11/02/2027 às 15h00 com Eva",
        finish="16:00",
        receipt_reported=True,
        delivery_confirmed=True,
    )
    last.update(change)
    data = dict(
        result=dict(kind="list", visits=[]),
        proposal=dict(
            shown=[], message="Não ficou nenhum horário. A visita do dia 11/02 foi cancelada."
        ),
        agenda=dict(last_operation=last),
        reading=dict(agenda=dict(op="list")),
    )
    vote = dict(
        claims=[
            dict(category="visit_status", references=["result"]),
            dict(category="operation", references=["agenda"]),
        ],
        booking_claim="cancel",
        empty_schedule=True,
        references=["agenda", "customer", "result"],
    )
    assert bool(dialogue.operational_error(vote, data)) == bool(change)
    if not change:
        assert not proof.report_error(data["proposal"]["message"], vote, data)
        for wrong in (
            dict(empty_schedule=False),
            dict(booking_claim="book"),
            dict(claims=vote["claims"][:1]),
        ):
            assert dialogue.operational_error(dict(vote, **wrong), data)
        missing = deepcopy(data)
        missing["agenda"].clear()
        assert dialogue.operational_error(vote, missing)


@pytest.mark.parametrize("deadline", ["16h30", "17h"])
@pytest.mark.parametrize("include_start", [True, False])
def test_deadline_role_can_overlap_end_with_or_without_arrival(deadline, include_start):
    text = ("Chegando às 15h, " if include_start else "") + f"dá tempo de sair até {deadline}."
    data = offer(text)
    data["customer"] = f"Consigo sair até {deadline}?"
    roles = ["arrival", "limit"] if include_start else ["limit"]
    vote = dict(
        FINISH, clock_roles=roles, finish_requested=False, references=["agenda", "customer"]
    )
    _, error = proof.bind(text, ["x"], data)
    assert error and not proof.review_offer(error, vote, data)
    assert proof.review_offer(error, dict(vote, references=["agenda"]), data)
    assert proof.review_offer(error, dict(vote, clock_roles=["arrival"] * len(roles)), data)
    if include_start:
        wrong = text.replace("15h", "15h30")
        assert proof.review_offer(
            proof.bind(wrong, ["x"], data)[1],
            vote,
            dict(data, proposal=dict(message=wrong, shown=["x"])),
        )


@pytest.mark.parametrize(
    "service,hour,ok", [("corte", "15h", True), ("escova", "15h", False), ("corte", "14h", False)]
)
def test_cancellation_details_belong_to_the_receipt(service, hour, ok):
    last = dict(
        completed="cancel",
        status="cancelled",
        cancelled=True,
        slot=dict(day="2027-02-11", stages=[dict(at="15h00", professional="Eva")]),
        visit="Corte em 11/02/2027 às 15h00 com Eva",
        finish="16:00",
    )
    data = dict(
        result=dict(kind="list", visits=[]),
        proposal=dict(
            shown=[],
            message=f"Nada agendado. O serviço de {service} de 11/02 às {hour} foi cancelado.",
        ),
        agenda=dict(last_operation=last),
        reading=dict(agenda=dict(op="list")),
    )
    data.update({"service:a": {"name": "Corte"}, "service:b": {"name": "Escova"}})
    vote = dict(
        claims=[
            dict(category="visit_status", references=["result"]),
            dict(category="operation", references=["agenda"]),
        ],
        booking_claim="cancel",
        empty_schedule=True,
        clock_roles=["arrival"],
        references=["agenda", "customer", "result"],
    )
    assert (dialogue.operational_error(vote, data) is None) == ok


def test_fresh_search_and_estimate_distinguish_a_limit_from_a_request_for_finish():
    for result in (None, dict(kind="options", options=[])):
        payload = dialogue.wire(
            "audit52",
            dialogue.Verdict,
            "",
            dict(
                phase="reply",
                agenda=dict(visits=[]),
                result=result,
                customer="Cabe antes das 16h?",
                proposal=dict(message="Você sai às 15h.", shown=[]),
            ),
        )
        schema = payload["text"]["format"]["schema"]
        assert "finish_requested" in schema["required"]
        assert "15h" not in payload["instructions"]


def test_calendar_pairs_are_context_not_a_search_horizon():
    from test_luna_new_time67 import Saturday, search

    request = search("09:30")
    for stage, model in [("reading52", dialogue.Internal), ("audit52", dialogue.Verdict)]:
        ctx = dict(
            clock=dict(
                local="2031-12-29",
                dates=[["2031-12-29", 1]],
                next_weekday={"sábado": {"day": "2032-01-03", "weekday": 6}},
            ),
            agenda=dict(visits=[]),
            timeline={},
            customer="Tem dia 10 de abril?",
        )
        info = dialogue.wire(stage, model, "", ctx)
        assert "próxima ocorrência" in info["instructions"]
        assert "10 de abril" not in info["instructions"]
    board = Saturday()
    board.today = ctx["clock"]["local"]
    assert board.read(agenda52.Request(**request))["exact"] is True
