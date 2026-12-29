"""From a mandatory intervention to one operator reply on a signed local channel."""

import os
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_luna_owner54 import setup
from test_luna_review52 import reading
from test_owner_return50 import action, chat, wire
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as isolated

from rj_studio_ai.livia_local.state import INTERVENTION_LABEL

salon = isolated


@pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated database and signed channel",
)
@pytest.mark.parametrize("salon", ["owner"], indirect=True)
def test_priority_alert_reaches_reception_and_only_a_person_replies(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch, operator_replies=True)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())
    body = "Preciso conversar diretamente com alguém da recepção."
    event = dict(
        kind="handoff",
        subject="self",
        quote=body,
        service=None,
        field=None,
        value=None,
        when=None,
        condition=None,
    )
    lab.answers.append(("reading52", reading("Vou avisar.", agenda=None, events=[event])))
    for _ in range(2):
        assert post(lab, A, "desk-human", body) == 204
        drain(lab, 1)
    assert len(lab.calls) == 1 and not lab.sent
    queue = lab.operator.get("/api/state").json()["queue"]["items"]
    assert (
        len(queue) == 1 and queue[0]["urgent"] and queue[0]["reason"].startswith(INTERVENTION_LABEL)
    )
    previous = chat(lab)
    action(lab, previous, "take")
    current = chat(lab)
    assert current["can_reply"]
    reply = "Oi, aqui é a Bia da recepção. Pode falar."
    form = dict(**wire(current), operation=uuid4().hex, confirmed=True, text=reply)
    assert lab.operator.post("/api/real/inbox/reply", json=form).status_code == 200
    answered = chat(lab)
    assert answered["messages"][-1]["author"] == "Equipe"
    assert not answered["resume_pending"]
    action(lab, answered, "return", 409)
    action(lab, answered, "resolve")
    action(lab, chat(lab), "return")
    drain(lab, 1)
    assert len(lab.calls) == 1
    assert [m["text"]["body"] for m in lab.sent] == [reply]
    (closed,) = lab.operator.get("/api/state").json()["queue"]["items"]
    assert closed["id"] == queue[0]["id"] and closed["status"] == "done"


def test_completion_requires_same_episode_and_a_verified_human_reply():
    from rj_studio_ai.livia_pg.tasks import _answered_intervention

    class Episodes:
        def execute(self, query, args):
            assert "active=0" in query and "released_at IS NOT NULL" in query
            assert args == ("channel",)
            return self

        def fetchone(self):
            return ("2027-01-01T00:00:00+00:00", "2027-01-01T00:01:00+00:00")

    db = Episodes()
    task = dict(kind="chat", reason=INTERVENTION_LABEL, source="chat:channel:1798761600000")
    msg = dict(author="Equipe", at=1798761601000, delivery="accepted")
    chat_state = dict(id="channel", messages=[msg])
    assert _answered_intervention(db, task, chat_state)
    for bad in (
        dict(author="Lívia"),
        dict(at=1798761599000),
        dict(at=1798761680000),
        dict(incident=True),
        dict(delivery="unknown"),
        dict(delivery="failed"),
    ):
        assert not _answered_intervention(db, task, dict(chat_state, messages=[dict(msg, **bad)]))
    assert not _answered_intervention(db, task, dict(chat_state, pending=True))
    assert not _answered_intervention(
        db, dict(task, source="chat:channel:1798761600001"), chat_state
    )
