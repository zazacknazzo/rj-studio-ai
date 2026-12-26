"""A guessed field identifier must not become an unverified memory revocation."""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_crm52 import pytestmark as pg_only
from test_memory_pg import field

from rj_studio_ai.livia_pg import crm52, dialogue, memory

box, crm_company, pytestmark = inbox, company, pg_only


def saved(box, key):
    with box.store._connect() as db:
        return db.execute(
            "SELECT state,allowed FROM care_memory WHERE customer=? AND topic=?",
            (box.person, key),
        ).fetchall()


def test_revoke_outside_the_visible_fields_cannot_bypass_the_independent_vote(box):
    for index in range(10):
        field(box.desk, f"Detalhe {index}", "text")
    key = field(box.desk, "Peso", "number", unit="g")
    box.turn("Oi.")
    with box.store._connect() as db:
        memory._insert(
            db,
            box.person,
            key,
            "Peso",
            "182,75",
            "field",
            datetime.now(UTC) - timedelta(days=1),
            360,
            field_version=1,
        )
    assert saved(box, key) == [("active", True)]
    row = box.receive("Só uma dúvida sobre a ficha.", change("revoke", field=key))
    context = box.args["facts"]
    assert key not in {entry["id"] for entry in context["care_context"]["fields"]}
    events = [crm52.Event.model_validate(e) for e in row["events"]]
    assert not dialogue.removal_candidates(events, context)
    assert box.apply()["validation"] == "removal_unverified"
    assert saved(box, key) == [("active", True)]
    # Even an invented positive vote cannot add a field to the authorized projection.
    row = box.receive(
        "Só uma dúvida sobre a ficha.", change("revoke", field=key), removals_confirmed=True
    )
    row["field_updates"] = {key: None}
    assert box.apply()["validation"] == "removal_unverified"
    assert saved(box, key) == [("active", True)]


def test_refusal_unknown_topics_and_wrong_owner_cannot_clear_personal_data(box):
    key = field(box.desk, "Peso", "number", unit="g")
    box.turn(
        "Tenho 82,75 g. Prefiro lilás, mas hoje quero azul.",
        change("field", field=key, value="82,75"),
        change("preference", field="tom", value="lilás"),
        change("temporary", field="tom", value="azul"),
    )
    active = [("active", True)]
    topic = "preference:tom"
    temporary = "temporary:tom"
    for delta, confirmed, targets in (
        (change("revoke", field=key), False, [key]),
        (change("revoke", field=key), True, []),
        (change("revoke", field=key, subject="other"), True, [key]),
        (change("revoke", field=key, condition="se for preciso"), True, [key]),
        (change("revoke", field=key, value="82,75"), True, [key]),
        (change("revoke", field="preference:invented"), True, []),
        (change("revoke", field=topic), True, [key]),
    ):
        row = box.receive("Só uma dúvida sobre a ficha.", delta, removals_confirmed=confirmed)
        row.update(field_updates=dict.fromkeys(targets), final="Retirei.")
        result = box.apply()
        assert result["status"] == "review" and not result["final"]
        assert saved(box, key) == saved(box, topic) == saved(box, temporary) == active

    box.turn("Esquece minha cor só de hoje.", change("revoke", field=temporary))
    assert saved(box, temporary) == [("inactive", False)]
    assert saved(box, topic) == saved(box, key) == active
    row = box.receive(
        "Retire o peso e minha preferência de cor.",
        change("revoke", field=key),
        change("revoke", field=topic),
        removals_confirmed=True,
    )
    row["field_updates"] = {key: None}
    result = box.apply()
    assert result["status"] == "approved" and result["crm"]["memory_changes"] == 2
    assert saved(box, key) == saved(box, topic) == [("inactive", False)]


def test_service_withdrawal_does_not_need_or_grant_memory_permission(box):
    key = field(box.desk, "Peso", "number", unit="g")
    question = box.receive(
        "Guarde 82,75 g e consulte sobre a progressiva.",
        change("field", field=key, value="82,75"),
        change("consultation", "hair", value="Qual técnica?"),
    )
    question["consultation"] = dict(service="hair", question="Qual técnica?")
    box.apply()
    assert "hair" in box.active() and saved(box, key) == [("active", True)]
    row = box.receive(
        "Retiro meu pedido sobre progressiva. Não precisa consultar.",
        change("withdraw", "hair"),
        change("revoke", "hair"),
    )
    pending = box.args["facts"]["pending_consultation"]
    assert set(pending) == {"service", "version"} and pending["service"] == "hair"
    row.update(
        final="Tudo bem, deixamos essa avaliação de lado.",
        version=str(box.store.profile.version),
        withdraw_consultation=pending,
    )
    result = box.apply()
    assert result["status"] == "approved" and result["final"], result.get("validation")
    assert "hair" in result["crm"]["blocked"] and "hair" not in box.active()
    assert not result["crm"]["generic"] and not box.callbacks()
    assert result["crm"]["memory_changes"] == 0
    assert saved(box, key) == [("active", True)]
    (task,) = [t for t in box.desk.state()["queue"]["items"] if t["kind"] == "technical"]
    assert task["status"] == "cancelled" and task["version"] == pending["version"] + 1


