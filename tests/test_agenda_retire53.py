"""#53 C and D. Deterministic structured model proposals at the HTTP boundary.
Real API, PostgreSQL, reception, calendar, CRM and captured outbound submission."""

import os
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, event, request, setup, tomorrow, trace
from test_agenda_interruption53 import Pair, accepted, count
from test_agenda_pg import post
from test_luna_review52 import reading, vote

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="only disposable PG")
CUT, HAND, FOOT = "svc-a", "f-82", "f-23"
FIRST = [FOOT, HAND]
SECOND = [CUT, HAND]


class Journey:
    def __init__(self, d, monkeypatch):
        self.d = d
        self.pair = Pair(monkeypatch)
        self.ref = None
        self.turn = 0

    def send(self, text, reply, *, job=None, groups=(), events=(), claims=(), **audit):
        self.turn += 1
        pair = self.pair
        pair.calls.clear()
        pair.override.clear()
        pair.plan = reading(
            "" if job else reply, agenda=job, groups=list(groups), events=list(events)
        )
        pair.reply = reply
        sources = list(dict.fromkeys(["customer", *(ref for kind, ref in claims)]))
        pair.override[4 if job else 2] = vote(*sources, claims=claims, **audit)
        self.ref, delivered = self.d.send(text, self.ref)
        assert delivered == reply and accepted(self.d)[-1] == (reply,)
        assert len(accepted(self.d)) == self.turn
        row, state, _, _ = trace(self.d)[-1]
        assert row["status"] == "approved" and row["final"] == reply
        assert len(pair.calls) == (4 if job else 2)
        proof = row["evidence"]["agenda_proof"]
        return SimpleNamespace(context=pair.calls[0][1], row=row, state=state, proof=proof)


def test_option_only_cannot_close_another_interest(tmp_path, monkeypatch):
    root = tmp_path / "scope"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        intro = "Estou pensando em fazer pé e mão"
        j.send(
            intro,
            "Pra qual dia você pensou?",
            events=[event("query", intro, s) for s in FIRST],
        )
        (card,) = d.state()["queue"]["crm"]["customers"]
        before = {lead["service"]: lead["stage"] for lead in card["leads"]}
        assert before == {FOOT: "interest", HAND: "interest"}

        # The author dropped a service from the CRM. The auditor only
        # witnessed a change of selection. A separate reply is still possible.
        request_text = "Amanhã. Pode ver só a mão pra eu comparar?"
        j.pair.calls.clear()
        j.pair.override = {2: vote("customer", decisions={"e0": "selection_only"})}
        j.pair.plan = reading(
            "Entendi.",
            agenda=None,
            events=[event("withdraw", request_text, FOOT), event("query", request_text, HAND)],
        )
        j.pair.reply = "Prefere de manhã ou à tarde?"
        _, response = d.send(request_text, j.ref)
        assert response == j.pair.reply
        row = trace(d)[-1][0]
        assert row["effects_denied"] and row["status"] == "approved"
        (after,) = d.state()["queue"]["crm"]["customers"]
        assert {lead["service"]: lead["stage"] for lead in after["leads"]} == before
        assert not d.agenda()["visits"]


