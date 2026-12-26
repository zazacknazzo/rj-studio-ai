"""Public calendar choices bind a plan before review, without manufacturing a receipt."""

import os
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, event, request, setup, tomorrow
from test_agenda52 import exchange as simulated_exchange
from test_agenda_retire53 import FOOT, Journey

from rj_studio_ai.livia_pg import agenda52

exchange = simulated_exchange
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_approved_id_only_choice_is_complete_for_review_before_write(tmp_path, monkeypatch):
    root = tmp_path / "binding"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        day = tomorrow(d)
        question = "Sou Rita Marins. Tem pedicure amanhã no início da manhã?"
        offered = j.send(
            question,
            "Tenho às 8h com a Oriana.",
            job=request("slots", services=[FOOT], day=day, earliest="08:00", latest="10:00"),
            events=[event("introduction", question, value="Rita Marins")],
            claims=[("availability", "result")],
        )
        (oid,) = offered.row["shown"]
        assert len(offered.proof["options"]) > 1
        before = []
        j.pair.before[2] = lambda: before.append(d.agenda()["visits"])
        answer = "Às 8h está ótimo, pode marcar a pedicure de amanhã para mim."
        booked = j.send(
            answer,
            "Reservei sua pedicure para amanhã às 8h com a Oriana.",
            job=request("book", offer=oid, services=[], consent="customer"),
            claims=[("operation", "result")],
        )
        review = j.pair.calls[1][1]
        assert review["phase"] == "plan" and "result" not in review
        assert before == [[]]
        plan = review["reading"]["agenda"]
        assert plan["day"] == day and plan["start"] == "08:00"
        assert plan["weekday"] == date.fromisoformat(day).isoweekday()
        assert plan["services"] == [FOOT] and plan["offer"] == oid
        assert plan["offsets"] == [0]
        assert plan["staff"] == [
            s["id"] for s in review["agenda"]["team"] if s["name"] == "Oriana Melo"
        ]
        assert (
            plan["staff"] and plan["staff"][0] == offered.proof["options"][0]["stages"][0]["staff"]
        )
        assert plan["consent"] == answer and not plan["condition"]
        assert booked.proof["kind"] == "receipt" and booked.proof["completed"] == "book"
        (visit,) = d.agenda()["visits"]
        assert visit["id"] == booked.proof["saved"]["id"] and visit["day"] == day
        assert (visit["start"], visit["end"]) == (480, 525)


def test_partial_offer_never_supplies_a_missing_time_staff_or_consent():
    job = agenda52.Request.model_validate(request("book", services=[], offer="choice"))
    offer = dict(id="choice", action="book", stages=[dict(id=FOOT, professional="Oriana")])
    agenda52.bind_offer(job, {"offers": [offer]})
    assert job.services == [FOOT]
    assert not job.staff and not job.offsets
    assert job.start is job.day is job.weekday is job.consent is None


def test_binding_requires_a_single_matching_choice_and_preserves_constraints():
    option = dict(
        id="choice",
        action="reschedule",
        day="2031-02-21",
        visit="v1",
        stages=[
            dict(id=FOOT, staff="first", at="08:00"),
            dict(id="s2", staff="second", at="08:30"),
        ],
    )
    job = agenda52.Request.model_validate(
        request("reschedule", services=[], start="10:00", staff=[None, "third"], offer="choice")
    )
    for choices in (
        [],
        [option, option],
        [option | {"id": "wrong"}],
        [option | {"action": "book"}],
        [option | {"subject": "other"}],
    ):
        original = job.model_dump()
        agenda52.bind_offer(job, {"offers": choices})
        assert job.model_dump() == original

    agenda52.bind_offer(job, {"offers": [option]})
    assert job.services == [FOOT, "s2"] and job.offsets == [0, 30]
    assert job.start == "10:00" and job.staff == ["first", "third"]
    assert job.visit == "v1" and job.consent is job.name is None
    entry = dict(public=option, command={})
    calendar = SimpleNamespace(delivered=lambda: {"choice": entry})
    message = "Pode trocar."
    assert agenda52._Calendar.commit(calendar, job, message) == dict(kind="not_authorized")
    job.consent = message
    assert agenda52._Calendar.commit(calendar, job, message) == dict(kind="scope")


@pytest.mark.parametrize("action", ["confirm", "cancel"])
def test_disappearing_status_target_expires_after_binding(action):
    message = "Pode fazer."
    job = agenda52.Request.model_validate(
        request(action, services=[], offer="choice", consent=message)
    )
    option = dict(
        id="choice",
        action=action,
        day="2031-02-21",
        visit="v1",
        stages=[dict(id=FOOT, staff="first", at="08:00")],
    )
    agenda52.bind_offer(job, {"offers": [option]})
    assert job.staff == ["first"]
    entry = dict(public=option, command=dict(op="status", id="internal", version=3))
    calendar = SimpleNamespace(delivered=lambda: {"choice": entry}, view={"staff": []}, future=[])
    assert agenda52._Calendar.commit(calendar, job, message) == dict(kind="expired")


