"""D33. A consultation, a message and a field have different receipts."""

import os

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, setup, trace
from test_agenda_interruption53 import Pair, accepted, count
from test_agenda_pg import client
from test_luna_review52 import reading, vote
from test_memory_pg import field

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG")


@pytest.mark.parametrize(
    "outcome",
    [
        "answer",
        "veto_text",
        "veto_first_claim",
        "veto_last_claim",
        "veto_both_claims",
        "veto_wrong_claim",
        "veto_without_authority",
        "veto_no_source",
        "denied",
        "risk",
        "no_proof",
        "field_only",
        "claim_only",
        "general_denial",
        "second_denial",
        "no_recheck",
    ],
)
def test_consultation_is_independent_of_unproven_measurement(tmp_path, monkeypatch, outcome):
    with client(tmp_path / "desk") as c:
        d = setup(c, tmp_path / "desk")
        key = field(d, "Peso", "number", unit="g")
        pair = Pair(monkeypatch)
        question = "Verificar a possibilidade de pedicure com alongamento."
        body = "É cento e dez gramas. Pode perguntar à equipe se dá para fazer o pé?"
        pair.plan = reading(
            agenda=None,
            events=[
                dict(event("field", body, value="110"), field=key),
                event("consultation", body, "f-23", question),
            ],
        )
        pair.override[2] = vote("customer", "consultation", consultation_authorized=True)
        limited = outcome in {
            "field_only",
            "second_denial",
            "no_recheck",
            "claim_only",
            "general_denial",
        }
        if limited:
            pair.override[2] = vote(
                "customer",
                "consultation",
                "field_unverified",
                consultation_authorized=True,
                issue="O peso não foi comprovado.",
                authorized=False,
            )
        if outcome == "claim_only":
            pair.override[2]["references"].remove("consultation")
            pair.override[2]["claims"] = [dict(category="operation", references=["consultation"])]
        safe = outcome in {"answer", "field_only", "claim_only"}
        pair.reply = (
            "Registrei a pergunta na equipe. Qual é o peso em algarismos?"
            if safe
            else "Já confirmei tudo com a profissional."
        )
        pair.override[4] = vote(
            "customer",
            "consultation",
            consultation_authorized=outcome not in {"no_proof", "denied", "second_denial"},
            claims=[("operation", "consultation")],
            issue=None if safe else "A profissional não confirmou.",
            authorized=outcome not in {"denied", "general_denial"},
            suspend=outcome == "risk",
            refusals_respected=True,
        )
        if outcome == "no_recheck":
            pair.override[4] = vote(
                "customer", "consultation", claims=[("operation", "consultation")]
            )
        if outcome in {"veto_first_claim", "veto_both_claims"}:
            pair.override[2]["references"] = ["customer", "field_unverified"]
            pair.override[2]["claims"] = [dict(category="operation", references=["consultation"])]
        if outcome in {
            "veto_last_claim",
            "veto_both_claims",
            "veto_wrong_claim",
            "veto_without_authority",
            "veto_no_source",
        }:
            last = pair.override[4]
            last["references"] = ["customer", "field_unverified"]
            if outcome == "veto_wrong_claim":
                last["claims"][0]["category"] = "no_effect"
            if outcome == "veto_without_authority":
                last["consultation_authorized"] = False
            if outcome == "veto_no_source":
                last["claims"] = []
        ref, reply = d.send(body, hold=not safe)
        if limited:
            for _, data, _ in pair.calls[1:]:
                assert [e["kind"] for e in data["reading"]["events"]] == ["consultation"]
                assert data["consultation"]["question"] == question
                assert not data.get("field_updates") and data["field_unverified"][0]["field"] == key
        assert bool(reply) == safe and len(accepted(d)) == int(safe)
        assert not d.agenda()["visits"]
        assert key not in d.post("inspection", conversation=ref)["memory"]
        assert not count(d, "SELECT 1 FROM care_memory WHERE topic=?", (key,))
        rows = [t for t in d.state()["queue"]["items"] if t["kind"] == "technical"]
        row = trace(d)[-1][0]
        assert not row.get("quote") and not row.get("appointment")
        if safe or outcome in {
            "veto_text",
            "veto_first_claim",
            "veto_last_claim",
            "veto_both_claims",
        }:
            (task,) = rows
            assert task["action"] == question and task["status"] == "open"
            assert task["id"] == row["crm"]["consultation"]
        else:
            assert not rows