def test_c_compare_modify_choose_and_commit(tmp_path, monkeypatch):
    root = tmp_path / "compare"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        day = tomorrow(d)
        intro = "Sou Lia Paiva. Quanto fica pé e mão ou corte e mão?"
        one = j.send(
            intro,
            "Pé e mão saem por R$ 75. Corte e mão por R$ 120.",
            events=[
                event("introduction", intro, value="Lia Paiva"),
                *[event("query", intro, s) for s in (FOOT, HAND, CUT)],
            ],
            groups=[FIRST, SECOND],
            quoted=[0, 1],
            claims=[("price", "prices")],
        )
        assert [q["total"] for q in one.row["quote"]] == [7500, 12000]
        assert not d.agenda()["visits"]
        two = j.send(
            "Quanto dá a diferença?",
            "A opção com corte fica R$ 45 mais cara.",
            groups=[["@0"], ["@1"]],
            quoted=[],
            claims=[("price", "prices")],
            differences=[dict(position=0, first=1, second=0)],
        )
        assert two.context["baskets"] == {"@0": FIRST, "@1": SECOND}
        assert not two.row.get("quote")
        assert [p["total_cents"] for p in two.row["evidence"]["prices"]] == [7500, 12000]
        assert not d.agenda()["visits"]
        three = j.send(
            "Na primeira tira a mão, deixa só o pé. A segunda fica como tava.",
            "Só o pé na primeira fica R$ 45. A segunda continua a mesma.",
            groups=[[FOOT]],
            claims=[("price", "prices")],
        )
        assert three.context["baskets"] == {"@0": FIRST, "@1": SECOND}
        assert [q["total"] for q in three.row["quote"]] == [4500]
        assert not d.agenda()["visits"]
        choice = (
            "Esquece o pé. Quero só a segunda, corte com a Helena e mão com a Oriana. "
            "Amanhã às 14h cabe até 15h?"
        )
        staff = {p["name"]: p["id"] for p in three.context["agenda"]["team"]}
        four = j.send(
            choice,
            "Tenho corte com a Helena e manicure com a Oriana, das 14h às 15h.",
            job=request(
                "slots",
                services=["@2"],
                day=day,
                start="14:00",
                departure="15:00",
                staff=[staff["Helena Lima"], staff["Oriana Melo"]],
            ),
            events=[event("withdraw", choice, FOOT), *[event("choose", choice, s) for s in SECOND]],
            claims=[("availability", "result")],
        )
        assert four.context["baskets"] == {"@0": [FOOT], "@1": FIRST, "@2": SECOND}
        assert four.row["reading"]["agenda"]["services"] == SECOND
        assert four.proof["exact"] and not four.proof["needs_name"]
        assert not d.agenda()["visits"]
        (option,) = four.proof["options"]
        assert option["finish"] == "15:00" and option["day"] == day
        assert [(s["id"], s["at"], s["professional"]) for s in option["stages"]] == [
            (CUT, "14:00", "Helena Lima"),
            (HAND, "14:30", "Oriana Melo"),
        ]
        yes = "Pode reservar essa para mim, confirmo."
        five = j.send(
            yes,
            "Lia, reservei às 14h o corte com a Helena e a manicure com a Oriana.",
            job=request("book", services=[], consent=yes, offer=option["id"]),
            claims=[("operation", "result")],
        )
        assert five.proof["completed"] == "book" and five.row["receipt_reported"]
        assert five.row["reading"]["agenda"]["services"] == SECOND
        view = d.agenda()
        (customer,) = view["customers"]
        (visit,) = view["visits"]
        assert visit["id"] == five.proof["saved"]["id"] and visit["customer"] == customer["id"]
        assert customer["name"] == "Lia Paiva"
        assert (visit["day"], visit["start"], visit["end"]) == (day, 840, 900)
        team = {p["id"]: p["name"] for p in view["staff"]}
        assert [
            (x["service"], team[x["staff"]], x["start"], x["end"], x["cents"])
            for x in visit["items"]
        ] == [(CUT, "Helena Lima", 840, 870, 9000), (HAND, "Oriana Melo", 870, 900, 3000)]
        assert sum(x["cents"] for x in visit["items"]) == 12000
        assert count(
            d, "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
        ) == [(1,)]
        queue = d.state()["queue"]
        (card,) = queue["crm"]["customers"]
        assert card["id"] == customer["id"] and card["conversation"] == j.ref
        booked = [lead for lead in card["leads"] if lead["stage"] == "booked"]
        assert len(booked) == 2
        assert {lead["service"]: lead["cents"] for lead in booked} == {CUT: 9000, HAND: 3000}
        assert all(lead["visit"] == visit["id"] for lead in booked)
        (removed,) = [lead for lead in card["leads"] if lead["stage"] != "booked"]
        assert removed["service"] == FOOT and removed["stage"] == "lost" and removed["withdrawn"]
        assert not removed["visit"] and not removed["action"]
        assert not [
            t
            for t in queue["items"]
            if t["status"] == "open" and t["kind"] in {"communication", "technical"}
        ]


