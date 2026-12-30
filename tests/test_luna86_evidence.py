"""The Lunas distinguish sources. Private metadata has no authority over the reply."""

import json
from copy import deepcopy

import pytest
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_identity54 import action
from test_luna_review52 import answer, data, run, vote
from test_luna_two_visits67 import ACCEPT, Desk

from rj_studio_ai.livia_pg import free_reply

protocol = free_protocol


@pytest.mark.parametrize(
    "subject,meeting,transport",
    [
        ("Preciso sair até 12h15, tenho compromisso.", None, None),
        ("Quero sair até 12h15. A reunião é às 13h.", "reunião é às 13h", None),
        ("O carro passa às 12h15.", None, "carro passa às 12h15"),
    ],
)
def test_independent_times_are_private_and_never_rewrite_the_answer(subject, meeting, transport):
    times = dict(
        limite_para_sair="sair até 12h15" if not transport else None,
        compromisso=meeting,
        transporte=transport,
    )
    reply = "  A previsão é meio-dia.  "
    messages = iter(
        [
            dict(answer(reply), horarios_cliente=times),
            dict(
                quotes=[],
                horarios_cliente=times,
                conferencia="Fim previsto ao meio-dia",
                verdict="approve",
            ),
        ]
    )
    calls = []

    def invoke(stage, wire):
        calls.append(wire)
        return json.dumps(next(messages))

    row = dict(evidence=dict(agenda_proof=None))
    proposal, _ = free_reply.compose(
        invoke,
        row,
        dict(agenda=dict(offers=[dict(action="book", finish="12:00")])),
        [dict(role="user", content=subject)],
        {},
        None,
        lambda: True,
    )
    assert proposal.message == reply and "horarios_cliente" not in row["reply_review"]
    for wire in calls:
        schema = wire["text"]["format"]["schema"]
        seq = schema["required"]
        assert seq.index("horarios_cliente") < seq.index(
            "message" if "message" in seq else "verdict"
        )
        assert schema["properties"]["horarios_cliente"]["required"] == list(times)
        frame = data(wire)
        assert "horarios_cliente" not in frame and frame["dialogue"]["customer"] == subject
    assert data(calls[1])["proposal"] == answer(reply)


def test_receipt_has_no_private_deadline_or_inferred_calendar():
    desk = Desk()
    reply = "Agendei."
    row, calls = run(
        PLAN | dict(agenda=action()),
        vote("customer", "agenda", action_allowed="book"),
        tools=desk,
        message=ACCEPT,
        repair=answer(reply),
        again=dict(OK, reported="book"),
    )
    assert row["final"] == reply
    for stage in ("correction", "reaudit"):
        assert "horarios_cliente" not in calls[stage]["text"]["format"]["schema"]["properties"]


@pytest.mark.parametrize("same", [True, False])
def test_duplicate_copy_only_removed_for_identical_lookup(same):
    facts = dict(
        operation_now=None,
        agenda=dict(visits=[dict(id="a")], last_operation=dict(id="old")),
        result=dict(kind="list", visits=[dict(id="a" if same else "b")]),
    )
    original = deepcopy(facts)
    for model in (free_reply.Draft, free_reply.Review):
        wire = free_reply.packet("test", model, "", facts, [dict(content="Só essa?")])
        frame = data(wire)
        assert ("visits" not in frame["agenda"]) == same
        assert frame["result"] == facts["result"] and frame["agenda"]["last_operation"] == dict(
            id="old"
        )
    assert facts == original


@pytest.mark.parametrize(
    "other,agreed",
    [(["extra"], True), ([], False), (["different"], False), (["extra", "extra"], False)],
)
def test_commercial_vote_cannot_authorize_or_veto_booking(other, agreed):
    desk = Desk()
    row, calls = run(
        PLAN | dict(agenda=action(), commercial_subset=["extra"]),
        vote("customer", "agenda", action_allowed="book", commercial_subset=other),
        tools=desk,
        message=ACCEPT,
        repair=answer("Tudo certo!"),
        again=dict(OK, reported="book"),
    )
    assert desk.calls == [("book", True)] and row["final"] == "Tudo certo!"
    assert "commercial_subset" not in data(calls["audit"])["reading"]
    assert row.get("commercial_subset") == (["extra"] if agreed else None)
    assert "commercial_subset" not in data(calls["correction"])["reading"]


def test_subset_field_only_for_a_smaller_offer_and_automatic_demand():
    facts = dict(
        agenda=dict(offers=[dict(action="book", id="slot", subject="self", stages=[dict(id="x")])]),
        care_context=dict(interests=[dict(service=s, stage="interest") for s in ("x", "y")]),
    )
    assert free_reply._subset_ids(facts) == ["x", "y"]
    facts["care_context"]["interests"][1]["requires_staff"] = True
    assert not free_reply._subset_ids(facts)
    facts["care_context"]["interests"][1]["requires_staff"] = False
    facts["agenda"]["offers"][0]["subject"] = "other"
    assert not free_reply._subset_ids(facts)
