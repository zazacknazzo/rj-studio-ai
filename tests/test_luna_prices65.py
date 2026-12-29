"""Owner-scoped charge evidence, clock units and independently audited arithmetic."""

import pytest
from test_luna_identity54 import action
from test_luna_review52 import FACTS, answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, dialogue
from rj_studio_ai.livia_pg.money import source_amounts


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def budget_vote(**changes):
    return vote(
        "prices",
        "customer",
        "service:verb",
        claims=[("price", "prices"), ("fact", "service:verb")],
        quoted=[1],
        clock_roles=["duration"],
        budget=dict(
            reference="customer", limit_cents=17050, roles=["balance", "price_within"], basis=[1]
        )
        | changes,
    )


def test_typed_balance_can_precede_its_total_and_a_duration():
    text = "Ainda restam R$ 33,50. A coloração custa R$ 137 e leva 2h15."
    row, calls = run(
        reading(text, groups=[["iris"], ["verb"]], quote_subject="self", agenda=None),
        budget_vote(),
        tools=ReadDesk(),
        message="Separei R$ 170,50 para a cor. Quanto resta e quanto demora?",
        facts=FACTS | {"service:verb": dict(FACTS["service:verb"], duration="fixed", minutes=135)},
    )
    assert list(calls) == ["generation", "audit"]
    assert row["final"] == text
    assert [q["total"] for q in row["quote"]] == [13700]
    assert data(calls["audit"])["clock_labels"] == ["2h15"]


def test_shortfall_with_one_exact_basket_needs_the_current_ceiling():
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    ballot = vote(
        "prices",
        "h0",
        claims=[("price", "prices")],
        budget=dict(reference="h0", limit_cents=18975, roles=["price_over", "shortfall"]),
    )
    proof = dict(calculations=prices, h0=dict(role="user", content="Reservei R$ 189,75 para isso."))
    text = "O conjunto sai por R$ 200, faltariam R$ 10,25."
    assert not dialogue.price_error(text, prices, {"prices", "h0"}, ballot, proof)
    proof["customer"] = "Consegui mais. Agora tenho R$ 205."
    assert dialogue.price_error(text, prices, {"prices", "h0"}, ballot, proof)


@pytest.mark.parametrize(
    "update",
    [
        dict(text="R$ 33,51 e R$ 137"),
        dict(text="R$ 33,50 e R$ 137,01"),
        dict(text="R$ 107,50 e R$ 137", ballot=budget_vote(basis=[0])),
        dict(ballot=budget_vote(basis=None)),
        dict(ballot=budget_vote(roles=["shortfall", "price_within"])),
        dict(ballot=budget_vote(roles=["balance", "price_over"])),
        dict(ballot=dict(budget_vote(), references=["prices"])),
        dict(ballot=dict(budget_vote(), unverified_money=True)),
        dict(source="Separei 170,50."),
        dict(source="R$ 170,50 ou R$ 200."),
        dict(source="R$ 170,49."),
    ],
)
def test_a_balance_cannot_replace_an_independently_proven_total_or_source(update):
    choices = dialogue.calculate([["iris"], ["verb"]], FACTS)
    proof = dict(calculations=choices, customer=update.get("source", "R$ 170,50"))
    assert dialogue.price_error(
        update.get("text", "R$ 33,50 e R$ 137"),
        choices[1:],
        {"customer", "prices"},
        update.get("ballot", budget_vote()),
        proof,
    )


@pytest.mark.parametrize("hour", ["7 da noite", "oito da manhã", "4 da tarde", "03 da madrugada"])
def test_day_period_qualifies_just_the_corresponding_hour(hour):
    assert source_amounts(hour) == set()
    assert source_amounts(f"{hour}. Tenho 7.") == {700}
    assert source_amounts(f"Posso gastar R$ 7. Pode ser {hour}?") == {700}


class ReadDesk:
    current = True

    def __init__(self, cents=(13700, 6300)):
        # The calendar receives only the current owner's future visits from CaptureTurn.
        cal = self.cal = agenda52._Calendar.__new__(agenda52._Calendar)
        cal.view = dict(staff=[dict(id="st", version=2, name="Sol")], services=[])
        cal.future = [
            dict(
                id="internal",
                version=4,
                day="2027-02-03",
                status="confirmed",
                end=945,
                items=[
                    dict(
                        service=code,
                        start=780 + i * 120,
                        name=FACTS["service:" + code]["name"],
                        staff="st",
                        cents=unit,
                    )
                    for i, (code, unit) in enumerate(zip(["verb", "iris"], cents, strict=False))
                ],
            )
        ]
        cal.delivered = lambda: {}
        cal.available = lambda entries: entries
        cal.remember = lambda proof: proof

    def run(self, method, *args):
        if method is agenda52.context:
            return dict(visits=self.cal.visits(), offers=[])
        assert method is agenda52.carry
        self.cited = args[2]
        return True

    def execute(self, job, approved):
        assert not approved
        if job.op == "list":
            return self.cal.read(job)
        assert job.op == "slots"
        return dict(
            kind="options",
            options=[
                dict(
                    id="choice",
                    action="book",
                    arrival="16:00",
                    day=job.day,
                    finish="16:45",
                    stages=[dict(id="iris", service="Design", at="16:00")],
                )
            ],
        )


