"""Individual desk sessions on two disposable companies. No transport I/O."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_pg import (
    CLIENT,
    MANAGER,
    OTHER,
    PRO,
    READER,
    client,
    get,
    item,
    login,
    post,
)
from test_agenda_pg import (
    company as fixture,
)

from rj_studio_ai.livia_pg import assist

company = fixture
pytestmark = pytest.mark.skipif(
    os.environ.get("LIVIA_PG_TEST") != "1", reason="requires disposable PostgreSQL"
)
A = "bia@agenda.test"
B = "dani@agenda.test"


def test_desk_shifts_scopes_and_revocation(company):
    root, pwd, (hair, nail), day, key = company
    with client(root) as c:
        login(c, *(root / "admin.txt").read_text().splitlines())
        admin = dict(c.headers)
        for email in [A, B]:
            c.post(
                "/api/admin/user",
                json=dict(email=email, password=pwd, role="operator", company=key, active=True),
            ).raise_for_status()
        manager = login(c, MANAGER, pwd)
        rights = [dict(staff=hair, read=True, write=True, fit=False, block=False)]
        post(c, "grant", 403, email=OTHER, reception=True, rights=rights)
        post(c, "grant", 403, email=READER, reception=True, rights=rights)
        for email in (PRO, READER, A, B):
            post(c, "grant", email=email, reception=email in (A, B), rights=rights)
        store = c.app.state.pumps[key].store
        ref = assist.seed(store, "Como funciona a manutenção?", since=15)
        post(c, "visit", day=day, items=[item(nail, 600, "nail")], customer=CLIENT, note="RESTRITA")

        def state(headers):
            r = c.get("/api/state", headers=headers)
            r.raise_for_status()
            return r.json()

        def chat(headers):
            (row,) = state(headers)["chats"]
            assert ref == row["id"]
            return row

        def act(headers, action, expected=200, review=None, **extra):
            form = dict(
                id=ref,
                operation=uuid4().hex,
                action=action,
                review=review or chat(headers)["review"],
                **extra,
            )
            result = c.post("/api/action", json=form, headers=headers)
            assert result.status_code == expected, result.text[:200]

        for email in [PRO, READER]:
            account = login(c, email, pwd)
            assert state(account)["restricted"]
            assert c.get("/api/crm").status_code == 403
            assert not get(c)["visits"]
        assert not state(login(c, OTHER, pwd))["queue"]["items"]

        a, b = login(c, A, pwd), login(c, B, pwd)
        second_tab = login(c, A, pwd)
        data = state(a)
        assert data["reception"] and data["queue"]["me"] == A
        assert not ({"budget", "integrations", "reviews", "draftRevision"} & set(data))
        assert set(data["queue"]["operators"]) == {MANAGER, A, B}
        assert "RESTRITA" not in str(data)
        assert c.get("/api/config").status_code == 403
        assert (
            c.post(
                "/api/crm",
                json=dict(
                    op="field", key=uuid4().hex, name="Privado", type="text", purpose="Arquivo"
                ),
            ).status_code
            == 403
        )
        assert c.post("/api/diagnosis", json=dict(ticket=uuid4().hex)).status_code == 403
        assert c.post("/api/inbox", json=dict(view="all")).status_code == 403
        post(c, "grant", 403, email=A, reception=True, rights=rights)
        post(c, "block", 403, staff=hair, day=day, start=540, end=560, reason="Pausa")
        (person,) = [p for p in data["queue"]["crm"]["customers"] if p["conversation"] == ref]
        c.post(
            "/api/crm",
            json=dict(
                op="profile",
                id=person["id"],
                version=person["version"],
                key=uuid4().hex,
                name="Carol Dias",
                note="Aguarda avaliação",
            ),
        ).raise_for_status()
        assert not get(c)["visits"]
        post(c, "visit", 403, day=day, customer=person["id"], items=[item(nail, 660, "nail")])
        row = post(c, "visit", day=day, customer=person["id"], items=[item(hair, 660)])
        assert not row["manager"] and row["reception"] and "accounts" not in row
        assert len(row["staff"]) == 1 and len(row["visits"]) == 1
        task = next(t for t in state(a)["queue"]["items"] if t["customer"] == person["id"])

        def assign(owner):
            return c.post(
                "/api/tasks",
                headers=a,
                json=dict(
                    op="assign",
                    id=task["id"],
                    key=uuid4().hex,
                    owner=owner,
                    version=task["version"],
                ),
            )

        assert assign(OTHER).status_code == 422
        assert assign(PRO).status_code == 422
        assign(B).raise_for_status()
        assert state(b)["queue"]["items"][0]["owner"] == B
        first = chat(a)
        assert first["suggestion"] and not first["can_reply"]
        rev = first["review"]

        def simultaneous(headers):
            return c.post(
                "/api/action",
                json=dict(action="take", id=ref, operation=uuid4().hex, review=rev),
                headers=headers,
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(simultaneous, [a, second_tab])) == [200, 409]
        act(a, "manual", text="Tem foto de referência?")
        assert chat(b)["reply_mode"] == "other"
        act(b, "manual", 409, text="Outra mensagem.")
        act(b, "resolve", 409)
        act(b, "take", 409, confirmed=True)
        check = chat(a)
        transfer = dict(conversation=ref, review=check["review"], operation=uuid4().hex, owner=B)
        assert (
            c.post("/api/tasks/transfer", json=dict(transfer, owner=OTHER), headers=a).status_code
            == 403
        )
        c.post("/api/tasks/transfer", json=transfer, headers=a).raise_for_status()
        assert chat(b)["can_reply"]
        act(a, "manual", 409, review=check["review"], text="Mensagem antiga")
        assert chat(manager)["recover"]
        act(manager, "take", 409)
        act(manager, "take", confirmed=True)
        assert not chat(b)["can_reply"]
        act(manager, "resolve")
        assert chat(manager)["control"] == "human"
        act(manager, "release", confirmed=True)
        assert chat(manager)["control"] == "auto"

        c.headers.update(manager)
        post(c, "grant", email=A, version=1, reception=False, rights=[])
        for old in (a, second_tab):
            assert state(old)["restricted"]
            assert c.get("/api/crm", headers=old).status_code == 403
            assert c.post("/api/tasks/transfer", json=transfer, headers=old).status_code == 403
        assert A not in state(b)["queue"]["operators"]
        account = next(
            u for u in c.get("/api/admin", headers=admin).json()["users"] if u["email"] == B
        )
        c.post(
            "/api/admin/user", json=dict(account, active=False), headers=admin
        ).raise_for_status()
        assert c.get("/api/state", headers=b).status_code == 401
        assert B not in state(manager)["queue"]["operators"]
        demo_trial = c.post(
            "/api/action",
            headers=manager,
            json=dict(
                action="customer",
                operation=uuid4().hex,
                draft_revision=store.profile.revision,
                admission=state(manager)["admission"],
                text="RASCUNHO PRIVATIVO",
            ),
        )
        demo_trial.raise_for_status()
        hidden = demo_trial.json()["opened"]
        post(c, "grant", email=A, version=2, reception=True, rights=rights)
        assert "RASCUNHO PRIVATIVO" not in str(state(a))
        assert (
            c.post(
                "/api/action",
                headers=a,
                json=dict(
                    action="customer",
                    id=hidden,
                    text="Teste",
                    admission=state(a)["admission"],
                    operation=uuid4().hex,
                ),
            ).status_code
            == 403
        )
        fresh = c.post(
            "/api/action",
            headers=a,
            json=dict(
                action="customer", text="Oi", admission=state(a)["admission"], operation=uuid4().hex
            ),
        )
        fresh.raise_for_status()
        assert fresh.json()["opened"] in [m["id"] for m in fresh.json()["chats"]]
