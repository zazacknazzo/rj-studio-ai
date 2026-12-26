"""An appointment ID cannot override structured constraints in a status query."""

import os
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, request, setup, tomorrow
from test_agenda52 import exchange as simulated_exchange
from test_agenda_team53 import fresh as isolated
from test_agenda_team53 import panel

from rj_studio_ai.livia_pg import agenda52

exchange = simulated_exchange
fresh = isolated


def fixture():
    cal = object.__new__(agenda52._Calendar)
    cal.view = dict(
        services=[dict(id="f-23", name="Pedicure"), dict(id="f-82", name="Manicure")],
        staff=[dict(id="a", name="Sol", version=2), dict(id="b", name="Lia", version=3)],
    )
    visit = dict(
        id="visit",
        version=3,
        day="2032-04-06",
        start=780,
        end=855,
        items=[
            dict(service="f-23", staff="a", start=780),
            dict(service="f-82", staff="b", start=825),
        ],
    )
    cal.future = [visit]
    cal.keep = lambda proof, *args, **kwargs: proof
    cal.remember = lambda proof, **kwargs: proof
    return cal, dict(
        visit=agenda52._ref(visit),
        day=visit["day"],
        weekday=2,
        start="13:00",
        offsets=[0, 45],
        staff=[agenda52._ref(s) for s in cal.view["staff"]],
        earliest="13:00",
        latest="13:00",
        departure="14:15",
    )


@pytest.mark.parametrize("action", ["check_cancel", "check_confirm"])
@pytest.mark.parametrize(
    "change",
    [
        dict(day="2032-04-13"),
        dict(weekday=3),
        dict(start="13:45"),
        dict(earliest="13:01"),
        dict(latest="12:59"),
        dict(departure="14:14"),
        dict(offsets=[0, 30]),
        dict(staff=[None]),
        dict(staff=[None, "wrong"]),
    ],
)
def test_status_query_never_mints_a_choice_for_a_different_visit(action, change):
    cal, valid = fixture()
    original = request(action, **valid)
    checked = cal.read(agenda52.Request.model_validate(original))
    assert checked["kind"] == "check"
    assert checked["options"][0]["visit"] == valid["visit"]
    mismatch = cal.read(agenda52.Request.model_validate(original | change))
    assert mismatch["kind"] == "scope" and not mismatch.get("options")


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
def test_contradictory_check_retires_old_cancellation_before_next_approval(fresh, exchange):
    root = fresh("appointments")
    with panel(root, capture=True) as c:
        d = setup(c, root)
        day = tomorrow(d)
        other = (date.fromisoformat(day) + timedelta(days=7)).isoformat()
        intro = "Sou Tina Luz. Tem como fazer pé e mão amanhã às duas?"
        first = exchange(
            d,
            intro,
            reply="As duas às 14h com a Oriana.",
            job=request("slots", day=day, start="14:00"),
            events=[event("introduction", intro, value="Tina Luz")],
        )
        ref = first.ref
        exchange(
            d,
            "Pode marcar os dois.",
            ref,
            reply="Agendei os dois.",
            job=request("book", offer=first.state["shown"][0], consent="customer", services=[]),
        )
        listed = exchange(
            d,
            "O que ficou?",
            ref,
            reply="Pé e mão amanhã às duas.",
            job=request("list", services=[]),
        )
        vid = listed.proof["visits"][0]["id"]
        earlier = exchange(
            d,
            "Talvez eu precise cancelar.",
            ref,
            reply="Cancelo a visita de amanhã?",
            job=request("check_cancel", visit=vid, day=day, start="14:00"),
        )
        (old,) = earlier.state["shown"]
        changed = exchange(
            d,
            "Na verdade eu quis dizer a da semana que vem.",
            ref,
            reply="Você pode conferir o dia da visita?",
            job=request("check_cancel", visit=vid, day=other, start="14:00"),
        )
        selected = (changed.proof.get("options") or [{"id": old}])[0]["id"]
        attempted = exchange(
            d,
            "Isso, pode cancelar a da semana que vem.",
            ref,
            reply="Vou conferir a visita antes.",
            job=request("cancel", services=[], offer=selected, consent="customer"),
        )
        (visit,) = d.agenda()["visits"]
        assert (visit["day"], visit["version"], visit["status"]) == (day, 1, "confirmed")
        assert changed.proof["kind"] == "scope" and not changed.proof.get("options")
        assert not attempted.context["offers"] and attempted.proof["kind"] == "expired"
