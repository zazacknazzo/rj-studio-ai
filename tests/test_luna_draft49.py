"""The connected reception can use a suggestion until its source is withdrawn."""

import os
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_luna_assistance import enable
from test_luna_channel import adapter
from test_luna_desk49 import api
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as base

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated PG and workerd only",
)


@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_assisted_turn_tied_to_connected_receipt(salon):
    lab = salon
    calls = adapter(lab, "ok")
    enable(lab)
    api(
        lab,
        "agenda",
        op="grant",
        key=uuid4().hex,
        email="bia@aurora.test",
        reception=True,
        rights=[],
    )
    for uid, text in (("one", "Quero falar com uma pessoa"), ("two", "Prefiro de manhã")):
        assert post(lab, A, uid, text) == 204
        drain(lab, 1)
    assert not calls and not lab.sent
    login(lab.panel, "bia@aurora.test", lab.password)

    def chat():
        data = api(lab)
        assert data["reception"] and data["connectedCare"]
        return data["chats"][0]

    conversation = chat()
    ref = conversation["id"]
    assert conversation["suggestible"] and not conversation["can_reply"]
    assert api(lab, "real/inbox/suggest", cursor=conversation["review"], conversation=ref) == {
        "ready": True
    }
    assert len(calls) == 2 and "de manhã" in str(calls[0]["input"])
    conversation = chat()
    draft = conversation["suggestion"]
    assert draft and not conversation["can_reply"]
    api(
        lab,
        "real/inbox/action",
        cursor=conversation["review"],
        conversation=ref,
        action="take",
        confirmed=True,
        operation=uuid4().hex,
    )
    conversation = chat()
    assert conversation["can_reply"] and conversation["suggestion"] == draft
    customer = conversation["customer"]
    memory = api(lab, "memory/" + customer)["memories"][0]
    api(
        lab,
        "memory",
        customer=customer,
        action="delete",
        id=memory["id"],
        version=memory["version"],
    )
    fresh = chat()
    assert not fresh["suggestion"] and not fresh["suggestible"]
    for cursor in (conversation["review"], fresh["review"]):
        response = lab.panel.post(
            "/api/real/inbox/reply",
            json=dict(
                cursor=cursor,
                conversation=ref,
                suggestion_revision=draft["revision"],
                confirmed=True,
                text=draft["text"],
                operation=uuid4().hex,
            ),
        )
        assert response.status_code == 409
    assert not lab.sent and lab.state.store.witness.command("status")["models"] == 2
