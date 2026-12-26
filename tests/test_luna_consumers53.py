"""D33. Ask for the same effects with different words and change only the decision."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import client, event, request, setup, tomorrow
from test_agenda_retire53 import FOOT, HAND, Journey
from test_agenda_team53 import fresh as isolated
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_crm52 import pytestmark as pg_only
from test_memory_pg import field

from rj_studio_ai.livia_pg import crm52, memory, memory_extract, tasks

box, crm_company, fresh = inbox, company, isolated


@pytest.mark.parametrize("author", ["Equipe", "Você"])
def test_staff_words_cannot_grant_or_fulfil_a_callback(monkeypatch, author):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    now = datetime.now(UTC)
    at = int(now.timestamp() * 1000)
    due = (now.date() + timedelta(days=4)).isoformat()
    policy = dict(generic=dict(at=at, due=due), hold=[], blocked=[])
    customer = dict(id="person", leads=[])

    def items(text, decision):
        lines = [
            dict(author="Cliente", text="Me chama amanhã?", at=at),
            dict(author=author, text=text, at=at + 100, delivery="accepted"),
        ]
        chat = dict(id="thread", messages=lines, pending=False, processing=False)
        return [(t["source"], t["due"]) for t in tasks._signals(customer, chat, now, decision)]

    for body in (
        "Conforme combinado, deixei a foto no painel.",
        "Vou te ligar amanhã.",
        "Certo!",
    ):
        assert items(body, policy) == [(f"in:thread:{at}", due)]
        assert items(body, {}) == []
        assert items(body, dict(blocked=["*"])) == []


def test_previous_modes_still_interpret_the_human_commitment(monkeypatch):
    line = dict(author="Equipe", text="Vou te ligar amanhã.", at=100)
    for legacy in ("off", "observe", "apply"):
        monkeypatch.setenv("LIVIA_INTERPRETATION", legacy)
        assert tasks._commitment([line]) == ("promise", line)


def test_inquiry_does_not_choose_between_future_visits():
    visits = [(dict(id=str(n), version=n, items=[dict(service="svc:long")]),) for n in (1, 2)]
    db = SimpleNamespace(execute=lambda *_: visits)
    batch = SimpleNamespace(customer="me", now=datetime.now(UTC))
    actions = [
        crm52.Event.model_validate(event(kind, "Esse mesmo.", service))
        for kind, service in [
            ("query", "svc"),
            ("query", "svc:long"),
            ("query", "svc:short"),
            ("interest", "svc:long"),
            ("choose", "svc:long"),
            ("refuse", "svc:long"),
        ]
    ]
    for _ in range(2):
        assert crm52._commercial_events(db, batch, {}, actions) == actions[2:]
        visits.reverse()


def test_multiline_stop_retires_even_an_already_projected_callback(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    now = datetime.now(UTC)
    at = int(now.timestamp() * 1000)
    contact = dict(id="p", name="Lia", version=1, conversation="c", kind="customer", leads=[])
    task = tasks._new(f"in:c:{at}", "p", "Retorno", "Ligar", now.date().isoformat(), kind="return")
    chat = dict(messages=[dict(author="Cliente", text="Obrigada.\nPARE!", at=at + 10)])
    db = SimpleNamespace(execute=lambda sql, *args: [(task,)] if sql.startswith("SELECT") else None)
    monkeypatch.setattr(tasks.crm_turn, "policies", lambda _: {})
    from rj_studio_ai.livia_pg import team_review

    monkeypatch.setattr(team_review, "pending_receipts", lambda *args: ())
    tasks._sync(db, {"p": contact}, {"c": chat}, now)
    assert task["status"] == "cancelled"


@pg_only
def test_same_utterance_different_decision_and_no_legacy_extractor(box, monkeypatch):
    # The inbox fixture also makes the old identity, CRM and memory parsers fatal.
    def forbidden(*args, **kwargs):
        pytest.fail("Legacy inference on the contextual route")

    monkeypatch.setattr(memory_extract, "episode", forbidden)
    monkeypatch.setattr(memory, "enrich", forbidden)
    monkeypatch.setattr(tasks, "_day", forbidden)
    monkeypatch.setattr(tasks, "mentions", forbidden)
    box.receive("Obrigada.\nPARE!")
    assert box.person is None
    box.ref = None
    due = (datetime.now(UTC).date() + timedelta(days=3)).isoformat()
    for text in ("Isso.", "Conforme aquela ideia", "Pra mim, perfeito."):
        box.turn(text, change("callback", "cut", when=due))
        assert box.callbacks() == [due]
        box.turn(text, change("refuse", "cut"))
        assert not box.callbacks()
    box.turn("Me chama amanhã, por favor.", change("query", "hair"))
    assert not box.callbacks()
    assert set(box.active()) == {"hair", "cut"}
    box.turn(
        "Minha irmã prefere dourado. O meu é azul.",
        change("preference", field="cor", value="azul"),
        change("preference", field="cor", subject="other", value="dourado"),
    )
    box.turn("Aqui é azul.", change("preference", field="novo", value="azul"), change("decline"))
    box.turn("Meu CPF", change("preference", field="sigilo", value="CPF"))
    with box.store._connect() as db:
        assert db.execute(
            "SELECT topic,value FROM care_memory WHERE customer=? AND allowed", (box.person,)
        ).fetchall() == [("preference:cor", "azul")]


@pg_only
def test_history_outside_the_authorized_window_cannot_fall_back_to_current_text(box):
    box.turn(
        "Azul ou verde?",
        change("preference", field="cor", value="verde", value_source="h77"),
    )
    with box.store._connect() as db:
        assert not db.execute(
            "SELECT topic FROM care_memory WHERE customer=?", (box.person,)
        ).fetchall()


@pg_only
def test_hidden_field_cannot_be_filled_by_guessing_an_id(box):
    for index in range(10):
        field(box.desk, f"Detalhe {index}", "text")
    hidden = field(box.desk, "Comprimento", "number", unit="cm")
    row = box.receive("São 53 cm.", change("field", field=hidden, value="53"))
    assert hidden not in {f["id"] for f in box.args["facts"]["care_context"]["fields"]}
    row.update(field_updates={hidden: "53"}, final="Anotei.")
    result = box.apply()
    assert result.get("validation") == "field_unverified" and not result["final"]
    with box.store._connect() as db:
        assert memory.values(db, box.person) == {}


@pg_only
def test_checked_price_of_a_booked_service_does_not_fork_the_lead(fresh, monkeypatch):
    root = fresh("booked")
    with client(root) as c:
        d = setup(c, root)
        j = Journey(d, monkeypatch)
        weight = field(d, "Peso", "number", unit="g")
        text = "Sou Clara Ribeiro. Tem pedicure amanhã às 14h?"
        one = j.send(
            text,
            "Tenho às 14h.",
            events=[event("introduction", text, value="Clara Ribeiro")],
            job=request("slots", day=tomorrow(d), start="14:00", services=[FOOT]),
            claims=[("availability", "result")],
        )
        yes = "Confirmo, pode reservar."
        j.send(
            yes,
            "Marquei às 14h.",
            job=request("book", services=[], offer=one.row["shown"][0], consent=yes),
            claims=[("operation", "result")],
        )
        (visit,) = d.agenda()["visits"]

        def leads():
            (card,) = d.state()["queue"]["crm"]["customers"]
            return sorted((i["service"], i["stage"]) for i in card["leads"])

        assert leads() == [(FOOT, "booked")]
        text = "Corrige o peso pra 109,65 g. E quanto sai o pé?"
        query = j.send(
            text,
            "Anotei 109,65 g. A pedicure custa R$ 45.",
            events=[
                dict(event("field", text, value="109,65"), field=weight),
                event("query", text, FOOT),
            ],
            groups=[[FOOT]],
            claims=[("operation", "field_updates"), ("price", "prices")],
        )
        assert query.row["quote"][0]["total"] == 4500
        assert d.post("inspection", conversation=j.ref)["memory"] == {weight: "109,65"}
        assert leads() == [(FOOT, "booked")]
        assert FOOT not in query.row["quote_subjects"]
        text = "E junto com mão?"
        j.send(
            text,
            "Pé e mão juntos saem por R$ 75.",
            groups=[[FOOT, HAND]],
            events=[event("query", text, s) for s in [HAND, FOOT]],
            claims=[("price", "prices")],
        )
        assert leads() == sorted([(FOOT, "booked"), (HAND, "quoted")])
        text = "Quero outra pedicure na semana seguinte."
        j.send(text, "Qual dia?", events=[event("interest", text, FOOT)])
        assert leads() == sorted([(FOOT, "booked"), (FOOT, "interest"), (HAND, "quoted")])
        assert d.agenda()["visits"] == [visit]
        assert not [t for t in d.state()["queue"]["items"] if t["status"] == "open"]
