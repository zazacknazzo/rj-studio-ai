"""A status check is not a write. A move has one receipt and one active visit."""

import os
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, request, setup, tomorrow
from test_agenda52 import exchange as simulated_exchange
from test_agenda_coordinates54 import fixture
from test_agenda_team53 import fresh as isolated
from test_agenda_team53 import panel

from rj_studio_ai.livia_pg import agenda52

exchange = simulated_exchange
fresh = isolated


@pytest.mark.parametrize("action", ["cancel", "confirm"])
def test_visit_reference_alone_can_only_produce_a_fresh_check(action):
    calendar, target = fixture()
    calendar.delivered = lambda: {}
    raw = request(action, **target, consent="customer")

    def execute(**changes):
        return calendar.commit(agenda52.Request.model_validate(raw | changes), "customer")

    checked = execute()
    assert checked["kind"] == "check" and checked["requires_acceptance"]
    (option,) = checked["options"]
    assert option["action"] == action and option["visit"] == target["visit"]
    assert execute(offer="superseded") == dict(kind="expired")
    assert execute(visit="stale") == dict(kind="expired")
    assert execute(start="15:00") == dict(kind="scope")
    assert execute(subject="other") == dict(kind="restricted")
    assert execute(condition="se for possível") == dict(kind="expired")


@pytest.mark.parametrize("change", [dict(id="another"), dict(version=5), dict(start=780, end=855)])
def test_no_transfer_claim_without_an_exact_predecessor_and_time_change(change):
    calendar, _ = fixture()
    current = dict(calendar.future[0], start=900, end=975, version=4)
    receipt = calendar.make_receipt(current | change, "reschedule")
    assert "replaced_slot" not in receipt


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
def test_replaced_time_survives_replay_and_last_operation_but_not_new_version(fresh, exchange):
    root = fresh("transfer")
    with panel(root, capture=True) as c:
        desk = setup(c, root)
        day = tomorrow(desk)
        intro = "Sou Dália Lima. Tem pé e mão amanhã às dez?"
        initial = exchange(
            desk,
            intro,
            reply="Tem às dez com a Oriana.",
            job=request("slots", day=day, start="10:00"),
            events=[event("introduction", intro, value="Dália Lima")],
        )
        ref = initial.ref
        book = "Pode marcar as duas."
        saved = exchange(
            desk,
            book,
            ref,
            reply="Agendei as duas das 10h às 11h15.",
            job=request("book", consent=book, offer=initial.state["shown"][0]),
        )
        assert saved.proof["completed"] == "book"
        assert saved.proof["status"] == "confirmed" and saved.proof["finish"] == "11:15"
        assert "replaced_slot" not in saved.proof
        listing = exchange(
            desk, "Como ficou?", ref, reply="Amanhã das 10h às 11h15.", job=request("list")
        )
        (visit,) = listing.proof["visits"]
        assert visit["finish"] == listing.context["last_operation"]["finish"] == "11:15"
        assert listing.context["last_operation"]["status"] == "confirmed"
        offer = exchange(
            desk,
            "Prefiro à tarde, às três.",
            ref,
            reply="Pode ser às 15h?",
            job=request("slots", day=day, start="15:00", visit=visit["id"]),
        )
        move = "Pode trocar."
        job = request("reschedule", consent=move, offer=offer.state["shown"][0])
        moved = exchange(desk, move, ref, reply="Troquei as 10h pelas 15h.", job=job)
        old = dict(day=day, start="10:00", finish="11:15")
        assert moved.proof["completed"] == "reschedule"
        assert moved.proof["replaced_slot"] == old
        assert moved.proof["finish"] == "16:15" and not moved.proof["cancelled"]
        assert moved.proof["saved"] == dict(id=saved.proof["saved"]["id"], version=2)
        assert moved.state["receipt"]["replaced_slot"] == old
        replay = agenda52.execute(
            desk.store,
            SimpleNamespace(inbound_message_id=moved.inbound),
            SimpleNamespace(body=move),
            lambda: True,
            agenda52.Request.model_validate(job),
            approved=True,
        )
        assert replay == moved.proof
        updated = exchange(
            desk, "Qual ficou?", ref, reply="O das 15h, até 16h15.", job=request("list")
        )
        assert updated.context["last_operation"]["replaced_slot"] == old
        (current,) = updated.proof["visits"]
        assert current["finish"] == "16:15"
        check = exchange(
            desk,
            "Desisti. Preciso cancelar.",
            ref,
            reply="Cancelo as duas amanhã às 15h?",
            job=request("check_cancel", visit=current["id"]),
        )
        (active,) = desk.agenda()["visits"]
        assert check.proof["requires_acceptance"] and active["status"] == "confirmed"
        cancel = "Sim, cancele."
        done = exchange(
            desk,
            cancel,
            ref,
            reply="Cancelei a visita.",
            job=request("cancel", consent=cancel, offer=check.state["shown"][0]),
        )
        assert done.proof["status"] == "cancelled" and done.proof["cancelled"]
        assert "replaced_slot" not in done.proof
        assert agenda52.execute(
            desk.store,
            SimpleNamespace(inbound_message_id=moved.inbound),
            SimpleNamespace(body=move),
            lambda: True,
            agenda52.Request.model_validate(job),
            approved=True,
        ) == dict(kind="expired")


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
def test_later_alternatives_do_not_prove_the_first_available_time(fresh, exchange):
    from test_agenda_pg import post

    root = fresh("sample")
    with panel(root, capture=True) as c:
        desk = setup(c, root)
        day = tomorrow(desk)
        staff = next(s["id"] for s in desk.agenda()["staff"] if s["name"] == "Oriana Melo")
        post(c, "block", day=day, staff=staff, start=840, end=900, reason="Reunião")
        options = exchange(
            desk,
            "Pé e mão às duas?",
            reply="Pode ser às três?",
            job=request("slots", day=day, start="14:00"),
        )
        assert options.proof["requested_start"] == "14:00"
        assert not options.proof["exact"] and not options.proof["exhaustive_day"]
        assert options.proof["options"][0]["arrival"] == "15:00"
        earlier = exchange(
            desk,
            "E às dez?",
            options.ref,
            reply="Às dez também dá.",
            job=request("slots", day=day, start="10:00"),
        )
        assert earlier.proof["exact"] and not earlier.proof["exhaustive_day"]
        assert not desk.agenda()["visits"]
