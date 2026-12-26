"""Paired price comparisons, option identity, decisions and receiving a correction."""

import os
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import SERVICES, client, event, request, setup, tomorrow
from test_agenda52 import exchange as script
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company

from rj_studio_ai.livia_pg import team_review

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")
exchange, box, crm_company = script, inbox, company


def test_comparison_to_single_offer(tmp_path, exchange):
    root = tmp_path / "alternatives"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        compare = exchange(
            d,
            "Eu sou Renata Neves. Pés e mãos, ou só mãos?",
            groups=[SERVICES, [SERVICES[1]]],
            events=[event("introduction", "Renata Neves", value="Renata Neves")],
            reply="Juntas ficam R$ 75, só as mãos R$ 30.",
        )
        assert len(compare.row["quote"]) == 2
        pick = exchange(
            d,
            "Prefiro a segunda, vê amanhã às 14.",
            compare.ref,
            job=request("slots", day=day, start="14:00", services=["@1"]),
            reply="Tenho às 14h com a Oriana.",
        )
        assert not d.agenda()["visits"]
        assert pick.row["reading"]["agenda"]["services"] == [SERVICES[1]]
        assert pick.proof["options"][0]["finish"] == "14:30"
        yes = "Pode reservar pra mim."
        saved = exchange(
            d,
            yes,
            compare.ref,
            job=request("book", consent=yes, offer=pick.state["shown"][0], services=[]),
            reply="Reservei a manicure às 14h.",
        )
        assert saved.proof["completed"] == "book"
        (visit,) = d.agenda()["visits"]
        assert visit["start"] == 840 and visit["end"] == 870
        assert [x["service"] for x in visit["items"]] == [SERVICES[1]]
        check = exchange(d, "Ficou para quando?", compare.ref, reply="Amanhã às 14h.")
        assert check.context["last_operation"]["delivery_confirmed"]
        # The fixture accepts an output without any claim on the receipt.
        assert not check.context["last_operation"]["receipt_reported"]
        assert any(
            t["kind"] == "communication" and "sem menção" in t["action"]
            for t in d.state()["queue"]["items"]
        )


def test_human_answer_scoped_to_first_new_turn_and_current_request(box):
    def ask(question):
        incoming = box.receive(
            "Pode perguntar à profissional.", change("consultation", "hair", value=question)
        )
        incoming["consultation"] = dict(service="hair", question=question)
        result = box.apply()
        (item,) = [
            t
            for t in box.desk.state()["queue"]["items"]
            if t["kind"] == "technical" and t["status"] == "open"
        ]
        assert item["id"] == result["crm"]["consultation"]
        assert item["action"] == question and item["owner"]
        return dict(
            id=item["id"],
            version=item["version"],
            op="answer",
            key=uuid4().hex,
            answer="Podemos avaliar no salão antes de começar.",
            cents=28000,
        )

    box.receive("Queria tirar uma dúvida.")
    box.row.update(status="review", final=None)
    assert box.apply()["crm"]["hold"]
    first = ask("É viável preservar a raiz?")
    box.turn("Quero rever o pedido.")
    assert box.desk.client.post("/api/tasks", json=first).status_code == 409
    second = ask("Qual o valor aprovado sem mexer na raiz?")
    assert second["id"] == first["id"]
    box.desk.post("tasks", **second)
    box.desk.post("tasks", **second)
    assert not box.callbacks()
    box.receive("E a avaliação?", change("use_decision", "hair"))
    decision = box.args["facts"]["human_decision"]
    assert decision["cents"] == 28000 and not box.callbacks()
    box.apply()
    box.turn("Outra coisa.")
    assert "human_decision" not in box.args["facts"]
    with pytest.raises(ValueError, match="decision"):
        from rj_studio_ai.livia_pg.crm52 import Event

        mismatch = Event.model_validate(dict(change("use_decision", "cut"), quote="Mudei."))
        team_review.scope([mismatch], {"service:cut": {}, "human_decision": decision})
