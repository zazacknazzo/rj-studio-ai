"""First-pass lab. No network, no scoring of prose, no retry."""

from functools import partial

import pytest
from test_luna_identity54 import action
from test_luna_review52 import answer, data, run, vote
from test_luna_two_visits67 import ACCEPT, PAIR, Desk

from rj_studio_ai.livia_pg import dialogue, free_reply

OK = dict(approved=True, issue=None, reported=None, quotes=[])
PLAN = dict(refs=["customer"], events=[], groups=[])


@pytest.fixture(autouse=True)
def protocol(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    monkeypatch.setattr(dialogue, "converse", partial(dialogue.converse, reply_protocol=free_reply))


def test_original_is_the_only_reply():
    original = "Oi, oi! 😊\nPode ser lá pras quatro e quinze?   "
    row, calls = run(PLAN, vote("customer"), repair=answer(original), again=OK)
    assert list(calls) == ["generation", "audit", "correction", "reaudit"], row
    assert not {"message", "shown"}.intersection(
        calls["generation"]["text"]["format"]["schema"]["properties"]
    )
    assert data(calls["audit"])["proposal"] is None
    assert data(calls["reaudit"]) == dict(data(calls["correction"]), proposal=answer(original))
    assert calls["correction"]["input"][1:] == calls["reaudit"]["input"][1:]
    assert row["final"] == row["original"] == original
    assert row["correction"] is None


@pytest.mark.parametrize(
    "changes",
    [
        dict(approved=False, issue="inconsistente"),
        dict(reported="book"),
        dict(quotes=[dict(ref="absent", cents=100)]),
    ],
)
def test_no_second_chance_or_substitute(changes):
    row, calls = run(PLAN, vote("customer"), repair=answer("Tudo certo!"), again=OK | changes)
    assert len(calls) == 4 and row["original"] == "Tudo certo!"
    assert row["status"] == "review" and row["final"] is None


def test_plan_refusal_does_not_trigger_another_attempt():
    row, calls = run(PLAN, vote("customer", issue="Não autorizado."))
    assert list(calls) == ["generation", "audit"]
    assert row["status"] == "review" and row["original"] is None


@pytest.mark.parametrize("reported", ["book", None])
def test_receipt_precedes_the_only_draft(reported):
    desk = Desk()
    row, calls = run(
        PLAN | dict(agenda=action()),
        vote("customer", "agenda"),
        tools=desk,
        message=ACCEPT,
        repair=answer(PAIR),
        again=OK | dict(reported=reported),
    )
    assert desk.calls == [("book", True)], row
    assert data(calls["correction"])["result"]["completed"] == "book"
    assert row["original"] == PAIR
    assert row["final"] == (PAIR if reported else None)
