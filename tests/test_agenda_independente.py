"""Contraprovas de caixa preta de #49. Casos fixados antes de ler a implementação."""

import os
import re
import secrets
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client, post
from test_crm import read
from test_memory_pg import field
from test_memory_pg import read as recall

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")


@pytest.fixture
def desk(tmp_path):
    root = tmp_path / "isolated"
    with client(root) as c:
        sim = Reception(c)
        sim.setup(root, secrets.token_urlsafe(21))
        yield sim


def day(desk, offset):
    return (date.fromisoformat(desk.agenda()["today"]) + timedelta(days=offset)).isoformat()


def card(desk):
    (customer,) = read(desk.client)["customers"]
    return customer


def one_slot(desk):
    post(
        desk.client,
        "block",
        day=day(desk, 2),
        until=day(desk, 30),
        all=True,
        reason="Reforma do estúdio",
        kind="Feriado",
        start=0,
        end=1440,
    )
    chat, _ = desk.send("Meu nome é Iris Prado")
    assert card(desk)["name"] == "Iris Prado"
    _, answer = desk.send("Tem corte amanhã às 18h30 com a Helena?", chat)
    assert re.findall(r"\d\dh\d\d", answer) == ["18h30"], answer
    assert not desk.agenda()["visits"]
    return chat


def test_quote_understood_does_not_reserve_last_slot(desk):
    chat = one_slot(desk)
    _, quote = desk.send("Quanto fica o corte?", chat)
    assert "90,00" in quote
    _, response = desk.send("Sim, entendi! Brigada pela informação", chat)
    assert not desk.agenda()["visits"], response
    assert card(desk)["leads"][0]["stage"] == "quoted"


def test_explicit_acceptance_and_repeat_have_one_receipt(desk):
    chat = one_slot(desk)
    acceptance = "Pode marcar às 18h30 com a Helena"
    _, receipt = desk.send(acceptance, chat)
    assert "18h30" in receipt
    (visit,) = desk.agenda()["visits"]
    assert (visit["start"], visit["customer"]) == (1110, card(desk)["id"])
    desk.send(acceptance, chat)
    assert desk.agenda()["visits"] == [visit]
    assert card(desk)["leads"][0]["visit"] == visit["id"]


def test_description_after_selection_cannot_complete_booking(desk):
    chat, offer = desk.send("Queria corte amanhã às 15h")
    assert "15h00" in offer
    _, question = desk.send("A primeira", chat)
    assert "nome" in question.lower()
    _, reply = desk.send("Sou morena iluminada", chat)
    assert (card(desk)["name"], desk.agenda()["visits"]) == ("", []), reply
    desk.send("Sou Lígia de Castro", chat)
    assert card(desk)["name"] == "Lígia de Castro"


def test_name_connective_de(desk):
    desk.send("Sou Lígia de Castro")
    assert card(desk)["name"] == "Lígia de Castro"
    assert not desk.agenda()["visits"]


def test_request_to_call_is_not_request_for_available_slots(desk):
    chat, _ = desk.send("Quanto custa o corte?")
    _, reply = desk.send("Me chama amanhã", chat)
    assert not re.search(r"\d{1,2}h\d\d", reply), reply
    desk.send("Valeu, até lá!", chat)
    (task,) = [r for r in desk.state()["queue"]["items"] if r["status"] == "open"]
    assert (task["customer"], task["due"]) == (card(desk)["id"], day(desk, 1))
    assert not desk.agenda()["visits"]


def test_mixed_question_and_correction_without_fabricating_technique(desk):
    technique = field(desk, "Técnica", "choice", options=["Fita", "Microlink"])
    quantity = field(desk, "Quantidade", "number")
    chat, _ = desk.send("Tenho 135 gramas. Uso fita, já tirei. E quanto custa o corte?")
    profile = card(desk)
    assert profile["values"] == {quantity: "135", technique: "Fita"}
    memories = recall(desk.client, profile["id"])["memories"]
    assert "Já retirou" in {item["value"] for item in memories}
    desk.send("Não uso mais fita. Vocês fazem microlink?", chat)
    assert card(desk)["values"] == {quantity: "135"}


def test_future_visit_rejects_status_change_without_touching_card(desk):
    staff = desk.agenda()["staff"][0]["id"]
    post(
        desk.client,
        "visit",
        day=day(desk, 4),
        customer=dict(name="Mel Nunes", phone="+00000000671"),
        items=[dict(staff=staff, start=740, service="svc-a")],
    )
    (visit,) = desk.agenda()["visits"]
    initial = card(desk)
    for status in ("missed", "done"):
        response = desk.client.post(
            "/api/agenda",
            json=dict(
                op="status",
                id=visit["id"],
                version=visit["version"],
                key=secrets.token_hex(16),
                status=status,
            ),
        )
        assert response.status_code in (409, 422), response.text[:150]
        assert desk.agenda()["visits"] == [visit]
        assert card(desk) == initial


def test_shouted_description(desk):
    chat, _ = desk.send("Queria corte amanhã às 14h")
    desk.send("A primeira", chat)
    desk.send("SOU MUITO SENSÍVEL", chat)
    assert not card(desk)["name"] and not desk.agenda()["visits"]


def test_another_caller_cannot_see_visits(desk):
    chat, _ = desk.send("Meu nome é Camila Neves")
    desk.send("Queria corte amanhã às 14h", chat)
    desk.send("A primeira", chat)
    assert len(desk.agenda()["visits"]) == 1
    desk.send("oi sou malena sampaio", chat, hold=True)
    assert card(desk)["name"] == "Camila Neves" and card(desk)["identityReview"]
    _, answer = desk.send("quais são meus horários?", chat, hold=True)
    assert answer is None
