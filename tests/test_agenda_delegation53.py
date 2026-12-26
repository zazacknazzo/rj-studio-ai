"""Two active logins, a technical decision and a real grant change on disposable PostgreSQL."""

import os
from datetime import date, timedelta
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_pg import MANAGER, PRO, login, post
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company

box, crm_company = inbox, company
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_only_the_assigned_person_can_release_a_decision(box, crm_company):
    c = box.desk.client
    _, password, _, _, _ = crm_company
    operator = login(c, PRO, password)
    manager = login(c, MANAGER, password)
    post(c, "grant", email=PRO, reception=True, rights=[])

    def ask(text):
        row = box.receive("Pode consultar a equipe.", change("consultation", "hair", value=text))
        row["consultation"] = dict(service="hair", question=text)
        box.apply()

    def task(actor=manager):
        view = c.get("/api/state", headers=actor)
        view.raise_for_status()
        (item,) = [t for t in view.json()["queue"]["items"] if t["kind"] == "technical"]
        return item

    def act(actor, item, op, expected, **extra):
        body = dict(op=op, id=item["id"], key=uuid4().hex, version=item["version"], **extra)
        result = c.post("/api/tasks", headers=actor, json=body)
        assert result.status_code == expected, (op, result.text[:180])
        return body

    ask("Podemos preservar a raiz?")
    original = task()
    due = (date.fromisoformat(original["due"]) + timedelta(days=1)).isoformat()
    reply = dict(answer="A avaliação pode ser feita no salão.", cents=24000)
    assert original["owner"] == MANAGER
    act(operator, original, "assign", 403, owner=PRO)
    act(operator, original, "later", 403, due=due, owner=PRO)
    act(operator, original, "done", 403)
    act(operator, original, "answer", 403, **reply)
    for owner in ("", "Recepção"):
        act(manager, original, "assign", 422, owner=owner)
    assert not task(operator)["canManage"] and not task(operator)["canAnswer"]
    assert task()["version"] == original["version"]
    act(manager, original, "assign", 200, owner=PRO)
    assigned = task(operator)
    assert assigned["canAnswer"] and assigned["canManage"]
    assert task()["canManage"] and not task()["canAnswer"]
    act(manager, assigned, "answer", 403, **reply)
    act(operator, original, "answer", 409, **reply)
    act(operator, assigned, "answer", 200, **reply)
    released = task()
    assert released["status"] == "done"
    assert released["decision"]["cents"] == reply["cents"]

    ask("E com outro comprimento?")
    changed = task()
    assert changed["id"] == original["id"] and changed["owner"] == MANAGER
    assert "decision" not in changed and changed["status"] == "open"
    (past,) = [h for h in changed["history"] if "decision" in h]
    assert past["actor"] == PRO and past["decision"] == released["decision"]
    act(operator, changed, "answer", 403, **reply)
    box.receive("Já tem uma posição?")
    assert "human_decision" not in box.args["facts"]


def test_regrant_does_not_reinstate_prior_authority(box, crm_company):
    c = box.desk.client
    _, password, _, _, _ = crm_company
    operator = login(c, PRO, password)
    login(c, MANAGER, password)
    post(c, "grant", email=PRO, reception=True, rights=[])
    row = box.receive("Consulte para mim.", change("consultation", "hair", value="É viável?"))
    row["consultation"] = dict(service="hair", question="É viável?")
    box.apply()

    def current():
        (item,) = [t for t in box.desk.state()["queue"]["items"] if t["kind"] == "technical"]
        return item

    def delegate(item):
        box.desk.post(
            "tasks", op="assign", id=item["id"], owner=PRO, key=uuid4().hex, version=item["version"]
        )
        return current()

    assigned = delegate(current())
    body = dict(
        op="answer", id=assigned["id"], key=uuid4().hex, version=assigned["version"], answer="Sim."
    )
    post(c, "grant", email=PRO, version=1, reception=False, rights=[])
    assert c.post("/api/tasks", headers=operator, json=body).status_code == 403
    # No intervening queue refresh. A new grant to the same account is not the old grant.
    post(c, "grant", email=PRO, version=2, reception=True, rights=[])
    assert c.post("/api/tasks", headers=operator, json=body).status_code == 409
    restored = current()
    assert restored["owner"] == MANAGER and restored["version"] > assigned["version"]
    assert restored["status"] == "open" and "decision" not in restored
    assigned = delegate(restored)
    post(c, "grant", email=PRO, version=3, reception=False, rights=[])
    restored = current()
    assert restored["owner"] == MANAGER and restored["canAnswer"]
    assert restored["version"] > assigned["version"]


def test_conversation_transfer_is_not_a_decision_grant(box, crm_company):
    c = box.desk.client
    _, password, _, _, _ = crm_company
    operator = login(c, PRO, password)
    login(c, MANAGER, password)
    post(c, "grant", email=PRO, reception=True, rights=[])
    row = box.receive("Pode conferir?", change("consultation", "hair", value="Avaliar os fios?"))
    row["consultation"] = dict(service="hair", question="Avaliar os fios?")
    box.apply()
    (chat,) = box.desk.state()["chats"]
    box.desk.post("action", action="take", id=box.ref, operation=uuid4().hex, review=chat["review"])
    (chat,) = box.desk.state()["chats"]
    assert chat["transferable"]
    box.desk.post(
        "tasks/transfer",
        conversation=box.ref,
        operation=uuid4().hex,
        review=chat["review"],
        owner=PRO,
    )
    view = c.get("/api/state", headers=operator).json()
    assert view["chats"][0]["can_reply"]
    (task,) = [t for t in view["queue"]["items"] if t["kind"] == "technical"]
    assert task["owner"] == MANAGER and not task["canManage"] and not task["canAnswer"]
    body = dict(op="answer", id=task["id"], key=uuid4().hex, version=task["version"], answer="Sim.")
    assert c.post("/api/tasks", headers=operator, json=body).status_code == 403


def test_revoked_scope_drops_a_previously_released_answer(box, crm_company):
    c = box.desk.client
    _, password, _, _, _ = crm_company
    operator = login(c, PRO, password)
    login(c, MANAGER, password)
    post(c, "grant", email=PRO, reception=True, rights=[])
    row = box.receive("Consulte.", change("consultation", "hair", value="É viável?"))
    row["consultation"] = dict(service="hair", question="É viável?")
    box.apply()

    def task():
        (item,) = [t for t in box.desk.state()["queue"]["items"] if t["kind"] == "technical"]
        return item

    first = task()
    box.desk.post(
        "tasks", op="assign", id=first["id"], owner=PRO, key=uuid4().hex, version=first["version"]
    )
    delegated = task()
    body = dict(
        op="answer",
        id=first["id"],
        key=uuid4().hex,
        version=delegated["version"],
        answer="Sim.",
        cents=15300,
    )
    assert c.post("/api/tasks", headers=operator, json=body).status_code == 200
    post(c, "grant", email=PRO, version=1, reception=False, rights=[])
    post(c, "grant", email=PRO, version=2, reception=True, rights=[])
    box.receive("Qual o valor?")
    assert "human_decision" not in box.args["facts"]
