"""The accepted, scoped estimate may be remembered without restoring its authority."""

import os
import secrets
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, trace
from test_agenda_chat import Reception
from test_agenda_interruption53 import Pair, accepted
from test_agenda_pg import client
from test_agenda_team53 import fresh as isolated
from test_luna_review52 import reading, vote

from rj_studio_ai.livia_pg import crm52

fresh = isolated
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


@pytest.mark.parametrize("compare", [False, True, "balance"])
def test_estimate_requires_delivery_and_the_original_authority(fresh, monkeypatch, compare):
    monkeypatch.syspath_prepend(str(Path("checks/livia").resolve()))
    from catalog52 import configure

    root = fresh("history")
    pair = Pair(monkeypatch)
    capture = []
    project = crm52._baskets

    def observe(db, store, batch, inbound, args, **kw):
        project(db, store, batch, inbound, args, **kw)
        capture.append((batch, inbound, deepcopy(args)))

    monkeypatch.setattr(crm52, "_baskets", observe)
    with client(root) as c:
        key = configure(root, c, secrets.token_urlsafe(20))
        d = Reception(c)
        d.store = c.app.state.pumps[key].store
        begin = "Tenho quatrocentos reais. Pode perguntar quanto ficam as luzes só nas pontas?"
        pair.plan = reading(
            "Deixei a pergunta para a equipe.",
            agenda=None,
            events=[event("consultation", begin, "luzes", "Quanto só nas pontas?")],
        )
        pair.override[2] = vote("customer", "consultation", claims=[("operation", "consultation")])
        ref, _ = d.send(begin)
        (task,) = [t for t in d.state()["queue"]["items"] if t["kind"] == "technical"]
        d.post(
            "tasks",
            key=uuid4().hex,
            op="answer",
            id=task["id"],
            version=task["version"],
            answer="Apenas nas pontas, mediante avaliação presencial.",
            cents=36950,
        )
        pair.calls.clear()
        message = "Chegou o orçamento?"
        pair.plan = reading(
            "Só nas pontas, mediante avaliação presencial, a proposta é de R$ 369,50.",
            agenda=None,
            groups=[["luzes"]],
            events=[event("use_decision", message, "luzes")],
            quote_subject="self",
        )
        pair.override[2] = vote("customer", "prices", claims=[("price", "prices")])
        _, reply = d.send(message, ref)
        assert reply == pair.plan["message"] and len(accepted(d)) == 2
        assert "past_estimates" not in capture[-1][-1]["facts"]
        record, _, _, quote = trace(d)[-1]
        assert record["quote_binding"]["individual"] == {"luzes": 36950}
        pair.calls.clear()
        pair.override.clear()
        pair.plan = reading("Claro.", agenda=None)
        follow = "Posso pensar um pouco?"
        if compare:
            follow = "E quanto me sobra? Qual o preço se eu pedir só o corte?"
            pair.plan = reading(
                "Com o orçamento anterior de R$ 369,50, sobrariam R$ 30,50,"
                " dependendo da avaliação. O corte avulso custa R$ 95.",
                agenda=None,
                refs=["h0", "h3", "customer"],
                groups=[["luzes"], ["tesoura"]],
                quote_subject="self",
            )
            pair.override[2] = vote(
                "prices",
                "past_estimates",
                "h3",
                "h0",
                historical_only=True,
                claims=[("price", "prices"), ("customer_amount", "h0")],
                quoted=[0, 1],
                budget=dict(roles=["price", "balance", "price"], limit_cents=40000, reference="h0"),
            )
            if compare == "balance":
                pair.plan["message"] = "Sobrariam R$ 30,50. O corte avulso custa R$ 95."
                pair.override[2]["quoted"] = [1]
                pair.override[2]["budget"]["roles"] = ["balance", "price"]
        _, answer = d.send(follow, ref)
        assert answer == pair.plan["message"] and len(accepted(d)) == 3
        batch, inbound, args = capture[-1]
        stamp, delivered = args["timestamps"][-2:]
        assert args["facts"]["basket_sources"] == [(stamp, ["luzes"])]
        expected = [dict(stamp=stamp, delivered=delivered, service="luzes", cents=36950)]
        assert args["facts"].get("past_estimates") == expected
        assert "human_decision" not in pair.calls[0][1]
        assert pair.calls[0][1]["service:luzes"]["availability"] == "consult"
        outcome = trace(d)[-1][0]
        card = d.post("inspection", conversation=ref)
        assert not d.agenda()["visits"] and not card["tasks"]
        leads = {lead["name"]: (lead["stage"], lead["cents"]) for lead in card["leads"]}
        assert len(leads) == len(card["leads"])
        assert leads["Luzes"] == ("quoted", 36950)
        if compare:
            assert leads["Corte"] == ("quoted", 9500) and len(leads) == 2
            assert (
                len(pair.calls) == 2
                and pair.calls[1][1]["prices"][0]["historical_reference"] == "h3"
            )
            assert outcome["quote_binding"]["individual"] == {}
            assert set(outcome["quote_binding"]["leads"]) == {"tesoura"}
            assert [item["total"] for item in outcome["quote"]] == [9500]
            with d.store._connect() as db:
                assert db.execute(
                    "SELECT body->>'version' FROM crm_leads WHERE id=?",
                    (record["quote_binding"]["leads"]["luzes"][0],),
                ).fetchone() == (str(record["quote_binding"]["leads"]["luzes"][1] + 1),)
            return
        assert not outcome.get("quote_binding") and len(leads) == 1

        with d.store._connect() as db:

            def estimate(subject=batch, boundary=None, **override):
                sample = deepcopy(args) | override
                project(db, d.store, subject, inbound, sample, boundary=boundary)
                return sample["facts"].get("past_estimates")

            assert estimate() == expected
            assert not estimate(replace(batch, customer="different"))
            assert not estimate(replace(batch, prior={"blocked": ["*"]}))
            assert not estimate(replace(batch, prior={"pending": True}))
            assert not estimate(boundary=batch.now)
            assert not estimate(history=args["history"][::-1], timestamps=args["timestamps"][::-1])
            assert not estimate(history=args["history"][:-1])
            for remove in (-2, -1):
                changed = deepcopy(args["history"])
                changed[remove]["content"] += " alteração"
                assert not estimate(history=changed)
                assert not estimate(timestamps=[*args["timestamps"], args["timestamps"][remove]])
                times = args["timestamps"].copy()
                times[remove] = None
                assert not estimate(timestamps=times)
            for sql, params in [
                ("UPDATE outbound_deliveries SET status_conflict=1", ()),
                ("DELETE FROM crm_receipts WHERE actor='system:quote'", ()),
                ("UPDATE crm_receipts SET digest='alterado' WHERE actor='system:quote'", ()),
                (
                    "UPDATE private_turns SET details="
                    "(details::jsonb-'estimate_revision')::text WHERE inbound=?",
                    (quote,),
                ),
                ("UPDATE private_turns SET version=version+1 WHERE inbound=?", (quote,)),
                ("UPDATE private_turns SET control=control+1 WHERE inbound=?", (quote,)),
                (
                    "UPDATE message_processing SET automation_revision=automation_revision+1 "
                    "WHERE inbound_message_id=?",
                    (inbound,),
                ),
                ("UPDATE agenda_control SET manager='reassigned@example.test'", ()),
                (
                    "UPDATE care_tasks SET body=jsonb_set(body,'{version}','99') WHERE id=?",
                    (task["id"],),
                ),
                (
                    "UPDATE care_tasks SET body=jsonb_set(body,'{expires}',"
                    "to_jsonb(now()-interval '1 hour')) WHERE id=?",
                    (task["id"],),
                ),
                (
                    "UPDATE crm_leads SET body=jsonb_set(body,'{version}','99') WHERE customer=?",
                    (batch.customer,),
                ),
            ]:
                with db._db.transaction(force_rollback=True):
                    assert db.execute(sql, params).rowcount
                    assert not estimate(), sql
            assert estimate() == expected
