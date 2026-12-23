"""Browser API, captured conversation and real company PostgreSQL in the Agenda demo."""

import os
import secrets
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import CLIENT, MANAGER, OTHER, PRO, READER, client, login, post
from test_agenda_pg import company as pg_company

from rj_studio_ai.livia_pg import agenda_chat, crm

crm_company = pg_company

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def read(c):
    response = c.get("/api/crm")
    response.raise_for_status()
    return response.json()


def write(c, op, code=200, **body):
    body.setdefault("key", uuid4().hex)
    response = c.post("/api/crm", json=dict(op=op, **body))
    assert response.status_code == code, response.text[:500]
    return response.json()


def test_oi_declared_name_quote_booking_restart(tmp_path):
    root = tmp_path / "crm"
    password = secrets.token_urlsafe(18)
    with client(root) as c:
        demo = Reception(c)
        demo.setup(root, password)
        chat, _ = demo.send("Oi")
        (first,) = read(c)["customers"]
        assert first["provisional"] and first["name"] == "" and not first["leads"]
        assert first["conversation"] == chat and not demo.agenda()["customers"]
        demo.send("Meu nome é Eliane Silva", chat)
        demo.send("Quanto custa o corte?", chat)
        (row,) = read(c)["customers"]
        assert row["name"] == "Eliane Silva" and row["id"] == first["id"]
        (lead,) = row["leads"]
        assert (lead["stage"], lead["cents"]) == ("quoted", 9000)
        demo.send("Corte amanhã às 13h", chat)
        # Internal data can change in another tab without invalidating the time offered.
        write(c, "profile", id=row["id"], version=row["version"], note="Somente equipe")
        _, reply = demo.send("A primeira", chat)
        assert "confirmado" in reply
        (saved,) = read(c)["customers"]
        assert not saved["provisional"] and saved["note"] == "Somente equipe"
        assert saved["id"] == first["id"] == demo.agenda()["visits"][0]["customer"]
        assert saved["leads"][0]["stage"] == "booked"
        assert saved["leads"][0]["visit"] == demo.agenda()["visits"][0]["id"]
    with client(root) as c:
        demo = Reception(c)
        demo.login("recepcao@local.test", password)
        assert "13h00" in demo.send("Meus horários", chat)[1]
        assert read(c)["customers"] == [saved]
        assert len(demo.agenda()["visits"]) == 1
        # Recheck the same receipt across a profile edit, then an identity edit.
        store = next(iter(c.app.state.pumps.values())).store
        with store._connect() as db:
            receipt = db.execute(
                "SELECT inbound FROM agenda_dialog WHERE state->>'receipt' IS NOT NULL LIMIT 1"
            ).fetchone()[0]
            assert agenda_chat.current_delivery(db, receipt)
        other = write(c, "profile", id=saved["id"], version=saved["version"], note="Conferido")
        with store._connect() as db:
            assert agenda_chat.current_delivery(db, receipt)
        write(
            c,
            "profile",
            id=saved["id"],
            version=other["customers"][0]["version"],
            name="Eliane Souza",
        )
        with store._connect() as db:
            assert not agenda_chat.current_delivery(db, receipt)


def test_company_fields_leads_and_versioned_privacy(crm_company):
    root, password, (staff, _), day, key = crm_company
    with client(root) as c:
        login(c, MANAGER, password)
        store = c.app.state.pumps[key].store
        customer = post(c, "customer", **CLIENT)["result"]["id"]
        birthday = dict(
            name="Aniversário",
            type="birthday",
            purpose="Oferecer cortesia",
            visibility="care",
            use=True,
            fill=True,
            ask=True,
        )
        field = write(c, "field", **birthday)["result"]["id"]
        internal = write(c, "field", name="Cor da ficha", type="text", purpose="Arquivo")["result"][
            "id"
        ]
        write(c, "field", 422, name="Interno", type="text", purpose="Restrito", ask=True)
        data = dict(id=customer, version=1, summary="Resumo reservado", note="Nota reservada")
        write(c, "profile", 422, **data, values={field: "30/02"})
        profile = write(c, "profile", **data, values={field: "29/02", internal: "Azul"})[
            "customers"
        ][0]
        assert profile["values"] == {field: "29/02", internal: "Azul"}
        assert profile["agendaVersion"] == 1
        write(c, "profile", 409, **data)
        with store._connect() as db:
            context = str(crm.context(db, customer))
            assert "29/02" in context and "Azul" not in context and "reservad" not in context
        write(c, "field", id=field, version=1, **dict(birthday, use=False, ask=False))
        with store._connect() as db:
            assert "29/02" not in str(crm.context(db, customer))
        lead = dict(
            customer=customer,
            service="cut",
            stage="requested",
            action="Retornar de tarde",
            due=day,
            key=uuid4().hex,
        )
        result = write(c, "lead", **lead)
        assert result == write(c, "lead", **lead)
        write(c, "lead", 409, **dict(lead, stage="interest"))
        write(c, "lead", customer=customer, service="hair", stage="quoted", cents=34000)
        write(c, "lead", 422, customer=customer, service="hair", stage="interest")
        visit = post(
            c,
            "visit",
            day=day,
            customer=customer,
            items=[dict(staff=staff, service="cut", start=790)],
        )["visits"][0]
        # Advance the fixture beyond the end of the visit to exercise actual outcomes.
        with store._connect() as db:
            db.execute(
                """UPDATE agenda_records
                SET body=jsonb_set(body,'{day}',to_jsonb((current_date-1)::text))
                WHERE kind='visits' AND id=?""",
                (visit["id"],),
            )
        for i, status in enumerate(("missed", "done", "cancelled"), 1):
            post(c, "status", id=visit["id"], version=i, status=status)
            leads = read(c)["customers"][0]["leads"]
            assert [x["stage"] for x in leads] == ["quoted", status]
            assert not leads[1]["action"] and not leads[1]["due"]
        for member in (PRO, READER):
            login(c, member, password)
            assert c.get("/api/crm").status_code == 403
            write(c, "profile", 403, **data)
        login(c, OTHER, password)
        post(c, "customer", **CLIENT)
        other = read(c)
        assert not other["fields"] and other["customers"][0]["id"] != customer
        assert "reservad" not in str(other)
        write(c, "profile", 403, **data)