def test_service_only_revocation_needs_an_exact_unconditional_self_withdrawal(box):
    key = field(box.desk, "Peso", "number", unit="g")
    box.turn(
        "Guarde 82,75 g, prefiro loiro e quero saber sobre a progressiva.",
        change("field", field=key, value="82,75"),
        change("preference", field="hair", value="loiro"),
        change("query", "hair"),
    )
    cancel, duplicate = change("withdraw", "hair"), change("revoke", "hair")
    for events in (
        [duplicate],
        [cancel, dict(duplicate, service="cut")],
        [cancel, dict(duplicate, field=key)],
        [cancel, dict(duplicate, subject="other")],
        [cancel, dict(duplicate, condition="se der")],
        [dict(cancel, subject="other"), duplicate],
        [dict(cancel, condition="se der"), duplicate],
        [dict(cancel, service=None), dict(duplicate, service=None)],
        [dict(cancel, service="invalid"), dict(duplicate, service="invalid")],
        [cancel, dict(duplicate, quote="minha ficha")],
    ):
        row = box.receive("Só uma dúvida sobre minha ficha.", *events)
        row.update(final="Retirei.")
        result = box.apply()
        assert result["validation"] == "removal_unverified" and not result["final"]
        assert "hair" in box.active()
        assert not result["crm"]["generic"] and not box.callbacks()
        assert saved(box, key) == saved(box, "preference:hair") == [("active", True)]

    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    box.turn("Pode me ligar sobre a progressiva.", change("callback", "hair", when=due))
    assert box.callbacks() == [due]
    closed = box.turn("Desisti da progressiva.", duplicate, cancel)
    assert "hair" in closed["crm"]["blocked"] and "hair" not in box.active()
    assert not closed["crm"]["generic"] and not box.callbacks()
    assert saved(box, key) == saved(box, "preference:hair") == [("active", True)]


def test_stale_consultation_withdrawal_stops_before_effects(box, monkeypatch):
    from rj_studio_ai.livia_pg import team_review

    box.turn("Quero saber sobre a progressiva.", change("query", "hair"))
    prior = box.active()
    row = box.receive(
        "Sou Duda Reis, retiro o pedido.",
        change("introduction", value="Duda Reis"),
        change("withdraw", "hair"),
        change("revoke", "hair"),
    )
    row.update(final="Retirei.", withdraw_consultation=dict(service="hair", version=1))
    calls = []

    def stale(db, batch, inbound, proposal, events):
        assert proposal is row and inbound == box.inbound and batch.customer == box.person
        calls.append([e.kind for e in events])
        return False

    monkeypatch.setattr(team_review, "withdraw", stale, raising=False)
    result = box.apply()
    assert calls == [["introduction", "withdraw", "revoke"]]
    assert result["status"] == "superseded" and not result["final"]
    assert prior == box.active()
    with box.store._connect() as db:
        assert db.execute("SELECT name FROM crm_contacts WHERE id=?", (box.person,)).fetchone() == (
            "",
        )


def test_move_search_keeps_one_booked_opportunity_and_allows_independent_queries(
    tmp_path, monkeypatch
):
    from test_agenda52 import client, event, request, setup, tomorrow
    from test_agenda_retire53 import FOOT, HAND, Journey

    root = tmp_path / "move"
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        day = tomorrow(d)
        opening = "Sou Lara Lima, tem manicure às 14h amanhã?"
        first = j.send(
            opening,
            "Tenho às 14h.",
            events=[event("introduction", opening, value="Lara Lima")],
            job=request("slots", day=day, start="14:00", services=[HAND]),
            claims=[("availability", "result")],
        )
        yes = "Pode marcar essa manicure."
        j.send(
            yes,
            "Agendei para as 14h.",
            job=request("book", services=[], offer=first.row["shown"][0], consent=yes),
            claims=[("operation", "result")],
        )
        (original,) = d.agenda()["visits"]

        def leads():
            (person,) = d.state()["queue"]["crm"]["customers"]
            return sorted((v["service"], v["stage"]) for v in person["leads"])

        assert leads() == [(HAND, "booked")]
        listing = j.send(
            "O que está marcado?",
            "A manicure das 14h.",
            job=request("list", services=[]),
            claims=[("fact", "result")],
        )
        (target,) = listing.proof["visits"]
        move = request("slots", day=day, start="15:00", services=[HAND], visit=target["id"])
        message = "Se eu trocasse a manicure para 15h, teria vaga? Não muda ainda."
        attempt = j.send(
            message,
            "Tem às 15h. Mantive sua reserva.",
            events=[event("query", message, HAND)],
            job=move,
            claims=[("availability", "result")],
        )
        assert attempt.proof["options"][0]["action"] == "reschedule"
        assert leads() == [(HAND, "booked")]
        assert HAND not in attempt.row["quote_subjects"]
        tight = "E se eu só tiver dez minutos às 15h?"
        empty = j.send(
            tight,
            "Não achei nenhuma opção que caiba nesse intervalo.",
            job=dict(move, services=[], earliest="15:00", latest="15:00", departure="15:10"),
            events=[event("query", tight, HAND)],
            claims=[("search_result", "result")],
        )
        assert empty.proof["options"] == [] and leads() == [(HAND, "booked")]
        other = "E se mudar para 16h? Também queria saber se fazem pedicure."
        j.send(
            other,
            "Tem às 16h e fazemos pedicure.",
            job=dict(move, start="16:00"),
            events=[event("query", other, FOOT)],
            claims=[("availability", "result"), ("fact", "service:" + FOOT)],
        )
        assert leads() == sorted([(HAND, "booked"), (FOOT, "interest")])
        j.send(
            "E outra manicure às 17h, além dessa?",
            "Às 17h tem também.",
            job=request("slots", day=day, start="17:00", services=[HAND]),
            claims=[("availability", "result")],
        )
        assert leads() == sorted([(HAND, "booked"), (HAND, "interest"), (FOOT, "interest")])
        assert d.agenda()["visits"] == [original]
