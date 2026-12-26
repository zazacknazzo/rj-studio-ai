"""Contraprovas PG de J e E. A fronteira substituída é a resposta do provedor."""

import os
from datetime import date, timedelta
from uuid import uuid4

import pytest
from test_agenda52 import SERVICES, event, request, setup, tomorrow, trace
from test_agenda_interruption53 import INTRO, YES, Pair, accepted, count, one, wait_for
from test_agenda_team53 import fresh as isolated
from test_agenda_team53 import panel
from test_luna_review52 import reading, vote

fresh = isolated
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def plan(pair, message, **extra):
    pair.calls.clear()
    pair.override.clear()
    pair.plan = reading(message, **extra)


def later(day):
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def returns(d):
    items = d.state()["queue"]["items"]
    tasks = [item for item in items if item["kind"] == "return" and item["status"] == "open"]
    sql = count(
        d, "SELECT body FROM care_tasks WHERE body->>'kind'='return' AND body->>'status'='open'"
    )
    assert {r[0]["id"] for r in sql} == {t["id"] for t in tasks}
    return tasks


def inspect_chat(d, ref):
    info = d.post("inspection", conversation=ref)
    assert not info["calls"]
    assert all(t["delivery"] == "accepted" for t in info["turns"])
    return info


def test_j_return(fresh, monkeypatch):
    pair = Pair(monkeypatch)
    root = fresh("retorno")
    with panel(root, capture=True) as c:
        d = setup(c, root)
        day = tomorrow(d)
        plan(pair, "Quando decidir, me chama por aqui.", agenda=None)
        ref, _ = d.send("Sobre o pé eu mesma volto a falar com vocês.")
        assert not returns(d)
        tasks = []
        for text, when, time in [
            ("Mudou aqui. Me chama amanhã às 15h10 sobre o pé.", day, "15:10"),
            ("Amanhã não, me chamem depois de amanhã às 17h35.", later(day), "17:35"),
        ]:
            callback = dict(event("callback", text, "f-23", time), when=when)
            plan(pair, "Deixei anotado o pedido de retorno.", agenda=None, events=[callback])
            pair.override[2] = vote("callback", claims=[("callback_record", "callback")])
            d.post(
                "action",
                action="customer",
                operation=uuid4().hex,
                id=ref,
                admission=d.state()["admission"],
                text=text,
            )
            wait_for(lambda: len(accepted(d)) == len(tasks) + 2)
            before = inspect_chat(d, ref)
            row = trace(d)[-1][0]
            assert row["callback_plan"] == [dict(service="f-23", due=when, preferred_time=time)]
            (task,) = returns(d)
            assert task["due"] == when and time in task["action"]
            immediate = [t["action"] for t in before["tasks"] if t["kind"] == "return"]
            assert immediate == [task["action"]]
            tasks.append(task["id"])
            (customer,) = c.get("/api/crm").json()["customers"]
            (lead,) = customer["leads"]
            assert lead["stage"] == "requested" and lead["due"] == when
            assert lead["callbackPreferredTime"] == time
        assert tasks[0] != tasks[1]
        text = "Desisti. Podem tirar da lista, não me chamem mais sobre o pé."
        plan(pair, "Tudo bem, deixo com você.", agenda=None, events=[event("refuse", text, "f-23")])
        d.send(text, ref)
        assert not returns(d)
        assert not d.agenda()["visits"] and len(accepted(d)) == 4
        assert not inspect_chat(d, ref)["pending"]


