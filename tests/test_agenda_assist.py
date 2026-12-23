"""Captured private operator journey, including concurrent writes and ambiguous confirmations."""

import json
import os
import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
from test_agenda_chat import Reception

from rj_studio_ai.livia_pg import assist, crm, memory
from rj_studio_ai.livia_pg.app import ORIGIN, create_app

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_assisted_reception(tmp_path, monkeypatch):
    root = tmp_path / "private"
    with TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    ) as client:
        desk = Reception(client)
        desk.setup(root, secrets.token_urlsafe(18))
        ref = assist.seed(
            desk.store,
            "Consegue me retornar hoje sobre a manutenção?",
            since=20,
            history=("Queria tirar uma dúvida.", "Claro, pode me contar."),
        )
        photo = assist.seed(desk.store, "[Foto] Ficou assim")
        closed = assist.seed(desk.store, "Tem horário?", since=1441)
        stopped = assist.seed(desk.store, "PARE")
        human = assist.seed(desk.store, "Quero falar com uma pessoa")
        veto = assist.seed(desk.store, "Consegue me ajudar com a manutenção?")
        with desk.store._connect() as db:
            db.execute(
                """INSERT INTO private_turns
                   SELECT m.id,?,1,1,?,NULL FROM messages m
                   JOIN conversation_operation_ids i USING(conversation_id) WHERE i.opaque_id=?""",
                (
                    uuid4().hex,
                    json.dumps(
                        dict(
                            status="review",
                            source="simulation",
                            stages=[dict(attempted=True)] * 4,
                            final=None,
                        )
                    ),
                    veto,
                ),
            )

        def chat(ref=ref):
            return next(c for c in desk.state()["chats"] if c["id"] == ref)

        def command(action, ref=ref, **fields):
            return dict(
                action=action, id=ref, review=chat(ref)["review"], operation=uuid4().hex, **fields
            )

        def stale(cmd):
            assert client.post("/api/action", json=cmd).status_code == 409

        assert not chat(photo)["suggestion"]
        assert not chat(human)["suggestion"]
        assert not chat(veto)["suggestion"]
        desk.send("Posso passar amanhã?", veto, hold=True)
        assert chat(veto)["suggestion"]
        assert chat(closed)["reply_mode"] == "window"
        assert chat(stopped)["reply_mode"] == "optout"
        assert chat()["reply_mode"] == "take"
        preview = chat()["suggestion"]
        assert "manutenção" in preview["text"] and not chat()["can_reply"]
        with monkeypatch.context() as patch:
            patch.setattr(assist, "_simulated", lambda *_: pytest.fail("duplicate simulation"))
            assert chat()["suggestion"] == preview
        stale(command("manual", text=preview["text"]))
        first = command("take")
        stale_other = command("take")
        desk.post("action", **first)
        stale(stale_other)
        assert chat()["can_reply"] and chat()["suggestion"] == preview
        send = command("manual", text=preview["text"])
        with desk.store._connect() as db:
            person = crm.person(db, ref)
            assert person
            memory.seed(db, person, "Situação atual", "Já retirou", kind="temporary", days_ago=0)
        stale(send)
        assert chat()["suggestion"]["revision"] != preview["revision"]
        assert "avaliar" in chat()["suggestion"]["text"]
        send = command("manual", text=chat()["suggestion"]["text"])
        desk.post(
            "action",
            action="customer",
            operation=uuid4().hex,
            id=ref,
            text="Agora é outro serviço.",
            admission=desk.state()["admission"],
        )
        stale(send)
        send = command("manual", text="Certo. Qual serviço?")

        def captured(cmd):
            result = client.post("/api/action/check", json=cmd)
            assert result.status_code == 200
            return result.json()["captured"]

        assert not captured(send)
        for _ in range(2):
            desk.post("action", **send)
        assert captured(send)
        assert not captured(dict(send, id=photo))
        assert not captured(dict(send, operation=uuid4().hex))
        assert not captured(dict(send, text="Outra resposta"))
        stale(dict(send, text="Outra resposta"))
        assert sum(m["author"] == "Você" for m in chat()["messages"]) == 2
        assert len(chat(photo)["messages"]) == 1
        assert not chat()["suggestion"] and chat()["action"] == "resolve"
        desk.post("action", **command("resolve"))
        assert chat()["control"] == "human" and chat()["action"] == "release"
        desk.post("action", **command("release", confirmed=True))
        assert chat()["control"] == "auto"
        assert len(chat()["messages"]) == 5
