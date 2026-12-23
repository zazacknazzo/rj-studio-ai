"""Read the complete inbound, retrieval, model boundary and accepted reply separately."""

import os
import secrets
from time import perf_counter

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client
from test_memory_pg import EPISODES, QUESTIONS, visit

from rj_studio_ai.livia_pg import crm, memory, turn

pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_SEMANTIC_TEST") != "1",
    reason="requires a disposable cluster with the pinned local MiniLM",
)


def test_all_eight_from_inbound_to_audited_capture(tmp_path, monkeypatch):
    retrieved = []
    contexts = []
    calls = []
    lookup, generate = memory.search, turn.run_turn

    def search(*args, **kwargs):
        rows = lookup(*args, **kwargs)
        retrieved.append([row[0] for row in rows])
        return rows

    def respond(**kwargs):
        contexts.append(kwargs["facts"].get("care_context", {}))
        result = generate(**kwargs)
        calls.append(result)
        return result

    monkeypatch.setattr(memory, "search", search)
    monkeypatch.setattr(turn, "run_turn", respond)
    root = tmp_path / "memory"
    with client(root) as c:
        desk = Reception(c)
        desk.setup(root, secrets.token_urlsafe(20))
        ref, _ = desk.send("Oi")
        assert not retrieved
        store = desk.store
        with store._connect() as db:
            owner = crm.person(db, ref)
            ids = []
            for i, episode in enumerate(EPISODES):
                done = visit(db, owner, episode[0], ago=140 + i)
                ids.append(memory.seed(db, owner, *episode, visit=done, days_ago=140 + i))
            memory.seed(
                db,
                owner,
                "Privado",
                "Shampoo exclusivo",
                allowed=False,
                visit=visit(db, owner, "Shampoo"),
            )
            memory.seed(db, owner, "Outra ficha", "Casamento", visit=visit(db, "outra", "Noiva"))
        questions = QUESTIONS + [
            ("Como era o penteado da minha colação de grau?", 1),
            ("Quero repetir a unha, que esmalte eu tinha escolhido?", 3),
            ("Como cuidaram dos fios secos da última vez?", 4),
            ("Lembra qual shampoo comprei?", None),
        ]
        for i, (question, target) in enumerate(questions, 1):
            retrieved.clear()
            start = perf_counter()
            _, reply = desk.send(question, ref)
            elapsed_ms = round((perf_counter() - start) * 1000)
            assert len(retrieved) == 1, question
            assert set(retrieved[0]) <= set(ids)
            care = contexts[-1]
            assert "ANOTAÇÃO" not in str(care) and "Shampoo exclusivo" not in str(care)
            visits = care.get("visits", [])
            turn_result = calls[-1]
            assert turn_result["status"] == "approved" and turn_result["final"] == reply
            print(
                f"M{i:02}",
                "search",
                len(retrieved),
                "ranks",
                [ids.index(r) for r in retrieved[0]],
                "visit",
                [v["services"] for v in visits],
                "reply",
                reply,
                "clarify",
                care.get("clarify"),
                "ms",
                elapsed_ms,
                "microbrl",
                turn_result["cost_microbrl"],
            )
            if target is None:
                assert not visits and care["clarify"] and "detalhe" in reply
            else:
                service = EPISODES[target][0]
                assert ids[target] in retrieved[0]
                assert [v["services"] for v in visits] == [[service]]
                assert service in reply and EPISODES[target][1] in reply and not care["clarify"]
        with store._connect() as db:
            other = visit(db, owner, "Penteado anterior", ago=230)
            memory.seed(db, owner, *EPISODES[0], visit=other, days_ago=230)
        _, reply = desk.send(QUESTIONS[0][0], ref)
        assert contexts[-1]["clarify"] and not contexts[-1].get("visits")
        assert "detalhe" in reply
        with store._connect() as db:
            assert (
                db.execute(
                    "SELECT count(*) FROM outbound_deliveries WHERE state='accepted'"
                ).fetchone()[0]
                == len(questions) + 2
            )
            assert not db.execute(
                "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
            ).fetchone()
