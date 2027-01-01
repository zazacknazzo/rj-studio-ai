"""One salon, the same signed channel and booking through all changes."""

import json
import os
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from tribel_lab import Model, flush, isolated, line_fixture, operating  # noqa: F401

from rj_studio_ai.tribel import dispatch, observe

pytestmark = [isolated, pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")]


def test_two_services_remove_only_one_move_then_cancel_once(line):
    with operating(line) as (key, user, admin, authority, run):
        model = Model()
        engine = dispatch.Dispatcher(run, fixture=model.transport)

        def agenda():
            return line.web.request("agenda", user)

        today = date.fromisoformat(agenda()["today"])
        first = today + timedelta(days=1)
        second = first + timedelta(days=1)
        events = []

        def send(texts, words, *, action=None, **details):
            if action:
                model.plan(action, **details)
            model.write(words)
            calls = len(model.seen)
            previous = len(line.sent)
            for text in texts:
                i = len(events)
                fields = dict(text=text, event=f"event{i}", identity=f"message{i}", wamid=f"wa{i}")
                events.append(fields)
                for _ in range(2):
                    line.emit(key, **fields)
            flush(line, key)
            assert engine.process(key) == "accepted"
            assert not model.actions and len(model.seen) - calls == (3 if action else 2)
            assert len(line.sent) == previous + 1 and line.sent[-1]["text"]["body"] == words
            review = json.loads(model.seen[-1]["input"])
            assert review["context"]["messages"] == texts and review["proposed"] == words
            assert review["command"] == (action or "confirmation")
            assert review["tool"]["proposal"] == bool(action)
            for _ in range(2):
                line.emit(
                    key,
                    kind="message.updated",
                    identity=line.last,
                    changes={"status": "read"},
                    event=f"read{previous}",
                    wamid=f"delivery{previous}",
                )
            return review["tool"]

        offer = send(
            [
                "Sou Lua Monte. Posso agendar a avaliação e o retorno com Lia?",
                "Amanhã às 9 a avaliação",
                "e o retorno às 10.",
            ],
            "Lua, posso marcar a avaliação às 9h e o retorno às 10h, "
            f"com Lia em {first:%d/%m}, a R$ 120 cada?",
            action="book",
            day=first.isoformat(),
            name="Lua Monte",
            items=[
                dict(staff="p1", service="s1", start=540),
                dict(staff="p1", service="s2", start=600),
            ],
        )
        assert "09:00" in offer["facts"] and "10:00" in offer["facts"]
        assert not agenda()["customers"] and not agenda()["visits"]
        assert send(["Sim"], "Ficaram marcados com a Lia, às 9h e às 10h.")["effect"] == "book"
        (person,) = agenda()["customers"]
        (booked,) = agenda()["visits"]
        assert booked["customer"] == person["id"] and booked["origin"] == "WhatsApp"
        assert booked["status"] == "confirmed" and booked["day"] == first.isoformat()
        assert [(v["service"], v["start"], v["end"], v["cents"]) for v in booked["items"]] == [
            ("av1", 540, 600, 12000),
            ("ret", 600, 630, 12000),
        ]
        partial = send(
            ["Tire só a avaliação, sem mexer no retorno."],
            "Fica só o retorno das 10h. Para retirar a avaliação, responda CONFIRMO RETIRADA.",
            action="remove",
            visit="v1",
            service="s1",
        )
        assert "CONFIRMO RETIRADA" in partial["facts"] and "Retorno às 10:00" in partial["facts"]
        assert agenda()["visits"] == [booked]
        assert (
            send(["Confirmo retirada"], "Retirei a avaliação e mantive o retorno às 10h.")["effect"]
            == "remove"
        )
        (kept,) = agenda()["visits"]
        assert kept["id"] == booked["id"] and kept["items"] == booked["items"][1:]
        assert (kept["start"], kept["end"], kept["day"]) == (600, 630, first.isoformat())

        move = send(
            ["Pode mudar o retorno para depois de amanhã às 11?"],
            f"Posso mudar seu retorno com Lia para {second:%d/%m} às 11h, por R$ 120?",
            action="move",
            visit="v1",
            day=second.isoformat(),
            items=[dict(staff="p1", service="s2", start=660)],
        )
        assert "11:00" in move["facts"] and second.strftime("%d/%m/%Y") in move["facts"]
        assert agenda()["visits"] == [kept]
        assert (
            send(["Pode confirmar"], "Mudei o retorno para as 11h do dia combinado.")["effect"]
            == "move"
        )
        (moved,) = agenda()["visits"]
        assert moved["id"] == booked["id"] and moved["day"] == second.isoformat()
        assert (moved["start"], moved["end"]) == (660, 690)
        assert [(v["service"], v["staff"], v["cents"]) for v in moved["items"]] == [
            ("ret", kept["items"][0]["staff"], 12000)
        ]

        cancel = send(
            ["Vou precisar cancelar o retorno também."],
            "Para cancelar todo o retorno das 11h, responda CONFIRMO CANCELAMENTO.",
            action="cancel",
            visit="v1",
        )
        assert "CONFIRMO CANCELAMENTO" in cancel["facts"] and "11:00" in cancel["facts"]
        assert agenda()["visits"] == [moved]
        assert send(["Confirmo cancelamento"], "Cancelei a visita das 11h.")["effect"] == "cancel"
        (last,) = agenda()["visits"]
        assert last["id"] == booked["id"] and last["items"] == moved["items"]
        assert last["status"] == "cancelled" and last["day"] == moved["day"]
        assert last["customer"] == person["id"]
        assert len(last["history"]) == 4 and len(agenda()["customers"]) == 1
        for fields in reversed(events):
            line.emit(key, **fields)
        flush(line, key)
        assert engine.process(key) == "idle" and agenda()["visits"] == [last]
        assert len(model.seen) == 20 and len(line.sent) == 8
        assert observe.scan_business(line.store, key)
        panel = line.web.request("tribel", admin)
        metrics = panel["statistics"][0]
        assert metrics["visits"] == 0 and metrics["contacts"] == 1
        assert metrics["service"] == line.web.request("reports", user)["service"]
        report = metrics["service"]
        assert report["accepted"] == report["read"] == report["sample"] == 8
        assert report["incoming"] == 10 and not report["waiting"]
        assert {k: v["sample"] for k, v in report["by_class"].items()} == {
            "request": 4,
            "decision": 4,
        }
        assert "Lua Monte" not in str(panel)
        state = authority.runtime.command(key, "status")
        assert state["active"] and not state["pending"]
        assert state["committed"] == panel["usage"][0]["settled_microbrl"] == 20 * 180