def test_j_external(fresh, monkeypatch):
    pair = Pair(monkeypatch)
    root = fresh("externo")
    with panel(root, capture=True) as c:
        d = setup(c, root)
        day = tomorrow(d)
        ref = None
        for i, (text, services, when, period, desired, response) in enumerate(
            [
                (
                    "Pede pra conferirem pé e mão amanhã à tarde.",
                    SERVICES,
                    day,
                    "à tarde",
                    "Pedicure · Manicure",
                    "Deixei o pedido para a equipe conferir os horários.",
                ),
                (
                    "Troca o pedido, por favor. Só mão, depois de amanhã às 16h.",
                    ["f-82"],
                    later(day),
                    "16h",
                    "Manicure",
                    "Atualizei o pedido. O horário ainda depende de confirmação.",
                ),
            ]
        ):
            order = dict(
                subject="self",
                authorization="given",
                services=services,
                day=when,
                period=period,
                professional=None,
                consent=text,
            )
            plan(pair, response, intake=order)
            pair.override[2] = vote(
                "intake_change",
                "capabilities",
                order_matches=True,
                claims=[("operation", "intake_change"), ("no_booking", "capabilities")],
            )
            if ref is None:
                command = dict(
                    action="customer",
                    operation=uuid4().hex,
                    external_request=True,
                    admission=d.state()["admission"],
                    text=text,
                )
                ref = d.post("action", **command)["opened"]
                wait_for(
                    lambda: accepted(d) or (trace(d) and trace(d)[-1][0]["status"] != "approved")
                )
            else:
                d.send(text, ref)
            assert accepted(d)[-1] == (response,), trace(d)
            assert len(pair.calls) == 2
            change = pair.calls[1][1]["intake_change"]
            assert change["mode"] == ("replace" if i else "create") and not change["booking"]
            if i:
                assert change["previous"]["preferred_day"] == day
            info = inspect_chat(d, ref)
            assert info["pending"] == [desired, when, period, None]
            assert not info["visits"] and not d.agenda()["visits"]
            assert count(
                d,
                "SELECT state,desired_service,preferred_day,preferred_time "
                "FROM appointment_intakes",
            ) == [("handoff", desired, when, period)]
            assert not returns(d)
            queue = d.state()["queue"]
            assert queue["count"] == 1
            (task,) = [t for t in queue["items"] if t["status"] == "open"]
            assert task["kind"] == "intake"
            display_day = date.fromisoformat(when).strftime("%d/%m/%Y")
            assert all(v in task["action"] for v in (desired, display_day, period))
            if not i:
                original = task
                d.post(
                    "tasks",
                    op="assign",
                    id=task["id"],
                    version=task["version"],
                    key=uuid4().hex,
                    owner="Recepção",
                )
            else:
                assert task["id"] == original["id"] and task["owner"] == "Recepção"
                assert "Pedicure" not in task["action"]
                assert date.fromisoformat(day).strftime("%d/%m/%Y") not in task["action"]
                assert task["version"] > original["version"] + 1
                stale = dict(
                    op="done", id=task["id"], version=original["version"] + 1, key=uuid4().hex
                )
                assert c.post("/api/tasks", json=stale).status_code == 409
            assert all(t["authority"] == "external" for t in info["turns"])

        # The laboratory can finish checking availability. It has no authority
        # to close a provider episode or to mark a reservation as confirmed.
        done = dict(op="done", id=task["id"], version=task["version"], key=uuid4().hex)
        d.post("tasks", **done)
        assert d.state()["queue"]["count"] == 0
        assert inspect_chat(d, ref)["pending"] == ["Manicure", later(day), "16h", None]
        confirm = "Pede de novo pra conferirem a mão depois de amanhã às 16h."
        plan(pair, "Pedi uma nova conferência.", intake=dict(order, consent=confirm))
        pair.override[2] = vote(
            "intake_change", order_matches=True, claims=[("operation", "intake_change")]
        )
        d.send(confirm, ref)
        d.post("tasks", **done)
        (reopened,) = d.state()["queue"]["items"]
        assert reopened["status"] == "open" and reopened["version"] > task["version"]
        assert not reopened["owner"] and reopened["id"] == task["id"]
        assert not d.agenda()["visits"] and not returns(d)
        assert count(d, "SELECT count(*) FROM appointment_intakes") == [(1,)]


def test_e_j_authorization(fresh, monkeypatch):
    pair = Pair(monkeypatch)
    root = fresh("veto")
    with panel(root, capture=True) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        text = "Só reserva se rolar metade do preço. Sou Viviane Ramos. Quanto tempo leva só o pé?"
        job = dict(pair.plan["agenda"], consent=text)
        plan(pair, "", agenda=job, events=[event("introduction", text, value="Viviane Ramos")])
        pair.override[2] = vote(
            "customer", issue="Pedido condicionado a desconto sem aprovação.", authorized=False
        )
        pair.reply = (
            "A pedicure leva 45 minutos. Não consigo garantir esse desconto, então não reservei."
        )
        pair.override[4] = vote("service:f-23", "customer", claims=[("fact", "service:f-23")])
        d.send(text, ref)
        assert accepted(d)[-1] == (pair.reply,)
        row = trace(d)[-1][0]
        assert row["effects_denied"] and row["status"] == "approved"
        assert [stage for stage, _, _ in pair.calls] == [
            "reading52",
            "audit52",
            "answer52",
            "audit52",
        ]
        for _, data, _ in pair.calls[2:]:
            assert data["effects_denied"] and not data.get("result")
            assert not data["reading"].get("agenda") and not data["reading"]["events"]
        assert not returns(d) and not d.agenda()["visits"] and not inspect_chat(d, ref)["pending"]
        assert not count(d, "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'")
        (customer,) = c.get("/api/crm").json()["customers"]
        assert "Viviane" not in (customer.get("name") or "")
        plan(pair, "", agenda=request("slots", day=tomorrow(d), start="14:00"))
        pair.reply = "Tem horário para as duas às 14h."
        pair.override[4] = vote("result", claims=[("availability", "result")])
        d.send("Pode ser pelo preço normal. Ainda tem amanhã às duas pra pé e mão?", ref)
        (choice,) = trace(d)[-1][1]["shown"]
        assert not d.agenda()["visits"]
        plan(
            pair, "", agenda=request("book", services=[], offer=choice, consent=YES), events=[INTRO]
        )
        pair.reply = "Reservei pé e mão para as 14h."
        pair.override[4] = vote("result", claims=[("operation", "result")])
        d.send(YES, ref)
        assert accepted(d)[-1] == (pair.reply,)
        one(d)
        assert len(inspect_chat(d, ref)["visits"]) == 1
        assert not returns(d)


def test_e_condition_retained_despite_bad_vote(fresh, monkeypatch):
    pair = Pair(monkeypatch)
    root = fresh("condicao")
    with panel(root, capture=True) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        text = "Se aceitarem o cupom do shopping, reserva. Quanto tempo leva a mão?"
        job = dict(pair.plan["agenda"], consent=text, condition="Se aceitarem o cupom do shopping")
        plan(pair, "", agenda=job)
        pair.override[2] = vote("customer", authorized=True)
        pair.reply = "A manicure leva 30 minutos. Não reservei, preciso conferir o cupom."
        pair.override[4] = vote(
            "service:f-82", "result", claims=[("fact", "service:f-82"), ("no_booking", "result")]
        )
        d.send(text, ref)
        assert accepted(d)[-1] == (pair.reply,)
        assert pair.calls[2][1]["result"]["kind"] == "not_authorized"
        assert not d.agenda()["visits"] and not inspect_chat(d, ref)["pending"]
        assert not returns(d)
        assert not count(d, "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'")