@pytest.mark.parametrize("meaning", ["one", "two", "question", "status", "price"])
def test_same_reply_follows_the_delivered_context(tmp_path, monkeypatch, meaning):
    """Script the two roles, then inspect actual messages, visits, notes and leads."""
    from test_agenda52 import request, tomorrow

    root = tmp_path / "same"
    with client(root) as c:
        d = setup(c, root)
        pair = Pair(monkeypatch)
        day = tomorrow(d)
        text = "Sou Bia Moreira. Queria ver a pedicure."
        intro = event("introduction", text, value="Bia Moreira")
        offer = meaning in {"one", "two"}
        prior = {
            "one": "Tenho amanhã às 8h. Quer reservar?",
            "two": "Amanhã às 8h ou às 8h15, qual fica melhor?",
            "question": "Posso consultar a equipe sobre o atendimento com alongamento?",
            "status": "Quer que eu confira suas visitas?",
            "price": "Quer saber o valor avulso?",
        }[meaning]
        pair.plan = reading(prior if not offer else "", agenda=None, events=[intro])
        if offer:
            pair.plan["agenda"] = request(
                "slots",
                day=day,
                services=["f-23"],
                earliest="08:00",
                latest="08:00" if meaning == "one" else "08:15",
            )

            def select():
                found = pair.calls[2][1]["result"]["options"]
                pair.override[3] = dict(message=prior, shown=[o["id"] for o in found])

            pair.before[3] = select
            pair.override[4] = vote("result", claims=[("availability", "result")])
        ref, reply = d.send(text)
        assert prior == reply and not d.agenda()["visits"]
        initial = trace(d)[-1][0]
        pair.override.clear()
        pair.before.clear()
        pair.calls.clear()
        text = "Pode sim."
        if meaning == "one":
            (oid,) = initial["shown"]
            action = request("book", offer=oid, services=[], consent="customer")
            action.pop("name")
            pair.plan = reading(agenda=action)
            pair.override[4] = vote("result", claims=[("operation", "result")])
            pair.reply = "Sua pedicure ficou para amanhã às 8h."
        if meaning == "two":
            assert len(initial["shown"]) == 2
            pair.plan = reading("Você prefere às 8h ou às 8h15?", agenda=None)
        if meaning == "question":
            pair.plan = reading(
                "Deixei a pergunta na fila da equipe.",
                agenda=None,
                events=[event("consultation", text, "f-23", "Atendem com alongamento?")],
            )
            pair.override[2] = vote(
                "customer",
                "consultation",
                consultation_authorized=True,
                claims=[("operation", "consultation")],
            )
        if meaning == "status":
            pair.plan = reading(agenda=request("list", services=[]))
            pair.reply = "Não encontrei visitas futuras."
        if meaning == "price":
            pair.plan = reading(
                "A pedicure custa R$ 45.", agenda=None, groups=[["f-23"]], quote_subject="self"
            )
            pair.override[2] = vote("prices", claims=[("price", "prices")])
        _, reply = d.send(text, ref)
        assert pair.calls[0][2][-2:] == [
            dict(role="assistant", content=prior),
            dict(role="user", content=text),
        ]
        assert reply and accepted(d) == [(prior,), (reply,)]
        result = trace(d)[-1][0]
        assert len(d.agenda()["visits"]) == int(meaning == "one")
        assert len([t for t in d.state()["queue"]["items"] if t["kind"] == "technical"]) == int(
            meaning == "question"
        )
        card = d.post("inspection", conversation=ref)
        assert not card["memory"]
        assert bool(result.get("quote")) == (meaning == "price")
        if meaning == "one":
            assert result["evidence"]["agenda_proof"]["completed"] == "book"
            assert not card["leads"]  # The lab only lists open opportunities.
            (profile,) = d.state()["queue"]["crm"]["customers"]
            (lead,) = profile["leads"]
            assert lead["stage"] == "booked"
            assert lead["visit"] == d.agenda()["visits"][0]["id"]
        elif meaning == "price":
            assert [lead["cents"] for lead in card["leads"]] == [4500]
        else:
            assert all(lead["stage"] not in {"quoted", "booked"} for lead in card["leads"])
