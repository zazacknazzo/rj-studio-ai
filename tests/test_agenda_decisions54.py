"""Check the negative CRM effects independently of conversational approval."""

import os

import pytest
from test_agenda52 import client, event, setup, trace
from test_agenda_retire53 import HAND, Journey
from test_luna_review52 import reading, vote


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
def test_doubt_pauses_outreach_without_declaring_loss(tmp_path, monkeypatch):
    root = tmp_path / "decision"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        text = "Tenho interesse em manicure."
        j.send(text, "Para qual dia?", events=[event("interest", text, HAND)])

        def lead():
            [card] = d.state()["queue"]["crm"]["customers"]
            [item] = card["leads"]
            return item

        before = lead()
        assert before["service"] == HAND and before["stage"] != "lost"
        text = "Minha colega entra em contato. O que dá para fazer dentro do orçamento?"
        pair = j.pair
        pair.calls.clear()
        pair.override.clear()
        pair.plan = reading(
            "Vou conferir.",
            agenda=None,
            events=[
                event("withdraw", text, HAND),
                event("objection", text, HAND),
                event("refuse", text),
            ],
        )
        pair.override[2] = vote(
            "customer", decisions={"e0": "unsupported", "e1": "unsupported", "e2": "unclear"}
        )
        pair.reply = "Quanto você pretende gastar?"
        _, reply = d.send(text, j.ref)
        row = trace(d)[-1][0]
        assert reply == pair.reply and row["effects_denied"]
        assert not row["crm"]["blocked"] and "*" in row["crm"]["hold"]
        assert lead() == before
        assert not d.agenda()["visits"]
