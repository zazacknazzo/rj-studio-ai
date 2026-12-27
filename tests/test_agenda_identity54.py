"""Self-identification, stored CRM contact and booking with a scripted model pair."""

import os

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, event, request, setup, tomorrow, trace
from test_agenda_interruption53 import Pair, accepted, count
from test_agenda_retire53 import CUT, FOOT, HAND
from test_luna_review52 import reading, vote

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
NAME = "Inês da Luz"
SERVICES = [FOOT, HAND, CUT]
RECEIPTS = "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"


def offer(d, pair, day, *, conditional=False):
    text = "Amanhã às 10h dá pra fazer pé, mão e corte?"
    events = []
    if conditional:
        text += " Tenho que sair antes do meio-dia."
        events = [event("choose", text, CUT) | {"condition": "Terminar antes das 12h"}]
    pair.plan = reading(
        introduction=None,
        events=events,
        agenda=request("slots", services=SERVICES, day=day, start="10:00"),
    )
    pair.reply = "Tenho às 10h para os três. Termina às 11h45."
    pair.override[4] = vote("result", claims=[("availability", "result")])
    ref, delivered = d.send(text)
    assert delivered == pair.reply
    (oid,) = trace(d)[-1][1]["shown"]
    pair.calls.clear()
    pair.override.clear()
    return ref, oid


def card(d):
    (customer,) = d.state()["queue"]["crm"]["customers"]
    return customer


@pytest.mark.parametrize("source", ["current", "earlier", "history", "event", "conditional"])
def test_booking_binds_the_same_person_and_every_service(tmp_path, monkeypatch, source):
    root = tmp_path / "name"
    with client(root) as c:
        d = setup(c, root)
        pair = Pair(monkeypatch)
        day = tomorrow(d)
        ref, oid = offer(d, pair, day, conditional=source == "conditional")
        initial = card(d)
        assert initial["provisional"] and not initial["name"]
        if source == "conditional":
            assert {v["service"] for v in initial["leads"]} == {FOOT, HAND}
        declaration = "sou inês da luz"
        identity = dict(value=NAME, value_source="customer")
        book = "Pode reservar esse horário pra mim."
        events = []
        if source in {"earlier", "history"}:
            # An earlier preference and self-introduction have no booking authority.
            # In the history case the first reading omitted the identity entirely.
            pair.plan = reading(
                "Quer que eu marque os três?",
                agenda=None,
                introduction=identity if source == "earlier" else None,
                shown=[oid],
            )
            _, reply = d.send(f"Prefiro esse horário. Eu {declaration}.", ref)
            assert reply == pair.plan["message"]
            assert not d.agenda()["visits"] and count(d, RECEIPTS) == [(0,)]
            before = card(d)
            assert before["id"] == initial["id"] and before["provisional"]
            if source == "earlier":
                assert before["name"].casefold() == NAME.casefold()
                identity = None
            else:
                assert not before["name"]
                identity = dict(value=NAME, value_source="h2")
                pair.override[2] = vote("customer", "h2", "agenda", identity_confirmed=True)
            pair.calls.clear()
        else:
            book += f" Eu {declaration}."
            if source == "event":
                events = [event("introduction", book, value=NAME)]

        pair.plan = reading(
            agenda=request("book", offer=oid, services=[], consent="customer"),
            refs=["h2", "customer"] if source == "history" else ["customer"],
            events=events,
        )
        if source != "event":
            pair.plan["introduction"] = identity
        pair.reply = "Inês, deixei os três marcados pra amanhã às 10h."
        pair.override[4] = vote("result", claims=[("operation", "result")], booking_claim="book")
        _, reply = d.send(book, ref)
        assert reply == pair.reply and accepted(d)[-1] == (reply,)
        assert len(accepted(d)) == (3 if source in {"earlier", "history"} else 2)
        review = pair.calls[1][1]
        assert review["phase"] == "plan" and review["reading"]["agenda"]["consent"] == book
        assert review["reading"]["agenda"]["services"] == SERVICES
        if source == "earlier":
            assert not review["agenda"]["identity"]["name_required"]
        row = trace(d)[-1][0]
        proof = row["evidence"]["agenda_proof"]
        assert proof["kind"] == "receipt" and proof["completed"] == "book"
        assert row["receipt_reported"] and count(d, RECEIPTS) == [(1,)]

        view = d.agenda()
        (visit,) = view["visits"]
        (customer,) = view["customers"]
        person = card(d)
        assert person["id"] == initial["id"] == visit["customer"] == customer["id"]
        assert not person["provisional"] and person["conversation"] == ref
        assert person["name"] == customer["name"] and customer["name"].casefold() == NAME.casefold()
        assert visit["id"] == proof["saved"]["id"] and visit["day"] == day
        assert [(i["service"], i["start"], i["end"]) for i in visit["items"]] == [
            (FOOT, 600, 645),
            (HAND, 645, 675),
            (CUT, 675, 705),
        ]
        assert sorted(
            (item["service"], item["stage"], item["visit"]) for item in person["leads"]
        ) == [(service, "booked", visit["id"]) for service in sorted(SERVICES)]
        assert count(d, "SELECT count(*) FROM crm_leads WHERE body->>'visit' IS NOT NULL") == [(3,)]


@pytest.mark.parametrize("case", ["other", "no_consent"])
def test_identity_cannot_cross_beneficiaries_or_replace_consent(tmp_path, monkeypatch, case):
    root = tmp_path / "boundary"
    with client(root) as c:
        d = setup(c, root)
        pair = Pair(monkeypatch)
        ref, oid = offer(d, pair, tomorrow(d))
        if case == "other":
            text = "Minha irmã inês da luz quer só o corte. Os três são pra mim, pode marcar."
            pair.plan = reading(
                agenda=request("book", offer=oid, services=[], consent="customer"),
                introduction=None,
                events=[event("interest", text, CUT) | {"subject": "other"}],
            )
            pair.reply = "Qual é o seu nome completo?"
        else:
            text = "Sou inês da luz. Ainda estou pensando, não reserve."
            pair.plan = reading(
                agenda=request("book", offer=oid, services=[], consent="customer"),
                introduction=dict(value=NAME, value_source="customer"),
            )
            pair.override[2] = vote("customer", issue="Sem autorização.", authorized=False)
            pair.reply = "Tudo bem, fica sem reserva."
        pair.override[4] = vote("customer")
        _, reply = d.send(text, ref)
        assert reply == pair.reply
        row = trace(d)[-1][0]
        if case == "other":
            assert not card(d)["name"] and row["evidence"]["agenda_proof"]["kind"] == "need_name"
        else:
            assert row["effects_denied"] and not row["audit"]["authorized"]
        assert not d.agenda()["visits"] and not d.agenda()["customers"]
        assert count(d, RECEIPTS) == [(0,)]
