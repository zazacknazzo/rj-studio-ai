"""Adversarial turns at the delivery, CRM and persistent booking boundaries."""

import os
import secrets

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client, post

from rj_studio_ai.livia_pg import agenda_chat as chat
from rj_studio_ai.livia_pg import crm_leads

pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
claims = [dict(references=["agenda_proof"])]
services = [dict(name=n, id=n.lower()) for n in ("Corte", "Escova", "Luzes")]


@pytest.mark.parametrize(
    "text,wanted",
    [
        ("quero luzes, escova nao", ["luzes"]),
        ("corte nao, quero so escova", ["escova"]),
        ("corte talvez, quero luzes", ["luzes"]),
        ("quero corte e escova nao sei ainda", ["corte"]),
        ("nao quero escova nem corte, so luzes", ["luzes"]),
        ("quero luzes e corte, talvez escova", ["luzes", "corte"]),
        ("quero corte, mas nao agora", ["corte"]),
        ("quero luzes, escova e corte nao quero", ["luzes"]),
        ("quero corte e nao escova", ["corte"]),
        ("escova nao quero e corte sim", ["corte"]),
        ("quero luzes, corte quem sabe", ["luzes"]),
        ("escova nao tenho certeza. corte sim", ["corte"]),
    ],
)
def test_scoped_interest(text, wanted):
    assert [s["id"] for s in crm_leads.interests(text, services)] == wanted


def test_beginning_only():
    action = dict(op="visit", items=[dict(start=840, staff="a"), dict(start=780, staff="b")])
    for command in (action, dict(action, id="existing")):
        for later in ("pode reservar as 14h", "pode remarcar as 14h", "14h", "14h com bia"):
            assert not chat._matching_choices(
                later, [command], dict(staff=[dict(id="a", name="Bia")])
            )
        assert chat._matching_choices("13h", [command], dict(staff=[])) == [command]


def setup(root, c, password):
    desk = Reception(c)
    desk.setup(root, password)
    extra = [
        dict(id="esc", name="Escova", minutes=60, cents=6500),
        dict(id="luz", name="Luzes", minutes=90, cents=32000),
    ]
    post(
        c,
        "staff",
        name="Mara Rosa",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service=s["id"], minutes=s["minutes"]) for s in extra],
        newServices=extra,
    )
    return desk


@pg
def test_combined_restart_and_move(tmp_path):
    root = tmp_path / "visit"
    password = secrets.token_urlsafe(20)
    with client(root) as c:
        d = setup(root, c, password)
        ref, _ = d.send("Me chamo Alina Ramos")
        _, offer = d.send("Escova e corte amanhã às 13h", ref)
        print("oferta", offer)
        assert "13h00" in offer and "14h00" in offer
        _, reply = d.send("Pode reservar às 14h", ref)
        print("depois", reply, [(v["start"], v["version"]) for v in d.agenda()["visits"]])
        assert not d.agenda()["visits"] and "13h" in reply
        with d.store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (0,)
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        for _ in range(2):
            d.send("Pode reservar às 13h", ref)
        (visit,) = d.agenda()["visits"]
        assert [i["start"] for i in visit["items"]] == [780, 840]
        d.send("Quero remarcar para amanhã às 16h", ref)
        _, reply = d.send("Pode remarcar às 17h", ref)
        assert d.agenda()["visits"] == [visit] and "16h" in reply
        for _ in range(2):
            d.send("Pode remarcar às 16h", ref)
        (moved,) = d.agenda()["visits"]
        assert moved["id"] == visit["id"] and moved["version"] == 2
        assert [i["start"] for i in moved["items"]] == [960, 1020]
        with next(iter(c.app.state.pumps.values())).store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (2,)


@pg
def test_interest_and_return(tmp_path):
    root = tmp_path / "crm"
    with client(root) as c:
        d = setup(root, c, secrets.token_urlsafe(20))
        for text, wanted in [
            ("Quero luzes, escova não", "Luzes"),
            ("Corte não, quero só escova", "Escova"),
            ("Quero corte, luzes talvez", "Corte"),
        ]:
            ref, _ = d.send(text + ". Me chama amanhã")
            queue = d.state()["queue"]
            card = next(p for p in queue["crm"]["customers"] if p["conversation"] == ref)
            tasks = [
                t for t in queue["items"] if t["customer"] == card["id"] and t["status"] == "open"
            ]
            print(text, [(lead["name"], lead["stage"]) for lead in card["leads"]], len(tasks))
            assert [(lead["name"], lead["stage"]) for lead in card["leads"]] == [
                (wanted, "requested")
            ]
            assert len(tasks) == 1 and tasks[0]["kind"] == "return"


@pg
def test_one_exact_offer(tmp_path):
    root = tmp_path / "one"
    with client(root) as c:
        d = setup(root, c, secrets.token_urlsafe(20))
        ref, reply = d.send("Corte amanhã às 14h com Helena?")
        with d.store._connect() as db:
            state = db.execute(
                "SELECT state FROM agenda_dialog ORDER BY inbound DESC LIMIT 1"
            ).fetchone()[0]
        proof = state["offer"]
        natural = "Tenho corte amanhã às 14h com a Helena. Quer reservar?"
        print(reply, chat.proof_error(proof, natural, claims))
        assert len(state["choices"]) == 1 and "14h15" not in reply
        assert chat.supported(proof, natural, claims)
        for wrong in ("15h", "14h ou 14h15", "14h30"):
            assert not chat.supported(proof, natural.replace("14h", wrong), claims)
        assert not chat.supported(proof, natural.replace("Helena", "Mara"), claims)
        assert not chat.supported(proof, natural.replace("amanhã", "hoje"), claims)
        d.send("Pode reservar às 14h15", ref)
        assert not d.agenda()["visits"]
