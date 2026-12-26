"""The last delivered exchange and its unanswered acceptance form one unit."""

from datetime import UTC, datetime, timedelta

import pytest
from test_luna_identity54 import Capture
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue


@pytest.mark.parametrize("n", [1, 2, 4])
@pytest.mark.parametrize("padding", [6700, 13000])
def test_protect_exchange_before_interrupted_messages(monkeypatch, n, padding):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    start = datetime.now(UTC) - timedelta(minutes=4)
    stamps = [start + timedelta(seconds=i) for i in range(4 + n)]
    history = [
        dict(role="user", content="Quero design para um evento."),
        dict(role="assistant", content="Em qual dia?"),
        dict(role="user", content="Sexta dia 8, entre 10 e meio-dia."),
        dict(role="assistant", content="Temos às 10h30. Quer reservar?"),
        *[dict(role="user", content="Gostei.") for i in range(n - 1)],
        dict(role="user", content="Pode marcar nesse horário."),
    ]

    class Interrupted(Capture):
        def run(self, fn, *args):
            state = super().run(fn, *args)
            if fn == dialogue.agenda52.context:
                state["_unanswered"] = stamps[4:]
            return state

    times = [stamp.strftime(crm52._STAMP) for stamp in stamps]
    row, calls = run(
        reading("Entendi.", agenda=None),
        vote("customer"),
        message="Só se terminar antes do almoço.",
        tools=Interrupted(),
        history=history,
        timestamps=times,
        zone="UTC",
        facts={"focus": [times[0]], "context_data": "x" * padding},
    )
    if padding == 13000:
        assert not calls and not row["final"] and row["failure"] == "interrupted_history"
        return
    assert row["final"], (row.get("failure"), row.get("status"), len(calls))
    assert calls["generation"]["input"][1:-1] == history
    payload = data(calls["audit"])
    assert [payload[k] for k in payload["timeline"]] == history
    assert payload["agenda"]["unanswered"] == [f"h{i}" for i in range(4, 4 + n)]
