"""The operator can check every result in the same capture installation."""

import json
import os
import secrets
from datetime import date, timedelta
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import setup
from test_agenda_pg import client

from rj_studio_ai.livia_pg.simulation import Simulator

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG")


def test_isolated_authority_is_immutable_for_the_conversation(tmp_path, monkeypatch):
    from time import sleep

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    message = "Pede pro pessoal ver essas duas pra mim sábado à tarde."
    day = (date.today() + timedelta(days=2)).isoformat()
    plan = dict(
        subject="self",
        authorization="given",
        services=["f-23", "f-82"],
        day=day,
        period="à tarde",
        consent=message,
        professional=None,
    )
    stages = []

    def exchange(self, request):
        self.store.reserve()
        wire = json.loads(request.content)
        data = json.loads(wire["input"][0]["content"])
        stages.append(data["capabilities"]["agenda"])
        if wire["text"]["format"]["name"] == "reading52":
            first = len(stages) == 1
            answer = dict(
                refs=["customer"],
                events=[],
                groups=[],
                shown=[],
                message="Vou deixar o pedido para conferência." if first else "Até mais!",
            )
            if stages[-1] == "external":
                answer.update(intake=plan if first else None)
            else:
                answer.update(agenda=None)
        else:
            refs = ["customer"] + (["intake"] if data.get("intake") else [])
            answer = dict(
                coherent=True,
                order_matches=True if data.get("intake") else None,
                authorized=True,
                contact=True,
                claims=[],
                references=refs,
                issue=None,
                approved=True,
            )
        return self.response(json.dumps(answer))

    monkeypatch.setattr(Simulator, "exchange", exchange)
    root = tmp_path / "isolated"
    password = secrets.token_urlsafe(20)
    with client(root) as c:
        desk = setup(c, root, password)
        initial = desk.post("inspection", conversation=None)
        assert initial["conversations"] == [] and not initial["calls"]
        command = dict(
            action="customer",
            operation=uuid4().hex,
            external_request=True,
            admission=initial["admission"],
            text=message,
        )
        ref = desk.post("action", **command)["opened"]
        for _ in range(100):
            result = desk.post("inspection", conversation=ref)
            if result["turns"][-1]["reply"]:
                break
            sleep(0.1)
        assert result["pending"] == ["Pedicure · Manicure", day, "à tarde", None], result
        assert result["turns"][0]["delivery"] == "accepted" and not result["visits"]
        assert c.post("/api/action", json=command).status_code == 409
    with client(root) as c:
        from test_agenda_chat import Reception

        desk = Reception(c)
        desk.login("recepcao@local.test", password)
        desk.send("obrigada!", ref)
        internal, _ = desk.send("valeu")
        assert not desk.post("inspection", conversation=internal)["pending"]
        assert desk.post("inspection", conversation=ref)["pending"]
        assert stages == ["external"] * 4 + ["internal"] * 2
        assert not desk.agenda()["visits"]
