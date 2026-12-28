"""Two agreeing providers cannot certify a different offer or silently widen its scope."""

import pytest
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote
from test_luna_scope54 import Availability

from rj_studio_ai.livia_pg import dialogue


def trial(monkeypatch, text, *, search=("verb", "iris"), actual=None, shown=("a",), claims=True):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    names = {"verb": "Coloração", "iris": "Design"}

    class Board(Availability):
        offered = list(shown)
        carried = False

        def run(self, fn, *args):
            if fn == dialogue.agenda52.carry:
                self.carried = True
            return super().run(fn, *args)

        def execute(self, job, approved):
            assert job.op == "slots" and not approved
            return dict(
                kind="options",
                options=[
                    dict(
                        id=key,
                        action="book",
                        arrival=hour,
                        day=job.day,
                        finish="12:00",
                        stages=[
                            dict(id=s, at=(hour if not n else "11:00"), service=names[s])
                            for n, s in enumerate(actual if actual is not None else search)
                        ],
                    )
                    for key, hour in (("a", "09:00"), ("b", "09:30"))
                ],
            )

    board = Board()
    row, calls = run(
        reading(
            agenda=request("slots", services=list(search), day="2027-01-07"),
            groups=[["verb", "iris"]],
            quote_subject="self",
        ),
        vote("customer", "prices"),
        message="Quanto fica coloração e design? Que horas tem quinta?",
        history=[],
        timestamps=[],
        tools=board,
        repair=dict(message=text, shown=list(shown)),
        again=vote("result", "prices", claims=[("appointment_slot", "result")] if claims else []),
    )
    assert board.carried == bool(row["final"])
    return row, data(calls["reaudit"])


@pytest.mark.parametrize(
    "text, kwargs",
    [
        ("Tenho às 16h.", {}),
        ("Tenho às 9h ou 11h.", {}),
        ("Tenho às 9h ou 12h.", {}),
        ("Tenho às 9h ou 16:30h.", {}),
        ("Tenho às 9h ou às quatro da tarde.", {}),
        ("Na sexta dia 8 tenho às 9h.", {}),
        ("Os dois às [[vaga]].", {"search": ("iris",)}),
        ("Consigo às 16:00.", {"claims": False}),
        ("Tenho às 9h30.", {}),
        ("Tenho às 9h ou 16h.", {}),
        ("Para as 9h ou 9h30?", {"shown": ("b", "a")}),
        ("Tenho 9h.", {"shown": ("a", "b")}),
        ("Tenho 9h e 9h.", {"shown": ("a", "a")}),
        ("Tenho 16h.", {"shown": (), "claims": False}),
        ("Às 9h dá pra fazer os dois.", {"actual": ["iris"]}),
        ("Às 9h dá pra fazer os dois.", {"search": ("iris",)}),
        ("Pode ser às 9h?", {"search": ("iris",), "claims": False}),
        ("Pode ser às 9h?", {"actual": []}),
        ("Tenho [[vaga]] ou 16h.", {"search": ("iris",)}),
    ],
)
def test_wrong_literal_or_scope_is_not_deliverable(monkeypatch, text, kwargs):
    row, _ = trial(monkeypatch, text, **kwargs)
    assert not row["final"] and row["status"] == "review" and row["validation"]


def test_a_real_subset_is_explicit_before_final_review(monkeypatch):
    row, audit = trial(monkeypatch, "Na quinta tenho:\n[[vaga]]\nTe atende?", search=("iris",))
    assert row["final"] == "Na quinta tenho:\n9h só para Design\nTe atende?"
    assert audit["proposal"] == dict(message=row["final"], shown=["a"])


@pytest.mark.parametrize("literal", ["9h", "09:00", "09h00"])
def test_a_valid_offer_does_not_change_the_authors_voice(monkeypatch, literal):
    text = f"Na quinta dá às {literal} ou 9h30. Algum funciona?"
    row, _ = trial(monkeypatch, text, shown=("a", "b"))
    assert row["final"] == text


