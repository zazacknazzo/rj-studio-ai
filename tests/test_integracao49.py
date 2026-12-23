"""Regressions observed in #48, through public flows and deterministic decision seams."""

import os
from datetime import UTC, datetime
from unittest.mock import patch

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import CLIENT, MANAGER, client, item, login, post
from test_agenda_pg import company as fixture
from test_memory_extract import FIELDS
from test_memory_pg import QUESTIONS

from rj_studio_ai.livia_pg import agenda_chat as chat
from rj_studio_ai.livia_pg import crm_leads, memory_extract, tasks

company = fixture
pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG required")
services = [
    dict(id=str(i), name=name) for i, name in enumerate(["Luzes", "Corte", "Escova", "Progressiva"])
]


@pytest.mark.parametrize("reply", ["ok, obrigada!", "certo", "perfeito", "ok", "👍"])
def test_no_social_consent(reply):
    offer = [dict(op="visit", items=[dict(start=780, staff="a")])]
    assert not chat._matching_choices(reply, offer, dict(staff=[]))
    assert chat._matching_choices("pode reservar", offer, dict(staff=[])) == offer


@pytest.mark.parametrize(
    "body,name",
    [
        ("Sou loira natural", None),
        ("Sou alérgica a tintura", None),
        ("Sou Ana da Silva", "Ana da Silva"),
        ("Meu nome é Ana da Silva", "Ana da Silva"),
    ],
)
def test_name(body, name):
    assert chat._identity(body) == name


@pytest.mark.parametrize(
    "body", [q for q, _ in QUESTIONS] + ["Quanto custa a progressiva no meu cabelo?"]
)
def test_self(body):
    assert not chat._third_party(chat._plain(body), services)
    assert not memory_extract.ambiguous(body)


def test_mixed():
    assert set(
        memory_extract.candidates("Uso fita, já retirei, tenho 100 g, quanto fica?", FIELDS)
    ) == {"Técnica", "removal", "Quantidade"}
    assert memory_extract.candidates("Não uso mais fita, qual o preço do microlink?", FIELDS)[
        "Técnica"
    ]["revoke"]
    assert (
        memory_extract.candidates("Prefiro sábado, mas é só essa semana", FIELDS)
        .get("period", {})
        .get("days", 0)
        <= 7
    )


def test_interest():
    with patch.object(crm_leads, "active", return_value={}), patch.object(crm_leads, "put") as put:
        crm_leads.observe(
            None, "x", "Quero luzes e corte, talvez escova", services, datetime.now(UTC)
        )
        assert {call.args[1]["name"] for call in put.call_args_list} == {"Luzes", "Corte"}


@pg
def test_transitions(company):
    root, pwd, staff, day, key = company
    with client(root) as c:
        login(c, MANAGER, pwd)
        visit = post(c, "visit", customer=CLIENT, day=day, items=[item(staff[0], 780)])["visits"][0]
        for status in ["done", "missed", "active"]:
            post(c, "status", 422, id=visit["id"], version=1, status=status)
            post(
                c,
                "visit",
                422,
                customer=visit["customer"],
                status=status,
                day=day,
                items=[item(staff[0], 900)],
            )
        assert c.get("/api/agenda").json()["visits"] == [visit]


@pg
def test_fragments(company):
    root, pwd, staff, day, key = company
    with client(root) as c:
        login(c, MANAGER, pwd)
        demo = Reception(c)
        ref, first = demo.send("Quero corte e progressiva amanhã")
        _, answer = demo.send("às 13h", ref)
        assert (
            "13h00" in answer
            and "13h30" in answer
            and "Corte" in answer
            and "Progressiva" in answer
        ), (first, answer)
        assert not demo.agenda()["visits"]


@pg
def test_promise(company):
    root, pwd, staff, day, key = company
    now = datetime(2026, 12, 23, 17, tzinfo=UTC)
    person = dict(kind="customer", id="x", conversation="c", leads=[], name="Ana", version=1)

    def line(author, text, dt):
        return dict(author=author, text=text, at=int(now.timestamp() * 1000) + dt)

    messages = [line("Cliente", "Oi", 0), line("Você", "Vou te chamar amanhã", 1)]

    def sync(c):
        with c.app.state.pumps[key].store._connect() as db:
            return list(
                tasks._sync(
                    db,
                    {"x": person},
                    {"c": dict(messages=messages, id="c", pending=False, processing=False)},
                    now,
                ).values()
            )

    with client(root) as c:
        assert sync(c)[0]["due"] == "2026-12-24"
    messages.append(line("Cliente", "Obrigada!", 2))
    with client(root) as c:
        assert sync(c)[0]["status"] == "open"
