"""Browser API, captured conversation and real company PostgreSQL in the Agenda demo."""

import os
import secrets
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import CLIENT, MANAGER, OTHER, PRO, READER, client, login, post
from test_agenda_pg import company as pg_company

from rj_studio_ai.livia_pg import crm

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
        write(c, "profile", id=b["id"], version=1, kind="supplier")
        assert read(c)["customers"][1]["kind"] == "supplier"
        write(c, "profile", id=b["id"], version=2, kind="customer")
        write(c, "link", id=customer, version=1, conversation=chat)
        (linked,) = read(c)["customers"]
        assert linked["id"] == customer and linked["conversation"] == chat
        assert not demo.agenda()["visits"]
