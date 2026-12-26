"""I. Individual assessment with a changed request, no model or contact outside the lab."""

import os
import secrets
from pathlib import Path
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, trace
from test_agenda_chat import Reception
from test_agenda_interruption53 import Pair, accepted
from test_agenda_pg import client
from test_luna_review52 import reading, vote

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG")


@pytest.mark.parametrize("source", ["prices", "human_decision"])
def test_individual_answer_reaches_customer_and_follows_correction(tmp_path, monkeypatch, source):
    monkeypatch.syspath_prepend(str(Path("checks/livia").resolve()))
    from catalog52 import configure

    root = tmp_path / "personal"
    pair = Pair(monkeypatch)
    with client(root) as c:
        key = configure(root, c, secrets.token_urlsafe(20))
        d = Reception(c)
        d.store = c.app.state.pumps[key].store

        def ask(message, q, ref=None):
            pair.calls.clear()
            pair.plan = reading(
                "Vou deixar essa pergunta com a profissional.",
                agenda=None,
                events=[event("consultation", message, "luzes", q)],
            )
            pair.override[2] = vote(
                "customer", "consultation", claims=[("operation", "consultation")]
            )
            ref, reply = d.send(message, ref)
            assert reply == pair.plan["message"]
            (task,) = [
                t
                for t in d.state()["queue"]["items"]
                if t["kind"] == "technical" and t["status"] == "open"
            ]
            assert task["action"] == q
            return ref, dict(
                key=uuid4().hex,
                op="answer",
                id=task["id"],
                version=task["version"],
                answer="O orçamento é condicionado à avaliação presencial.",
                cents=29850,
            )

        ref, original = ask(
            "Estou insegura com as luzes, pode perguntar se precisa mexer na raiz?",
            "Qual o valor com raiz?",
        )
        ref, updated = ask(
            "Mudei, só nas pontas. Confere assim?", "Qual o valor apenas nas pontas?", ref
        )
        assert (
            original["id"] == updated["id"]
            and c.post("/api/tasks", json=original).status_code == 409
        )
        d.post("tasks", **updated)
        assert len(accepted(d)) == 2
        pair.calls.clear()
        msg = "E aí, quanto ficou?"
        pair.plan = reading(
            "Só nas pontas, o orçamento é R$ 298,50 e depende da avaliação presencial.",
            agenda=None,
            groups=[["luzes"]],
            events=[event("use_decision", msg, "luzes")],
        )
        pair.override[2] = vote("customer", source, claims=[("price", source)])
        ref, reply = d.send(msg, ref)
        assert pair.calls[0][1]["human_decision"]["question"] == "Qual o valor apenas nas pontas?"
        assert reply == pair.plan["message"] and len(accepted(d)) == 3
        assert not d.agenda()["visits"]
        record = d.post("inspection", conversation=ref)
        assert not record["tasks"]
        assert trace(d)[-1][0]["quote"][0]["total"] == 29850
        (lead,) = record["leads"]
        assert (lead["name"], lead["stage"], lead["cents"]) == ("Luzes", "quoted", 29850)
        assert trace(d)[-1][0]["quote_binding"]["individual"] == {"luzes": 29850}
        pair.calls.clear()
        pair.override.clear()
        pair.plan = reading("Tudo bem.", agenda=None)
        d.send("Obrigada, vou pensar.", ref)
        assert "human_decision" not in pair.calls[0][1]
        assert pair.calls[0][1]["service:luzes"]["availability"] == "consult"
        assert not d.agenda()["visits"]


@pytest.mark.parametrize("kind,confirmed", [("field", True), ("revoke", True), ("field", False)])
def test_field_removal_requires_explicit_verification(tmp_path, monkeypatch, kind, confirmed):
    from test_agenda52 import setup
    from test_memory_pg import field

    root = tmp_path / "removal"
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        key = field(d, "Peso", "number", unit="g")
        msg = "Anota só meu peso de 181,5 g."
        entry = dict(event("field", msg, value="181,5"), field=key)
        pair.plan = reading("Anotei.", agenda=None, events=[entry])
        pair.override[2] = vote("customer", claims=[("operation", "field_updates")])
        ref, reply = d.send(msg)
        assert reply and d.post("inspection", conversation=ref)["memory"][key] == "181,5"
        pair.calls.clear()
        msg = "Retira o peso da minha ficha." if confirmed else "Como consulto meu cadastro?"
        pair.plan = reading(
            "Vou retirar o dado.", agenda=None, events=[dict(event(kind, msg), field=key)]
        )
        pair.override[2] = vote("customer", "care_context", removals_confirmed=confirmed)
        ref, reply = d.send(msg, ref, hold=not confirmed)
        assert bool(reply) == confirmed
        assert pair.calls[1][1]["field_removals"] == [key]
        assert (key not in d.post("inspection", conversation=ref)["memory"]) == confirmed
        with d.store._connect() as db:
            assert db.execute(
                "SELECT allowed,state FROM care_memory WHERE topic=?", (key,)
            ).fetchall() == [(False, "inactive") if confirmed else (True, "active")]


