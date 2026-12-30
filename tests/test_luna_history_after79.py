"""Free planning keeps the opening only inside the authenticated visible window."""

import json

import pytest
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, data, run, vote

protocol = free_protocol
pytestmark = pytest.mark.usefixtures("protocol")


def history():
    messages = [
        dict(role="user", content="Queria manicure na terça."),
        dict(role="assistant", content="Tenho horário às 14h."),
    ]
    for n in range(1, 8):
        messages.extend(
            [
                dict(role="user", content=f"Consulta {n} " + "texto " * 110),
                dict(role="assistant", content=f"Resposta {n} " + "detalhes " * 70),
            ]
        )
    return messages


@pytest.mark.parametrize("complete", [True, False])
def test_keep_first_complete_exchange_and_recent_focus_in_the_free_wire(complete):
    turns = history()
    stamps = [str(i) for i in range(len(turns))]
    row, calls = run(
        PLAN,
        vote("customer"),
        history=turns,
        timestamps=stamps,
        facts=dict(history_incomplete=not complete, focus=["2"], context_data="x" * 9500),
        message="Ficou o primeiro serviço que eu queria?",
        repair=answer("Vou conferir."),
        again=OK,
    )
    assert row["status"] == "approved" and row["truncated"], row
    kept = calls["generation"]["input"][1:-1]
    assert (kept[:2] == turns[:2]) is complete
    assert kept[-4:] == turns[-4:] and turns[2] in kept and turns[3] in kept
    assert len(kept) < len(turns)
    author = data(calls["generation"])
    assert author["history_incomplete"]
    audit = data(calls["audit"])
    assert [audit[k] for k in row["history"]] == kept
    assert list(audit["timeline"].values()) == [stamps[turns.index(m)] for m in kept]
    for key in ("correction", "reaudit"):
        assert data(calls[key])["dialogue"]["history"] == kept
    assert all(
        len(json.dumps(w, ensure_ascii=False).encode()) + 1024 <= 32768 for w in calls.values()
    )


def test_an_oversized_opening_never_displaces_a_recent_correction():
    turns = history()
    turns[0]["content"] = "privado " * 5000
    row, calls = run(
        PLAN,
        vote("customer"),
        history=turns,
        timestamps=[str(i) for i in range(len(turns))],
        facts=dict(history_incomplete=False),
        repair=answer("Vou conferir."),
        again=OK,
    )
    assert row["status"] == "approved" and row["truncated"], row
    kept = calls["generation"]["input"][1:-1]
    assert turns[0] not in kept and turns[1] not in kept
    assert kept[-4:] == turns[-4:]
    assert all(
        len(json.dumps(w, ensure_ascii=False).encode()) + 1024 <= 32768 for w in calls.values()
    )
