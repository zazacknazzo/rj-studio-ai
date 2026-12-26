"""Source selection must happen before drafting and survive independent review."""

import os
import secrets

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client
from test_memory_pg import field, visit

from rj_studio_ai.livia_pg import agenda_chat, crm, memory, memory_extract, turn


@pytest.mark.parametrize(
    "body", ["Queria luzes discretas pra disfarçar os brancos", "pra suavizar a raiz"]
)
def test_goal_is_not_recipient(body):
    for check in (
        memory_extract.ambiguous,
        lambda text: agenda_chat._third_party(crm._plain(text)),
    ):
        assert not check(body)
        assert check(body + " e corte pra minha filha")
        assert check("Queria luzes pra minha filha")
        assert not check("Deixa que eu chamo vocês, não precisa entrar em contato.")


@pytest.mark.parametrize(
    "body",
    [
        "Queria algo mais claro",
        "Queria algo mais clarinho",
        "e + clarinha?",
        "igual mas um pouco suave",
    ],
)
def test_indirect(body):
    anchor = "Lembra do esmalte que eu usei?"
    history = [dict(role="user", content=anchor), dict(role="assistant", content="Violeta")]
    assert memory._episode_query(body, history) == anchor
    assert memory._episode_query(body, history[1:]) != anchor
    assert (
        memory._episode_query(
            body, [*history, dict(role="user", content="minha irmã queria um corte")]
        )
        != anchor
    )


@pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_SEMANTIC_TEST") != "1",
    reason="local PG with MiniLM",
)
def test_privacy_and_comparison(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    trace = []
    original = turn.run_turn

    def watch(**kwargs):
        trace.append(kwargs["facts"].get("care_context", {}))
        return original(**kwargs)

    monkeypatch.setattr(turn, "run_turn", watch)
    root = tmp_path / "memory51"
    with client(root) as c:
        d = Reception(c)
        d.setup(root, secrets.token_urlsafe(20))
        technique = field(d, "Técnica", "choice", options=["Fita", "Queratina"])
        ref, _ = d.send("Sou Nail Designer")
        with d.store._connect() as db:
            uid = crm.person(db, ref)
            assert db.execute("SELECT name FROM crm_contacts WHERE id=?", (uid,)).fetchone() == (
                "",
            )
        d.send("Sou Social Media", ref)
        with d.store._connect() as db:
            assert db.execute("SELECT name FROM crm_contacts WHERE id=?", (uid,)).fetchone() == (
                "",
            )
        from rj_studio_ai.livia_pg import crm_double

        with monkeypatch.context() as stub:
            stub.setattr(
                crm_double,
                "events",
                lambda body, edition: [
                    dict(
                        kind="introduction",
                        quote=body,
                        subject="self",
                        service=None,
                        when=None,
                        condition=None,
                    )
                ],
            )
            d.send("Sou Ana Lima", ref)
        d.send("Uso fita, aliás, troquei por queratina", ref)
        d.send("Prefiro de manhã", ref)
        d.send("Prefiro à tarde, mas é só essa semana", ref)
        with d.store._connect() as db:
            assert db.execute("SELECT name FROM crm_contacts WHERE id=?", (uid,)).fetchone() == (
                "Ana Lima",
            )
            assert memory.values(db, uid)[technique] == "Queratina"
            assert db.execute(
                "SELECT value FROM care_memory WHERE customer=? "
                "AND state='active' AND topic='period'",
                (uid,),
            ).fetchall() == [("de manhã",)]
        d.send("Não gosto mais de manhã", ref)
        with d.store._connect() as db:
            assert not db.execute(
                "SELECT 1 FROM care_memory WHERE customer=? AND allowed AND topic='period'", (uid,)
            ).fetchone()
            memory.seed(db, uid, "Manicure", "Esmalte goiaba", visit=visit(db, uid, "Manicure"))
            memory.seed(
                db, uid, "Manicure", "Segredo", allowed=False, visit=visit(db, uid, "Manicure")
            )
        for q in ("Lembra do esmalte que usei?", "Queria algo mais clarinho", "ou + escuro?"):
            _, reply = d.send(q, ref)
            assert "Esmalte goiaba" in reply, (q, trace[-1])
            assert "Segredo" not in str(trace[-1]) and "de manhã" not in str(trace[-1])
        with d.store._connect() as db:
            assert db.execute(
                "SELECT runs,failed FROM memory_usage WHERE purpose='search'"
            ).fetchone() == (3, 0)
