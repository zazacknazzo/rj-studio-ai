"""A valid, specific authorization survives retries but never social acknowledgements."""

import os
import re
import secrets
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import MANAGER, client, login, post
from test_agenda_pg import company as pg_fixture
from test_crm import read

from rj_studio_ai.livia_pg import agenda_chat

company = pg_fixture
pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.mark.parametrize(
    "reply",
    [
        "ok, obrigada!",
        "certo",
        "perfeito!",
        "sim, valeu",
        "👍",
        "entendi",
        "combinado!",
        "pode ser",
        "fechado",
    ],
)
def test_social_is_not_booking_change_or_cancel(reply):
    create = dict(op="visit", items=[dict(staff="bia", start=780)])
    for action in (create, dict(create, id="v"), dict(op="status", status="cancelled")):
        for interrupted in (True, False):
            assert not agenda_chat._matching_choices(
                reply, [action], dict(staff=[]), interrupted=interrupted
            )


@pg
def test_only_slot_price_and_explicit_choice_are_separate(tmp_path):
    root = tmp_path / "audit"
    with client(root) as c:
        desk = Reception(c)
        desk.setup(root, secrets.token_urlsafe(20))
        today = date.fromisoformat(desk.agenda()["today"])
        post(
            c,
            "block",
            day=(today + timedelta(days=2)).isoformat(),
            until=(today + timedelta(days=20)).isoformat(),
            all=True,
            reason="Recesso",
            kind="Feriado",
            start=0,
            end=1440,
        )
        ref, _ = desk.send("Sou Ana da Silva")

        def quote():
            _, options = desk.send("Queria corte amanhã às 18h30", ref)
            assert re.findall(r"\d\dh\d\d", options) == ["18h30"]
            assert "R$ 90,00" in desk.send("E quanto fica?", ref)[1]

        for acknowledgment in ("ok, obrigada!", "certo", "perfeito", "👍", "sim"):
            quote()
            _, answer = desk.send(acknowledgment, ref)
            assert "confirmado" not in answer and not desk.agenda()["visits"]
        with desk.store._connect() as db:
            assert not db.execute(
                "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
            ).fetchone()
        quote()
        desk.send("Certo, obrigada!", ref)
        assert not desk.agenda()["visits"]
        affirmative = "Pode reservar às 18h30!"
        _, saved = desk.send(affirmative, ref)
        assert "Horário confirmado" in saved
        assert desk.send(affirmative, ref)[1] == saved
        (visit,) = desk.agenda()["visits"]
        (customer,) = read(c)["customers"]
        assert customer["name"] == "Ana da Silva" and visit["customer"] == customer["id"]
        assert customer["leads"][0]["stage"] == "booked"
        assert "18h30" in desk.send("Fiquei agendada?", ref)[1]
        desk.send("Que corte fiz da última vez?", ref)
        assert len(read(c)["customers"][0]["leads"]) == 1
        _, check = desk.send("Quero cancelar", ref)
        assert "Quer cancelar" in check
        desk.send("perfeito", ref)
        assert desk.agenda()["visits"] == [visit]
        with desk.store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (1,)
            assert not db.execute(
                "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%:status'"
            ).fetchone()


@pg
def test_changed_catalog_terminates_consent(tmp_path):
    with client(tmp_path / "safe") as c:
        desk = Reception(c)
        desk.setup(tmp_path / "safe", secrets.token_urlsafe(18))
        ref, _ = desk.send("Meu nome é Clara Luz")
        desk.send("Corte amanhã às 13h", ref)
        current = c.get("/api/config").json()
        doc = current["draft"]
        doc["services"][0].update(
            synonyms="aparar; corte novo", price=dict(kind="fixed", cents=2200)
        )
        desk.post("config", action="publish", revision=current["revision"], document=doc)
        desk.send("Pode reservar às 13h", ref)
        assert not desk.agenda()["visits"]
        assert "22,00" in desk.send("Qual o preço pra aparar?", ref)[1]
        desk.send("Aparar amanhã às 13h", ref)
        desk.send("Sou Paula Maia", ref, hold=True)
        assert not desk.agenda()["visits"]
        (person,) = read(c)["customers"]
        assert person["identityReview"] and person["name"] == "Clara Luz"


@pg
def test_change_service_reverse_order_and_willingness(company):
    root, password, _, day, key = company
    with client(root) as c:
        login(c, MANAGER, password)
        desk = Reception(c)
        ref, _ = desk.send("Amanhã às 13h")
        _, offer = desk.send("Quero progressiva e corte", ref)
        assert "13h00" in offer and "15h30" in offer
        ref, _ = desk.send("Quero corte e progressiva amanhã")
        _, offer = desk.send("Só corte às 13h", ref)
        assert "Corte" in offer and "Progressiva" not in offer and "13h00" in offer
        ref, _ = desk.send("Quero progressiva, mas não agora. Me chama amanhã")
        q = desk.state()["queue"]
        (person,) = [p for p in q["crm"]["customers"] if p["conversation"] == ref]
        (lead,) = person["leads"]
        assert lead["stage"] == "requested" and lead["due"] == day
        assert not desk.agenda()["visits"]
