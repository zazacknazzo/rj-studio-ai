"""The last delivered exchange and its unanswered acceptance form one unit."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from test_luna_identity54 import Capture
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue


@pytest.mark.parametrize("n", [1, 2, 4])
@pytest.mark.parametrize("padding", [6700, 13000, 32768])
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
    if padding == 32768:
        assert not calls and not row["final"] and row["failure"] == "interrupted_history"
        return
    assert row["final"], (row.get("failure"), row.get("status"), len(calls))
    # The former 13k overflow now fits with all exchanges. Check the actual wire limit.
    assert all(
        len(json.dumps(w, ensure_ascii=False).encode()) + 1024 <= 32768 for w in calls.values()
    )
    assert calls["generation"]["input"][1:-1] == history
    payload = data(calls["audit"])
    assert [payload[k] for k in payload["timeline"]] == history
    assert payload["agenda"]["unanswered"] == [f"h{i}" for i in range(4, 4 + n)]


@pytest.mark.parametrize("number", [0, 1, 3])
def test_followup_keeps_the_request_and_the_answer_above_soft_target(monkeypatch, number):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    origin = datetime.now(UTC) - timedelta(minutes=3)
    stamps = [origin + timedelta(seconds=i) for i in range(4 + number)]
    history = [
        dict(role="user", content="Tenho até cento e cinquenta. Qual o valor da avaliação?"),
        dict(role="assistant", content="Vou perguntar para a equipe."),
        dict(role="user", content="Eles já responderam?"),
        dict(role="assistant", content="Responderam, ficou em R$ 120."),
        *[dict(role="user", content="Ah, entendi.") for _ in range(number)],
    ]

    class Followup(Capture):
        def run(self, fn, *args):
            state = super().run(fn, *args)
            if fn == dialogue.agenda52.context:
                state["_unanswered"] = stamps[4:]
            return state

    def try_with(padding):
        return run(
            reading("Vou conferir.", agenda=None),
            vote("customer"),
            message="Quanto sobra pra mim?",
            tools=Followup(),
            history=history,
            timestamps=[stamp.strftime(crm52._STAMP) for stamp in stamps],
            zone="UTC",
            facts={"context_data": "x" * padding},
        )

    _, base = try_with(0)
    row, calls = try_with(28500 - len(json.dumps(base["generation"], ensure_ascii=False).encode()))
    assert row["status"] == "approved" and not row["truncated"]
    assert calls["generation"]["input"][1:-1] == history
    audit = data(calls["audit"])
    assert [audit[k] for k in audit["timeline"]] == history
    assert all(
        len(json.dumps(w, ensure_ascii=False).encode()) + 1024 <= 32768 for w in calls.values()
    )


def test_old_comparison_source_survives_without_becoming_active_focus(monkeypatch):
    from test_luna_review52 import FACTS

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    history = [
        dict(role="user", content="Quero comparar duas opções."),
        dict(role="assistant", content="O design custa R$ 63 e a coloração R$ 137."),
        dict(role="user", content="É para um evento."),
        dict(role="assistant", content="Para que dia?"),
        dict(role="user", content="No próximo sábado."),
        dict(role="assistant", content="Qual das duas você prefere?"),
    ]
    times = [str(i) for i in range(len(history))]

    def compare(padding):
        return run(
            reading("Certo.", groups=[["@1"]], agenda=None),
            vote("customer"),
            message="A segunda.",
            tools=Capture(),
            history=history,
            timestamps=times,
            facts=dict(
                FACTS, context_data="x" * padding, basket_sources=[("0", ["iris"]), ("0", ["verb"])]
            ),
        )

    _, base = compare(0)
    row, calls = compare(28000 - len(json.dumps(base["generation"], ensure_ascii=False).encode()))
    assert row["status"] == "approved" and not row["truncated"]
    assert row["reading"]["groups"] == [["verb"]]
    for call in calls.values():
        assert not data(call)["active_refs"]
        assert data(call)["baskets"]["@1"] == ["verb"]
