"""Regressions from the isolated C run. No network, no replay of a paid request."""

import json
import os
import secrets
from datetime import datetime
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client

from rj_studio_ai.livia_pg import agenda_chat, agenda_chat_double, crm_leads, luna

pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
CLAIMS = [dict(references=["agenda_proof"])]


@pytest.mark.parametrize("repair", ["ok", "omitted", "unsourced", "veto"])
def test_incomplete_approved_offer_rechecked_once(repair):
    slots = ["13h com Jaci", "13h15 com Jaci"]
    proof = dict(
        kind="options",
        service="Escova",
        needs_name=False,
        options=[dict(time=slot) for slot in slots],
    )
    partial = "Achei um horário\n" + slots[0]
    exact = "Para Escova, tenho\n" + "\n".join(slots)
    calls = []

    def fake(purpose, wire):
        calls.append(purpose)
        if purpose == "generation":
            assert "Já temos o nome" in wire["instructions"]
            return partial, None
        if purpose == "correction":
            review = json.loads(wire["input"][-1]["content"])
            assert "TODAS" in review["correction"][0]["reason"]
            assert "instruction" in review and "rascunho" in review["instruction"]
            return partial if repair == "omitted" else exact, None
        data = json.loads(wire["input"][0]["content"])
        assert data["evidence"]["sources"]["agenda_proof"] == proof
        ok = purpose == "audit" or repair != "veto"
        claims = [
            dict(
                excerpt=2,
                category="agenda",
                references=["agenda_proof"],
                status="supported" if ok else "unsupported",
                reason="Oferta",
            )
        ]
        if purpose == "reaudit" and repair == "unsourced":
            claims = []
        return json.dumps(dict(approved=ok, company="a", version="9", claims=claims)), None

    result = luna.run_turn(
        company="a",
        version="9",
        facts=dict(agenda_proof=proof),
        voice={},
        history=[],
        message="E tem escova às 13h?",
        call=fake,
    )
    assert calls == ["generation", "audit", "correction", "reaudit"]
    assert result["original"] == partial and result["audit"]["approved"]
    assert result["stages"][1]["agenda_error"]
    assert result["status"] == ("approved" if repair == "ok" else "review")
    assert result["final"] == (exact if repair == "ok" else None)


@pytest.mark.parametrize(
    "body,ok",
    [
        ("O corte fica R$ 90.", True),
        ("Dá R$90,00", True),
        ("R$ 900.", False),
        ("R$ 90,001", False),
        ("Corte R$ 90,10", False),
        ("R$ 90 ou R$ 80", False),
        ("90 minutos", False),
        ("Corte R$ 90.01", False),
    ],
)
def test_single_audited_quote(body, ok):
    price = dict(name="Corte", price="R$ 90,00")
    proof = dict(kind="price", prices=[price])
    assert agenda_chat.supported(proof, body, CLAIMS) is ok
    assert crm_leads.quoted_in(body, dict(price, cents=9000), [price]) is ok


def test_list_is_not_a_receipt_and_assignment_is_required():
    label = "Luzes em 07/01/2027 às 10h15 com Inês"
    proof = dict(kind="list", visits=[label], statuses=["confirmed"])
    assert agenda_chat.supported(proof, "Seu horário está confirmado. " + label, CLAIMS)
    assert not agenda_chat.supported(proof, "Reservei " + label, CLAIMS)
    assert not agenda_chat.supported(proof, label.split(" com")[0], CLAIMS)
    assert not agenda_chat.supported(
        dict(proof, statuses=["pending"]), "Seu horário está confirmado. " + label, CLAIMS
    )
    assert "nome dela" not in luna.agenda_guidance(dict(kind="conversation"))