def query(op, **options):
    return action() | dict(op=op, offer=None, consent=None) | options


@pytest.mark.parametrize("price,ok", [("63", True), ("63,01", False), ("137", False)])
def test_checked_new_slot_with_an_unrelated_visit_and_a_day_period(price, ok):
    text = f"Para design há vaga às 16h por R$ {price}."
    row, calls = run(
        reading(agenda=query("slots", day="2027-02-05", services=["iris"], start="16:00")),
        vote("customer", "result"),
        message="Consigo design dia 5 de fevereiro, 4 da tarde?",
        history=[
            dict(role="user", content="Aceito."),
            dict(role="assistant", content="Reservado."),
        ],
        tools=ReadDesk((13700,)),
        repair=dict(message=text, shown=["choice"]),
        again=vote(
            "result",
            "prices",
            claims=[("appointment_slot", "result"), ("price", "prices")],
            clock_roles=["arrival"],
            budget=dict(reference="h0", limit_cents=6300, roles=["price"]),
        ),
    )
    assert len(calls) == 4
    assert bool(row["final"]) is ok and bool(row.get("quote")) is ok
    if ok:
        assert row["final"] == text and row["quote"][0]["total"] == 6300


def report(text, *, desk=None, groups=None, denied=False, refs=("prices",)):
    ballot = vote("result", *refs, claims=[("visit_status", "result")], clock_roles=["arrival"])
    ballot["claims"].append(dict(category="price", references=list(refs)))
    return run(
        reading(agenda=query("list"), groups=groups or [], quote_subject="self"),
        vote("result", issue="Escopo incerto.", authorized=False) if denied else vote("result"),
        message="Em que horário começa minha visita de fevereiro? Qual é o valor combinado?",
        history=[],
        timestamps=[],
        tools=desk or ReadDesk(),
        repair=answer(text),
        again=vote("customer") if denied else ballot,
    )


@pytest.mark.parametrize("refs", [("prices",), ("service:verb", "service:iris")])
@pytest.mark.parametrize("detail", ["", " São R$ 137 pela cor e R$ 63 pelo design."])
def test_list_can_recall_the_verified_basket_without_opening_a_new_quote(refs, detail):
    text = "Sua coloração e o design começam às 13h e custam R$ 200 juntos." + detail
    desk = ReadDesk()
    row, calls = report(text, refs=refs, desk=desk)
    assert row["final"] == text and not row.get("quote") and not row.get("receipt_reported")
    assert desk.cited["visits"] == desk.cal.visits()
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    for phase in ("correction", "reaudit"):
        body = data(calls[phase])
        assert "visit_charges" not in body["result"]
        assert body["prices"] == [
            dict(
                dialogue.calculate([["verb", "iris"]], FACTS)[0],
                visit=body["result"]["visits"][0]["id"],
            )
        ]


@pytest.mark.parametrize(
    "stored,amount",
    [
        ((13700, 6300), "200,01"),
        ((13699, 6301), "200"),
        ((None, 6300), "200"),
        ((6300, 13700), "200"),
        ((13699,), "137"),
    ],
)
def test_a_publication_alone_or_an_equal_sum_cannot_reprice_the_visit(stored, amount):
    services = ["verb", "iris"][: len(stored)]
    row, _ = report(
        f"Sua visita está para as 13h, por R$ {amount}.",
        desk=ReadDesk(stored),
        groups=[services],
        refs=["service:" + s for s in services],
    )
    assert not row["final"] and not row.get("quote")


def test_veto_discards_visit_prices_and_the_private_result():
    row, calls = report("Vou precisar confirmar os detalhes.", denied=True)
    assert row["effects_denied"] and not row.get("quote")
    for phase in ("correction", "reaudit"):
        body = data(calls[phase])
        assert "result" not in body and not body["prices"]


def test_each_visit_has_its_own_version_and_charges():
    desk = ReadDesk()
    first = desk.cal.future[0]
    desk.cal.future.append(dict(first, id="next", day="2027-02-10", items=first["items"][:1]))
    job = agenda52.Request.model_validate(query("list", name=None))
    proof = desk.cal.read(job)
    a, b = proof["visits"]
    prices = dialogue._list_prices(proof, FACTS, [])
    assert [(g["visit"], g["total_cents"]) for g in prices] == [(a["id"], 20000), (b["id"], 13700)]
    a["id"] = "another-version"
    assert dialogue._list_prices(proof, FACTS, []) == prices[1:]
    b["status"] = "cancelled"
    assert not dialogue._list_prices(proof, FACTS, [])
    job.subject = "other"
    assert desk.cal.read(job) == dict(kind="restricted")