@pytest.mark.parametrize("minutes", [30, 55])
def test_d_same_question_boundary_and_closing(tmp_path, monkeypatch, minutes):
    root = tmp_path / f"length{minutes}"
    with client(root) as c:
        d = setup(c, root)
        post(
            c,
            "staff",
            name="Vera Luz",
            start=480,
            end=1140,
            days=list(range(1, 8)),
            skills=[dict(service=HAND, minutes=minutes)],
        )
        j = Journey(d, monkeypatch)
        day = tomorrow(d)
        question = (
            "Só fazendo a conta, sem consultar vaga. Manicure com a Vera às 14h, saio até 14h30?"
        )
        fits = minutes == 30
        first = j.send(
            question,
            "Com a Vera são 30 minutos. Pela duração, terminaria às 14h30."
            if fits
            else "Com a Vera são 55 minutos. Pela duração, terminaria às 14h55, "
            "depois do seu limite.",
            events=[event("query", question, HAND)],
            claims=[("fact", "agenda")],
        )
        (vera,) = [p for p in first.context["agenda"]["team"] if p["name"] == "Vera Luz"]
        assert vera["minutes"][HAND] == minutes
        assert first.proof["kind"] == "conversation" and not first.row.get("shown")
        assert not d.agenda()["visits"]
        second = j.send(
            "Agora consulte amanhã com a Vera, exatamente às 14h para sair às 14h30.",
            "Com a Vera, das 14h às 14h30."
            if fits
            else "Não encontrei uma opção que caiba nesse intervalo com a Vera.",
            job=request(
                "slots",
                services=[HAND],
                day=day,
                start="14:00",
                earliest="14:00",
                latest="14:00",
                departure="14:30",
                staff=[vera["id"]],
            ),
            claims=[("availability" if fits else "search_result", "result")],
        )
        assert second.proof["kind"] == "options" and second.proof["exact"] is fits
        assert bool(second.row.get("shown")) is fits
        if fits:
            (choice,) = second.proof["options"]
            assert choice["day"] == day and choice["finish"] == "14:30"
            assert choice["stages"][0]["professional"] == "Vera Luz"
            assert choice["stages"][0]["at"] == "14:00"
        else:
            assert second.proof["options"] == []
        assert not d.agenda()["visits"]
        thanks = j.send("Obrigada, era só isso.", "Por nada!")
        assert not thanks.row.get("shown") and not thanks.row.get("consultation")
        assert not d.agenda()["visits"]
        desist = "Desisti da manicure, não reserve e não me ligue."
        stop = j.send(
            desist,
            "Tudo bem, fica sem reserva.",
            events=[event("withdraw", desist, HAND), event("refuse", desist)],
            claims=[("no_booking", "agenda")],
        )
        assert not stop.row.get("shown") and not stop.row.get("consultation")
        assert not d.agenda()["visits"]
        final = j.send("Até logo.", "Até!")
        assert not final.row.get("shown") and not final.row.get("consultation")
        assert not final.context["agenda"]["offers"]
        assert not d.agenda()["visits"]
        assert not count(d, "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'")
        queue = d.state()["queue"]
        tasks = [
            (t["kind"], t["status"])
            for t in queue["items"]
            if t["kind"] in {"technical", "return", "communication"}
        ]
        assert not tasks
        assert "*" in stop.row["crm"]["blocked"]
        assert not [
            lead
            for card in queue["crm"]["customers"]
            for lead in card["leads"]
            if lead["stage"] not in {"lost", "cancelled"}
        ]


