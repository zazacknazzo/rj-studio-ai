"""A pending amendment does not change the last accepted brief."""

from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_lab import isolated, web_fixture  # noqa: F401

pytestmark = isolated


def sample(web, vertical="agencia"):
    _, u = web.signup(vertical=vertical)
    customer = web.request(
        "contacts", u, dict(op="customer", key=uuid4().hex, name="Ficção", phone="11000000000")
    )["id"]
    day = web.request("cases", u)["today"]
    return u, dict(
        customer=customer,
        title="Lançamento",
        source="meeting",
        source_date=day,
        fields=dict(
            subject="Campanha", brand="Sol", deliverables="Um vídeo", delivery="Fim do ano"
        ),
        operation=uuid4().hex,
    )


def review(result, accept=True):
    return dict(operation=uuid4().hex, notes="Análise manual", accept=accept, **result)


def test_multiple_projects_and_reject(web):
    u, p = sample(web)
    a = web.request("cases", u, p)
    assert web.request("cases", u, p) == a
    web.request("cases", u, p | dict(operation=uuid4().hex), 409)
    assert len(web.request("tasks", u)["items"]) == 1
    task = web.request("tasks", u)["items"][0]
    web.request(
        "tasks", u, dict(op="done", key=uuid4().hex, id=task["id"], version=task["version"]), 422
    )
    approved = web.request("cases/review", u, review(a))
    b = web.request(
        "cases",
        u,
        p | dict(operation=uuid4().hex, title="Verão", fields=dict(subject="Fotos", brand="Lua")),
    )
    web.request("cases/review", u, review(b))
    change = (
        p
        | approved
        | dict(
            operation=uuid4().hex,
            source="whatsapp",
            urgent=True,
            fields=dict(requested="Proposta hoje", deliverables="Dois vídeos"),
        )
    )
    del change["title"]
    result = web.request("cases", u, change)
    items = web.request("cases", u)["items"]
    assert items[0]["id"] == b["id"] and items[0]["fields"]["brand"] == "Lua"
    assert items[1]["fields"] == p["fields"]
    history = items[1]["history"]
    assert set(history[0]["changed"]) == {"requested", "deliverables"}
    assert history[0]["fields"]["delivery"] == "Fim do ano"
    assert history[1]["accepted"] and history[1]["source"] == "meeting"
    web.request(
        "cases/close", u, dict(id=a["id"], revision=result["revision"], operation=uuid4().hex), 409
    )
    denied = web.request("cases/review", u, review(result, False))
    web.request("cases/close", u, denied | dict(operation=uuid4().hex))
    assert web.request("cases", u)["items"][1]["fields"] == p["fields"]
    assert web.request("tasks", u)["count"] == 0


def test_concurrent_briefs_and_safe_export(web):
    u, p = sample(web)
    p.update(title="=1+2", fields=dict(client="@Teste", objective="Alcance"))
    a = web.request("cases", u, p)
    conflicting = p | dict(
        id=a["id"], revision=1, operation=uuid4().hex, fields=dict(subject="Outro")
    )
    del conflicting["title"]
    other = web.request("cases", u, conflicting)
    web.request("cases/review", u, review(a), 409)
    reviewed = web.request("cases/review", u, review(a) | dict(revision=2))
    web.request("cases/review", u, review(other) | dict(revision=reviewed["revision"]), 409)
    row = web.request("cases", u)["items"][0]
    assert row["history"][0]["conflict"] and row["fields"] == p["fields"]
    res = web.client.post("/api/cases/export", json={}, headers={"Authorization": "Bearer " + u})
    assert res.status_code == 200 and "no-store" in res.headers["cache-control"]
    assert "'=1+2" in res.text and "'@Teste" in res.text
    assert "Outro" not in res.text


def test_no_crossing_contacts_or_vertical_fields(web):
    u, p = sample(web, "clinica")
    web.request("cases", u, p, 422)
    p["fields"] = {"subject": "Agendar avaliação"}
    web.request("cases", u, p)
    _, other = web.signup("second@teste.test", "Outra", "escritorio")
    web.request("cases", other, p, 422)
    assert web.request("cases", other)["items"] == []
    _, salon = web.signup("third@teste.test", "Studio", "beleza")
    web.request("cases", salon, status=403)