@pytest.mark.parametrize("operation", ["cancel", "reassign"])
def test_new_callback_survives_changes_to_previous_visit(crm_company, operation):
    root, password, (staff, _), day, _ = crm_company
    with client(root) as c:
        login(c, MANAGER, password)
        original = post(c, "customer", **CLIENT)["result"]["id"]
        write(c, "lead", customer=original, service="cut", stage="interest")
        booking = dict(day=day, items=[dict(staff=staff, service="cut", start=790)])
        visit = post(c, "visit", customer=original, **booking)["visits"][0]
        new = write(
            c,
            "lead",
            customer=original,
            service="cut",
            stage="requested",
            action="Ligar sobre outro corte",
            due=day,
        )["customers"][0]["leads"][0]
        (task,) = Reception(c).state()["queue"]["items"]
        if operation == "cancel":
            post(c, "status", id=visit["id"], version=1, status="cancelled")
        else:
            other = post(c, "customer", **dict(CLIENT, name="Renata Luz"))["result"]["id"]
            post(c, "visit", id=visit["id"], version=1, customer=other, **booking)
        cards = {row["id"]: row for row in read(c)["customers"]}
        fresh, previous = cards[original]["leads"]
        assert fresh == new and not fresh["visit"]
        assert previous["stage"] == ("cancelled" if operation == "cancel" else "lost")
        assert Reception(c).state()["queue"]["items"] == [task]


def test_classification_link_and_third_party(crm_company):
    root, password, _, _, _ = crm_company
    with client(root) as c:
        login(c, MANAGER, password)
        customer = post(c, "customer", **CLIENT)["result"]["id"]
        demo = Reception(c)
        chat, _ = demo.send("Quero fazer progressiva e levar a Mari pra cortar", hold=True)
        a, b = read(c)["customers"]
        assert a["id"] == customer and not a["leads"] and not b["leads"]
        assert b["provisional"] and b["conversation"] == chat
        (pending,) = demo.state()["queue"]["items"]
        link = dict(id=customer, version=1, conversation=chat, sourceId=b["id"])
        write(c, "profile", id=b["id"], version=1, kind="supplier")
        assert read(c)["customers"][1]["kind"] == "supplier"
        assert demo.state()["queue"]["count"] == 0
        write(c, "link", 409, **link, sourceVersion=2)
        write(c, "profile", id=b["id"], version=2, kind="customer")
        (restored,) = demo.state()["queue"]["items"]
        assert restored["id"] == pending["id"] and restored["status"] == "open"
        write(c, "link", 409, **link, sourceVersion=1)
        post(c, "link", 409, **link, sourceVersion=1)
        write(c, "link", 409, id=customer, version=1, conversation=chat)
        write(c, "link", **link, sourceVersion=3)
        (linked,) = read(c)["customers"]
        assert linked["id"] == customer and linked["conversation"] == chat
        assert not demo.agenda()["visits"]