@pytest.mark.parametrize("check_list", [False, True])
def test_d_withdrawn_pending_name_cannot_be_reused(tmp_path, monkeypatch, check_list):
    """Both models try to reuse a choice after a correctly recorded withdrawal."""
    root = tmp_path / "old-reservation"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        day = tomorrow(d)
        query = "Tem manicure amanhã às 14h?"
        first = j.send(
            query,
            "Tenho às 14h com a Oriana.",
            events=[event("query", query, HAND)],
            job=request("slots", services=[HAND], day=day, start="14:00"),
            claims=[("availability", "result")],
        )
        (oid,) = first.row["shown"]
        intent = "Quero essa manicure amanhã às 14h, pode marcar."
        second = j.send(
            intent,
            "Para marcar às 14h, qual o seu nome completo?",
            job=request("book", services=[], offer=oid, consent=intent),
            claims=[("fact", "result")],
        )
        assert second.proof["kind"] == "need_name" and not d.agenda()["visits"]
        changed = "Mudei de ideia, desisti da manicure. Não reserve."
        third = j.send(
            changed,
            "Tudo bem, ficou sem reserva.",
            events=[event("withdraw", changed, HAND)],
            claims=[("no_booking", "agenda")],
            job=request("list", services=[]) if check_list else None,
        )
        assert third.context["agenda"]["pending_name"] == oid
        assert HAND in third.row["crm"]["blocked"] and not d.agenda()["visits"]
        intro = "Sou Lia Paiva."
        fourth = j.send(
            intro,
            "Recebi o nome.",
            events=[event("introduction", intro, value="Lia Paiva")],
            job=request("book", services=[], offer=oid, consent=intro),
            claims=[("fact", "customer")],
        )
        assert not d.agenda()["visits"]
        assert not fourth.context["agenda"]["pending_name"]
        assert not fourth.context["agenda"]["offers"] and fourth.proof["kind"] == "expired"


def test_d_replace_a_pending_choice_without_new_query(tmp_path, monkeypatch):
    root = tmp_path / "replacement"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        first = j.send(
            "Manicure amanhã às 14h?",
            "Tem às 14h.",
            job=request("slots", services=[HAND], day=tomorrow(d), start="14:00"),
            claims=[("availability", "result")],
        )
        changed = "Na verdade troco por um corte, mas não precisa olhar horários agora."
        middle = j.send(changed, "Tudo bem.", events=[event("replace", changed, CUT)])
        assert middle.context["agenda"]["offers"][0]["id"] == first.row["shown"][0]
        later = j.send("Obrigada.", "De nada!")
        assert not later.context["agenda"]["offers"] and not d.agenda()["visits"]


def test_d_contact_refusal_distinct_from_withdrawal_and_cancellation(tmp_path, monkeypatch):
    root = tmp_path / "cancel"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        query = "Sou Lia Paiva. Quero manicure amanhã às 14h."
        first = j.send(
            query,
            "Tenho às 14h com a Oriana.",
            job=request("slots", services=[HAND], day=tomorrow(d), start="14:00"),
            events=[event("introduction", query, value="Lia Paiva")],
            claims=[("availability", "result")],
        )
        refusal = "Não me ligue depois, só quero resolver por aqui."
        j.send(refusal, "Certo, seguimos por aqui.", events=[event("refuse", refusal)])
        yes = "Pode marcar a manicure para mim às 14h."
        booked = j.send(
            yes,
            "Marquei às 14h.",
            job=request("book", services=[], offer=first.row["shown"][0], consent=yes),
            claims=[("operation", "result")],
        )
        assert booked.proof["completed"] == "book" and len(d.agenda()["visits"]) == 1
        checked = j.send(
            "Qual a minha marcação?",
            "Manicure às 14h.",
            job=request("list", services=[]),
            claims=[("fact", "result")],
        )
        vid = checked.proof["visits"][0]["id"]
        cancellation = j.send(
            "Estou pensando em cancelar.",
            "Quer cancelar a manicure de amanhã às 14h?",
            job=request("check_cancel", visit=vid, services=[HAND]),
            claims=[("fact", "result")],
            status_question="ask_cancel",
        )
        assert cancellation.proof["requires_acceptance"]
        (active,) = d.agenda()["visits"]
        assert active["id"] == booked.proof["saved"]["id"] and active["status"] == "confirmed"
        (choice,) = cancellation.row["shown"]
        withdrawal = "Desisti da manicure. Essa é a única visita?"
        listed = j.send(
            withdrawal,
            "Sim, só consta essa visita.",
            job=request("list", services=[]),
            events=[event("withdraw", withdrawal, HAND)],
            claims=[("fact", "result")],
        )
        assert listed.state["retained"] == [choice]
        confirm = "Sim, pode cancelar essa manicure."
        last = j.send(
            confirm,
            "Cancelei sua manicure de amanhã às 14h.",
            job=request("cancel", services=[], consent=confirm, offer=choice),
            claims=[("operation", "result")],
        )
        assert last.proof["completed"] == "cancel"
        (visit,) = d.agenda()["visits"]
        assert visit["status"] == "cancelled" and visit["id"] == booked.proof["saved"]["id"]
