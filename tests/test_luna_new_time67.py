"""A sample of arrivals leaves other starts open to an independent search."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, agenda_rules, dialogue


def search(start, strict=False):
    return request(
        "slots",
        services=["verb"],
        day="2032-04-10",
        weekday=6,
        start=start,
        departure="13:00",
        strict_departure=strict,
    )


class Saturday(agenda52._Calendar):
    """Use actual availability and search arithmetic with an in-memory workday."""

    def __init__(self):
        self.store = SimpleNamespace(profile=SimpleNamespace(version=1))
        self.customer = dict(id="owner", name="Alice Luz")
        self.today = "2032-04-05"
        self.future = []
        self.worker = dict(
            id="w",
            version=1,
            name="Sol",
            days=[6],
            start=540,
            end=1140,
            breaks=[dict(start=780, end=840)],
            skills=[dict(service="verb", minutes=210, waitStart=0, waitEnd=0)],
        )
        self.service = dict(id="verb", name="Coloração", price="R$ 137,00", cents=13700)
        self.view = dict(staff=[self.worker], services=[self.service], revision=1, now=0)
        self.availability = agenda_rules.Availability(
            dict(staff={"w": self.worker}, blocks={}, visits={}, pairs=set()), "owner"
        )

    def slots(self, command):
        (item,) = command["items"]
        assert item["service"] == "verb" and item["staff"] == "w"
        stage = agenda_rules.service_item(self.worker, self.service, item["start"])
        return self.availability.slots(command["day"], [stage], datetime.fromisoformat(self.today))

    def keep(self, proof, entries, *, renew):
        assert renew and set(entries) == {o["id"] for o in proof["options"]}
        return proof


@pytest.mark.parametrize("strict", [False, True])
def test_late_start_falls_back_to_morning_without_moving_the_exit_deadline(strict):
    proof = Saturday().read(agenda52.Request(**search("10:00", strict)))
    assert proof["exact"] is False and proof["exhaustive_day"] is False
    expected = [("09:00", "12:30"), ("09:15", "12:45")]
    if not strict:
        expected.append(("09:30", "13:00"))
    assert [(o["arrival"], o["finish"]) for o in proof["options"]] == expected


def test_author_can_check_an_unlisted_arrival_and_report_its_finish(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    board = Saturday()
    offers = board.read(agenda52.Request(**search("10:00")))["options"][:2]
    monkeypatch.setattr(agenda52, "uuid4", lambda: SimpleNamespace(hex="fresh"))

    class Tools:
        current = True

        def run(self, fn, *args):
            if fn == agenda52.context:
                return dict(offers=offers, last_shown=[o["id"] for o in offers])
            assert fn == agenda52.carry and args[1] == ["fresh"]
            return True

        def execute(self, job, approved):
            assert job.op == "slots" and not approved and not job.consent and not job.offer
            return board.read(job)

    row, calls = run(
        reading(agenda=search("09:30"), refs=["customer", "h0"]),
        vote("customer", "h0", "result"),
        history=[
            dict(role="user", content="Coloração sábado 10/04/2032, saindo até 13h. Tem às 10h?"),
            dict(role="assistant", content="Posso te oferecer 9h ou 9h15."),
        ],
        message="E se eu vier às nove e meia, quando termino?",
        tools=Tools(),
        repair=dict(message="Dá às [[inicio]], termina às [[saida]].", shown=["fresh"]),
        again=vote(
            "result",
            "customer",
            claims=[("appointment_slot", "result")],
            clock_roles=["arrival", "departure"],
        ),
    )
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    wire = calls["generation"]
    props = wire["text"]["format"]["schema"]["$defs"]["Request"]["properties"]
    assert "slots" in props["op"]["enum"]
    assert "strict_departure=false" in wire["instructions"]
    assert "slots" in agenda52.OFFER_GUIDE and agenda52.OFFER_GUIDE in wire["instructions"]
    assert data(wire)["agenda"]["offers"] == offers
    assert data(calls["correction"])["result"]["exact"] is True
    assert row["final"] == "Dá às 9h30, termina às 13h."
    assert row["shown"] == ["fresh"]


def test_previous_offers_alone_cannot_prove_a_failed_search():
    offers = Saturday().read(agenda52.Request(**search("10:00")))["options"][:2]
    context = dict(agenda=dict(offers=offers), proposal=dict(shown=[], message="Não há às 9h30."))
    ballot = vote("agenda", claims=[("search_result", "agenda")])
    assert dialogue.operational_error(ballot, context)
