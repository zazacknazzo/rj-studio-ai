"""Prove deadline margins to both readers without choosing a time for the customer."""

import pytest
from test_luna_missed63 import data
from test_luna_review52 import data as payload

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def test_deadline_at_a_boundary_is_distinct_from_an_earlier_finish():
    facts = data()
    result = facts["result"]
    result["search_limits"] = {"departure": "19:00"}
    assert "minutes_to_deadline" not in result
    for key, model in (("answer52", dialogue.SlotAnswer), ("audit52", dialogue.Verdict)):
        wire = dialogue.wire(key, model, "", facts)
        assert payload(wire)["result"]["minutes_to_deadline"] == dict(x=150, y=0)
        assert "Zero termina no limite" in wire["instructions"]
    assert "minutes_to_deadline" not in result
    result["search_limits"]["departure"] = "18:00"
    assert proof.deadline_margins(result) == dict(x=90, y=-60)
    result["search_limits"].clear()
    assert not proof.deadline_margins(result)


@pytest.mark.parametrize("day,valid", [("quinta", True), ("quarta", False)])
def test_an_imprecise_clock_may_only_yield_to_a_separately_bound_draft(day, valid):
    facts = data()
    text = f"Na {day}, pode vir às três horas."
    _, issue = proof.bind(text, ["x"], facts)
    assert issue
    alternate = "Na quinta tenho às [[vaga]]."
    assert bool(proof.alternative(alternate, ["x"], facts, issue)) == valid
    assert not proof.alternative("Na quarta às [[vaga]].", ["x"], facts, issue)
    assert not proof.alternative("Na quinta às três horas.", ["x"], facts, issue)


def test_only_the_reader_can_request_a_new_consultation():
    facts = dict(capabilities=dict(can_ask_reception=True))
    reader = dialogue.wire("reading52", dialogue.Internal, "", dict(facts, timeline={}))
    assert "Só abra tarefa a pedido ou aceite atual" in reader["instructions"]
    for key, model in (("answer52", dialogue.Answer), ("audit52", dialogue.Verdict)):
        wire = dialogue.wire(key, model, "", dict(facts, feedback="Reveja a fonte."))
        assert "Não foi aberta consulta" in wire["instructions"]
        assert "use consultation" not in wire["instructions"]
        proof_data = dict(facts, consultation=dict(service=None, question="Existe estacionamento?"))
        wire = dialogue.wire(key, model, "", proof_data)
        assert "Não foi aberta consulta" not in wire["instructions"]