@pytest.mark.parametrize(
    "text",
    [
        "Reservei às 16h!",
        "Reservei às 10h!",
        "Pronto, [[vaga]]!",
        "Te reservei para as 16.",
        "Marquei às dezesseis horas!",
        "Marquei na sexta dia 8 às 9h!",
        "Reservei às 9h e às 10h!",
        "Reservei para as seis!",
        "Ficou às 18:15!",
        "9h não, reservei às 10h!",
        "Reservei 30/12 às 9h!",
        "Reservei às 9h e meia.",
    ],
)
def test_wrong_confirmation_stops_before_write(monkeypatch, text):
    from test_luna_conditional54 import PROOF, REVIEW, Desk, action, answer

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")

    class Morning(Desk):
        def run(self, fn, *args):
            result = super().run(fn, *args)
            if fn == dialogue.agenda52.context:
                result["offers"][0].update(
                    day="2027-01-07",
                    arrival="09:00",
                    stages=[dict(id="iris", at="09:00")],
                    finish="10:00",
                )
            return result

    desk = Morning(PROOF)
    row, _ = run(
        reading(text, agenda=action()),
        REVIEW,
        tools=desk,
        message="Pode reservar.",
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    assert not desk.calls and row["effects_denied"] and row["final"] == "Vou conferir."


def test_explicit_partial_offer_is_verified_before_reuse():
    from rj_studio_ai.livia_pg.slot_proof import bind

    selected = dict(id="x", action="book", stages=[dict(id="iris", service="Design", at="09:00")])
    context = dict(agenda=dict(offers=[selected]), reading=dict(groups=[["verb", "iris"]]))
    assert bind("Os dois às 9h?", ["x"], context)[1]
    assert bind("[[vaga]]", ["x"], context) == ("9h só para Design", None)
    assert bind("Tenho [[vaga]].", [], context)[1]
    assert bind("Pode ser às 16h?", ["x"], dict(agenda=context["agenda"]))[1]


@pytest.mark.parametrize("origin", ["operation", "visit_status", "list"])
def test_lookup_and_recovered_receipt_cannot_certify_unrelated_hour(monkeypatch, origin):
    from test_luna_identity54 import Capture
    from test_luna_review52 import answer

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    visit = dict(id="abc", day="2027-01-07", stages=[dict(id="iris", at="09:00")], finish="10:00")

    class Existing(Capture):
        def run(self, fn, *args):
            state = super().run(fn, *args)
            if fn == dialogue.agenda52.context:
                state.update(
                    offers=[],
                    visits=[visit],
                    last_operation=dict(
                        completed="book",
                        receipt_reported=False,
                        delivery_confirmed=False,
                        slot=dict(day=visit["day"], stages=[dict(at="09h00")]),
                        finish=visit["finish"],
                    ),
                )
            return state

        def execute(self, job, approved):
            assert job.op == "list" and not approved
            return dict(kind="list", visits=[visit])

    lookup = origin == "list"
    kind = "visit_status" if lookup else origin
    source = "result" if lookup else "agenda"
    claim = vote(
        source, claims=[(kind, source)], booking_claim="book" if kind == "operation" else None
    )
    wrong = "Sua reserva ficou para as 18h."
    row, _ = run(
        reading(agenda=request("list", services=[])) if lookup else reading(wrong, agenda=None),
        vote("customer", "agenda") if lookup else claim,
        message="Qual horário ficou?",
        tools=Existing(),
        repair=answer(wrong),
        again=claim,
    )
    assert not row["final"] and not row.get("receipt_reported")


def test_asked_for_end_or_stages_can_use_factual_interval_or_detail(monkeypatch):
    row, _ = trial(monkeypatch, "Das 9h às 12h.")
    assert row["final"] == "Das 9h às 12h."
    row, payload = trial(monkeypatch, "Na quinta, [[etapas]].")
    assert (
        row["final"]
        == payload["proposal"]["message"]
        == "Na quinta, Coloração às 9h e Design às 11h."
    )


def test_pending_identity_does_not_need_a_second_announcement_of_the_same_time():
    from rj_studio_ai.livia_pg.slot_proof import bind

    option = dict(
        id="current",
        action="book",
        day="2027-01-07",
        arrival="09:00",
        stages=[dict(id="verb", at="09:00"), dict(id="iris", at="10:00")],
    )
    context = dict(
        result=dict(kind="need_name", options=[option]),
        reading=dict(agenda=dict(op="book"), groups=[["verb", "iris"]]),
        prices=[dict(parts=[dict(service="service:verb"), dict(service="service:iris")])],
    )
    question = "Me diz o seu nome completo?"
    assert bind(question, ["current"], context) == (question, None)
    assert bind(question, ["current"], dict(context, reading={})) == (question, None)
    assert bind(question, ["current"], dict(context, reading=dict(groups=[["verb"]])))[1]
    assert bind("Para as 9h, qual seu nome?", ["current"], context)[1] is None
    for shown in ([], ["current"]):
        assert bind("Qual seu nome para as 10h?", shown, context)[1]
    assert bind("Seu nome para sexta?", ["current"], context)[1]
    assert bind(question, ["another"], context)[1]
    assert bind(
        question, ["current"], dict(context, result=dict(kind="options", options=[option]))
    )[1]