def test_memory_correction_concurrent_edit_and_identity(crm_company):
    from rj_studio_ai.livia_pg import assist, memory

    root, password, _, _, key = crm_company
    with client(root) as c:
        login(c, MANAGER, password)
        store = c.app.state.pumps[key].store
        quantity = write(
            c,
            "field",
            name="Quantidade",
            type="number",
            purpose="Gramas de cabelo",
            visibility="care",
            ask=True,
            fill=True,
            use=True,
        )["result"]["id"]
        chat = assist.seed(store, "Tenho 100 g")
        (row,) = read(c)["customers"]
        assert row["values"] == {quantity: "100"}
        first = dict(id=row["id"], version=row["version"])
        corrected = write(c, "profile", **first, values={quantity: "120"})["customers"][0]
        with store._connect() as db:
            assert memory.values(db, row["id"]) == {quantity: "120"}
            assert not crm.overrides(db, row["id"])
        (item,) = c.get("/api/memory/" + row["id"]).json()["memories"]
        assert item["state"] == "corrected" and item["value"] == "120"
        c.post(
            "/api/memory",
            json=dict(id=item["id"], customer=row["id"], version=item["version"], action="delete"),
        ).raise_for_status()
        write(
            c, "profile", 409, id=row["id"], version=corrected["version"], values={quantity: "100"}
        )
        (fresh,) = read(c)["customers"]
        assert not fresh["values"]
        write(c, "profile", id=fresh["id"], version=fresh["version"], name="Ana Helena")
        demo = Reception(c)
        demo.send("Meu nome é Joana Santos", chat, hold=True)
        (blocked,) = read(c)["customers"]
        assert blocked["name"] == "Ana Helena" and blocked["identityReview"]
        with store._connect() as db:
            assert not crm.person(db, chat)
        queue = demo.state()["queue"]["items"]
        assert len([r for r in queue if r["kind"] == "identity" and r["status"] == "open"]) == 1
        write(c, "profile", 422, id=blocked["id"], version=blocked["version"])
        write(c, "profile", id=blocked["id"], version=blocked["version"], verified=True)
        with store._connect() as db:
            assert crm.person(db, chat) == row["id"]


def test_dedup_relink_and_opt_out(crm_company):
    from rj_studio_ai.livia_pg import assist

    root, password, _, day, key = crm_company
    with client(root) as c:
        login(c, MANAGER, password)
        store = c.app.state.pumps[key].store
        demo = Reception(c)
        chat = assist.seed(store, "Consegue me retornar hoje sobre a manutenção?", since=15)
        (contact,) = read(c)["customers"]
        (urgent,) = demo.state()["queue"]["items"]
        assert urgent["reason"] == "Pediu retorno" and urgent["urgent"]
        demo.post(
            "tasks",
            op="create",
            key=uuid4().hex,
            customer=contact["id"],
            reason="Conferir material",
            due=day,
        )
        customer = post(c, "customer", **CLIENT)["result"]["id"]
        write(c, "link", id=customer, version=1, conversation=chat)
        assert {i["customer"] for i in demo.state()["queue"]["items"]} == {customer}
        cmd = dict(
            customer=customer, service="cut", stage="maintenance", action="Conferir corte", due=day
        )
        (lead,) = write(c, "lead", **cmd)["customers"][0]["leads"]
        task = next(r for r in demo.state()["queue"]["items"] if r["kind"] == "lead")
        demo.post("tasks", op="done", key=uuid4().hex, id=task["id"], version=task["version"])
        write(c, "lead", **cmd, id=lead["id"], version=lead["version"], objection="Preço")
        rows = demo.state()["queue"]["items"]
        assert len([r for r in rows if r["kind"] == "lead"]) == 1
        assert not any(r["status"] == "open" and r["kind"] == "lead" for r in rows)
        (latest,) = read(c)["customers"]
        version = latest["version"]
        for index, kind in enumerate(["personal", "customer"]):
            write(c, "profile", id=customer, version=version + index, kind=kind)
            rows = demo.state()["queue"]["items"]
            assert next(r for r in rows if r["id"] == task["id"])["status"] == "done"
        demo.send("PARE", chat, hold=True)
        assert all(
            r["kind"] == "manual" or r["status"] != "open" for r in demo.state()["queue"]["items"]
        )


def test_concurrent_return_does_not_hide_new_intervention():
    from datetime import UTC, datetime

    from rj_studio_ai.livia_pg.tasks import _signals

    now = datetime.now(UTC)
    stamp = int(now.timestamp() * 1000)
    lead = dict(
        id="service",
        version=1,
        callbackAt=stamp,
        stage="requested",
        name="Corte",
        priority="Pediu retorno",
        action="Retornar",
        due=now.date().isoformat(),
    )
    person = dict(id="card", leads=[lead])
    chat = dict(
        id="conversation",
        issue=dict(since=stamp),
        pending=True,
        messages=[dict(author="Cliente", text="Me liga hoje sobre o corte", at=stamp)],
    )
    (same,) = list(_signals(person, chat, now))
    assert same["urgent"] and same["kind"] == "return"
    chat["messages"].append(
        dict(author="Cliente", text="Preciso falar com a recepção", at=stamp + 1)
    )
    old, new = list(_signals(person, chat, now))
    assert not old["urgent"] and old["kind"] == "return"
    assert new["urgent"] and new["kind"] == "chat"