@pg
def test_offer_repair_and_price_flow_through_capture(tmp_path, monkeypatch):
    answer = agenda_chat_double.answer
    votes = []
    attempts = []

    def draft(proof, care=None):
        if proof["kind"] == "options":
            assert not proof["needs_name"]
            attempts.append(proof)
            if len(attempts) == 1:
                return "Tem esse horário\n" + proof["options"][0]["time"]
        if proof["kind"] == "price":
            return "O corte fica R$ 90."
        return answer(proof, care)

    def approve(sample):
        proof = sample["evidence"]["sources"]["agenda_proof"]
        if proof["kind"] == "options":
            votes.append(sample["proposal"])
        return dict(
            company=sample["evidence"]["company"],
            version=sample["evidence"]["version"],
            approved=True,
            claims=[
                dict(
                    category="agenda",
                    excerpt=1,
                    references=["agenda_proof"],
                    status="supported",
                    reason="Conferido",
                )
            ],
        )

    monkeypatch.setattr(agenda_chat_double, "answer", draft)
    monkeypatch.setattr(agenda_chat_double, "audit", approve)
    with client(tmp_path / "repair") as c:
        d = Reception(c)
        d.setup(tmp_path / "repair", secrets.token_urlsafe(20))
        chat, _ = d.send("Me chamo Lara Matos")
        _, visible = d.send("Dá pra cortar? Quero corte amanhã às 14h com a Helena", chat)
        assert len(attempts) == len(votes) == 2 and votes[1] == visible and votes[0] != visible
        assert "14h00" in visible and "14h30" not in visible and not d.agenda()["visits"]
        assert d.send("Quanto custa o corte?", chat)[1] == "O corte fica R$ 90."
        lead = d.state()["queue"]["crm"]["customers"][0]["leads"][0]
        assert (lead["stage"], lead["cents"]) == ("quoted", 9000)
        _, saved = d.send("Pode reservar às 14h com a Helena", chat)
        assert "14h00 com Helena Lima" in saved
        assert "14h00 com Helena Lima" in d.send("Meus horários", chat)[1]
        assert "14h00 com Helena Lima" in d.send("Deu certo?", chat)[1]
        with d.store._connect() as db:
            mid = db.execute(
                "SELECT inbound FROM agenda_dialog WHERE state->>'receipt' IS NOT NULL"
            ).fetchone()[0]
            assert agenda_chat.current_delivery(db, mid)
            assert (
                db.execute("SELECT count(*) FROM agenda_records WHERE kind='visits'").fetchone()[0]
                == 1
            )
            assert (
                db.execute(
                    "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
                ).fetchone()[0]
                == 1
            )

        (staff,) = d.agenda()["staff"]
        d.post(
            "agenda",
            op="staff",
            key=uuid4().hex,
            id=staff["id"],
            version=staff["version"],
            name="Outra Profissional",
            start=480,
            end=1140,
            days=list(range(1, 8)),
            skills=[dict(service="svc-a", minutes=30)],
        )
        with d.store._connect() as db:
            assert not agenda_chat.current_delivery(db, mid)


def test_salon_date_and_split_visit():
    stamp = datetime.fromisoformat("2026-12-23T03:15:00Z")
    assert luna.local_clock(stamp)["hoje"] == "quarta-feira"
    assert luna.local_clock(stamp, "America/Manaus")["hoje"] == "terça-feira"
    visit = dict(
        day="2026-12-24",
        items=[dict(name="Luzes", staff="a", start=840), dict(name="Pés", staff="b", start=900)],
    )
    assert agenda_chat.visit_label(visit, {"a": "Dani", "b": "Cris"}) == (
        "Luzes em 24/12/2026 às 14h00 com Dani + Pés em 24/12/2026 às 15h00 com Cris"
    )
    assert agenda_chat._third_party("nao precisa mais me ligar, minha tia quer um corte")


@pg
def test_callback_follows_its_actual_record(tmp_path):
    with client(tmp_path / "callback") as c:
        d = Reception(c)
        d.setup(tmp_path / "callback", secrets.token_urlsafe(20))
        chat, _ = d.send("Quanto fica o corte?")
        _, answer = d.send("Me chama na sexta", chat)
        rows = [i for i in d.state()["queue"]["items"] if i["kind"] == "return"]
        (item,) = rows
        assert "/".join(reversed(item["due"].split("-"))) in answer
        with d.store._connect() as db:
            mid = db.execute("SELECT max(inbound) FROM private_turns").fetchone()[0]
            assert agenda_chat.current_delivery(db, mid)
        d.send("Não precisa mais me ligar", chat)
        with d.store._connect() as db:
            assert not agenda_chat.current_delivery(db, mid)
            assert not agenda_chat.callback_proof(db, chat, mid)["recorded"]