def _two(d, exchange):
    day = tomorrow(d)
    text = "Sou Rita Marins. Tem pedicure amanhã às oito ou oito e quinze?"
    first = exchange(
        d,
        text,
        reply="Tenho às oito e às oito e quinze. Qual prefere?",
        job=request("slots", services=[FOOT], day=day, earliest="08:00", latest="08:15"),
        events=[event("introduction", text, value="Rita Marins")],
        present=2,
    )
    assert [o["stages"][0]["at"] for o in first.proof["options"]] == ["08:00", "08:15"]
    return first


def test_ambiguous_yes_does_not_bypass_authorization_by_picking_an_id(tmp_path, exchange):
    root = tmp_path / "ambiguous"
    with client(root) as c:
        d = setup(c, root)
        first = _two(d, exchange)
        left, right = first.state["shown"]
        denied = exchange(
            d,
            "Pode ser.",
            first.ref,
            reply="",
            job=request("book", services=[], offer=left, consent="customer"),
            authorized=False,
        )
        assert [o["id"] for o in denied.context["offers"]] == [left, right]
        assert denied.row["reading"]["agenda"]["start"] == "08:00"
        assert denied.row["effects_denied"] and not denied.row["audit"]["authorized"]
        assert not d.agenda()["visits"]


def test_two_plausible_choices_no_selection_wrong_day_then_expired(tmp_path, exchange):
    root = tmp_path / "two"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        first = _two(d, exchange)
        left, right = first.state["shown"]
        assert left != right
        ambiguous = exchange(
            d,
            "Pode ser.",
            first.ref,
            reply="Qual você prefere, oito ou oito e quinze?",
            job=request("book", services=[], offer=None, consent="customer"),
        )
        assert [o["id"] for o in ambiguous.context["offers"]] == [left, right]
        assert ambiguous.proof["kind"] == "expired"
        assert not ambiguous.row["reading"]["agenda"]["day"]
        assert not d.agenda()["visits"]
        later = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        wrong_day = exchange(
            d,
            "Marca a das oito, só que depois de amanhã.",
            first.ref,
            reply="Preciso consultar a nova data.",
            job=request("book", services=[], offer=left, day=later, consent="customer"),
        )
        assert wrong_day.row["reading"]["agenda"]["day"] == later
        assert wrong_day.proof["kind"] == "scope"
        assert not d.agenda()["visits"]
        with d.store._connect() as db:
            db.execute("UPDATE agenda_dialog SET expires=clock_timestamp()")
        expired = exchange(
            d,
            "Então pode marcar amanhã às oito.",
            first.ref,
            reply="Vou precisar conferir esse horário de novo.",
            job=request("book", services=[], offer=left, consent="customer"),
        )
        assert not expired.context["offers"]
        assert expired.proof["kind"] == "expired"
        assert not expired.row["reading"]["agenda"]["start"]
        assert not d.agenda()["visits"]
        with d.store._connect() as db:
            assert not db.execute(
                "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
            ).fetchone()


@pytest.mark.parametrize(
    "outcome", ["approve", "denied", "uncertain", "partial", "assistant", "no_consent"]
)
def test_prior_self_identification_never_supplies_consent(tmp_path, monkeypatch, outcome):
    from test_agenda52 import trace
    from test_luna_review52 import reading, vote

    root = tmp_path / "name"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        text = "Oi, aqui é Bela Freitas. Consegue pedicure amanhã antes das nove?"
        first = j.send(
            text,
            "Bela Freitas, tenho às oito.",
            job=request("slots", services=[FOOT], day=tomorrow(d), start="08:00"),
            claims=[("availability", "result")],
        )
        (oid,) = first.row["shown"]
        assert first.proof["needs_name"] and not d.agenda()["visits"]
        pair = j.pair
        pair.calls.clear()
        pair.override.clear()
        body = "Já pode agendar pra mim."
        who = "Bela Freita" if outcome == "partial" else "Bela Freitas"
        source = "h1" if outcome == "assistant" else "h0"
        pair.plan = reading(
            agenda=request(
                "book",
                services=[],
                offer=oid,
                consent=None if outcome == "no_consent" else "customer",
            ),
            refs=["customer", source],
            events=[dict(event("introduction", body, value=who), value_source=source)],
        )
        pair.override[2] = vote(
            "customer",
            source,
            "agenda",
            identity_confirmed=outcome != "uncertain",
            authorized=outcome != "denied",
            issue="Não é a titular." if outcome == "denied" else None,
        )
        ok = outcome == "approve"
        pair.reply = "Reservei para amanhã às oito." if ok else "Preciso conferir antes de agendar."
        pair.override[4] = (
            vote("customer", "result", claims=[("operation", "result")]) if ok else vote("customer")
        )
        _, reply = d.send(body, j.ref, hold=outcome in {"partial", "assistant"})
        row = trace(d)[-1][0]
        assert len(d.agenda()["visits"]) == int(ok), row
        if outcome in {"assistant", "partial"}:
            assert row["failure"] == "name_origin" and not reply
        else:
            assert pair.calls[1][1]["identity_reference"] == dict(source="h0", name="Bela Freitas")
            assert reply == pair.reply
        if ok:
            visit = d.agenda()["visits"][0]
            assert row["evidence"]["agenda_proof"]["saved"]["id"] == visit["id"]
            (card,) = d.state()["queue"]["crm"]["customers"]
            assert card["name"] == "Bela Freitas" and card["id"] == visit["customer"]
        if outcome in {"uncertain", "denied"}:
            assert row["effects_denied"] and "identity_reference" not in pair.calls[2][1]