def test_quote_ownership_is_not_guessed_and_current_authorization_is_bound(tmp_path, monkeypatch):
    from test_agenda52 import SERVICES, request, setup, tomorrow

    root = tmp_path / "pricing"
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        pair.plan = reading("R$ 75.", groups=[SERVICES], quote_subject="other", agenda=None)
        pair.override[2] = vote("customer", "prices", claims=[("price", "prices")])
        ref, _ = d.send("Quanto minha tia pagaria pelos dois?")
        assert not d.post("inspection", conversation=ref)["leads"]
        pair.plan["quote_subject"] = "self"
        pair.calls.clear()
        d.send("E eu?", ref)
        assert {i["cents"] for i in d.post("inspection", conversation=ref)["leads"]} == {4500, 3000}
        pair.calls.clear()
        pair.plan = reading(agenda=request("slots", day=tomorrow(d), start="14:00"))
        pair.override.clear()
        pair.override[4] = vote(
            "result",
            "prices",
            claims=[
                ("availability", "result"),
                ("price", "service:f-23"),
                ("price", "service:f-82"),
            ],
        )
        pair.reply = "Tenho às 14h, os dois ficam R$ 75."
        d.send("E amanhã às duas?", ref)
        assert pair.calls[2][1]["prices"][0]["total_cents"] == 7500
        (offer,) = trace(d)[-1][1]["shown"]
        msg = "Sim, reserve. Sou Flora Martins."
        pair.calls.clear()
        pair.plan = reading(
            agenda=request("book", consent="customer", services=[], offer=offer),
            events=[event("introduction", msg, value="Flora Martins")],
        )
        pair.override[4] = vote("result", claims=[("operation", "result")])
        pair.reply = "Ficou marcado."
        d.send(msg, ref)
        assert pair.calls[1][1]["reading"]["agenda"]["consent"] == msg
        assert len(d.agenda()["visits"]) == 1


def test_withdraw_technical_question_stops_decision_without_appointment_or_field_change(
    tmp_path, monkeypatch
):
    from test_agenda52 import setup

    root = tmp_path / "withdraw"
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        msg = "Pode ver se a profissional atende com alongamento?"
        pair.plan = reading(
            agenda=None, events=[event("consultation", msg, "f-23", "É possível com alongamento?")]
        )
        pair.reply = "Deixei a pergunta com a equipe."
        pair.override[4] = vote("customer", "consultation", claims=[("operation", "consultation")])
        ref, reply = d.send(msg)
        assert reply == pair.reply

        def task():
            return next(t for t in d.state()["queue"]["items"] if t["kind"] == "technical")

        original = task()
        assert original["canAnswer"]
        pair.calls.clear()
        pair.override.clear()
        msg = "Desisti da pedicure. Não preciso mais daquela avaliação."
        pair.plan = reading(
            "Retirei o pedido de avaliação.",
            agenda=None,
            events=[event(k, msg, "f-23") for k in ("withdraw", "revoke")],
        )
        pair.override[2] = vote(
            "customer", "pending_consultation", claims=[("operation", "withdraw_consultation")]
        )
        ref, reply = d.send(msg, ref)
        assert reply == pair.plan["message"]
        projection = pair.calls[1][1]
        assert (
            projection["withdraw_consultation"]
            == projection["pending_consultation"]
            == {"service": "f-23", "version": original["version"]}
        )
        assert projection["before_send"]["effects"] == ["withdraw_consultation"]
        assert "field_removals" not in projection
        current = task()
        assert current["id"] == original["id"] and current["status"] == "cancelled"
        assert not current["canAnswer"] and current["version"] == original["version"] + 1
        stale = dict(
            op="answer",
            key=uuid4().hex,
            id=original["id"],
            version=original["version"],
            answer="Tudo bem.",
        )
        assert c.post("/api/tasks", json=stale).status_code == 409
        assert not d.agenda()["visits"]
        assert not d.post("inspection", conversation=ref)["tasks"]
