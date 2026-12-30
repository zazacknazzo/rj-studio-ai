"""Exact catalog keys may name a service, never a choice or a grant of authority."""

from datetime import date, timedelta

import pytest
from test_agenda52 import request
from test_luna_decisions54 import event
from test_luna_review52 import FACTS, answer, data, reading, run, service, vote
from test_luna_scope54 import Availability
from test_luna_variant54 import variant

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize("selection", ["service:hidrata", "#0"])
def test_calendar_crm_and_quote_share_the_same_id(selection):
    key = "service:hidrata"
    facts = {key: service("hidrata", "Hidratação", 7500)}
    text = "Quanto custa a hidratação? Tem vaga na quinta?"

    class Board(Availability):
        offered = ["first"]

        def execute(self, job, approved):
            assert job.services == ["hidrata"] and job.consent is None
            proof = super().execute(job, approved)
            proof["options"][0]["stages"][0]["id"] = "hidrata"
            return proof

    row, calls = run(
        reading(
            agenda=request("slots", services=[selection], day="2027-01-07"),
            events=[event("query", key)],
            groups=[[key]],
            quote_subject="self",
        ),
        vote("customer", "prices"),
        tools=Board(),
        facts=facts,
        message=text,
        repair=dict(message="Fica R$ 75. Tenho às 9h.", shown=["first"]),
        again=vote(
            key, "prices", "result", claims=[("price", "prices"), ("appointment_slot", "result")]
        ),
    )
    assert row["final"] and row["shown"] == ["first"]
    for phase in ("audit", "reaudit"):
        audit = data(calls[phase])
        assert audit[key] == facts[key]
        assert audit["reading"]["groups"] == [["hidrata"]]
        assert audit["reading"]["agenda"]["services"] == ["hidrata"]
        assert audit["prices"][0]["parts"][0]["service"] == key
    assert [e["service"] for e in row["events"]] == ["hidrata"]
    assert row["events"][0]["quote"] == text
    assert row["quote"][0]["items"][0]["service"] == "hidrata"


def test_intake_preserves_variants_and_full_consent():
    text = "Confira os dois para mim. service:verb"
    intake = dict(
        services=["iris:rit", "service:verb"],
        day=(date.today() + timedelta(days=3)).isoformat(),
        period="tarde",
        subject="self",
        authorization="given",
        consent="customer",
        professional=None,
    )
    facts = FACTS | {"service:iris": variant("iris", 6500)}
    row, calls = run(
        reading("Vou pedir a conferência.", intake=intake),
        vote("intake_change", order_matches=True, claims=[("operation", "intake_change")]),
        message=text,
        facts=facts,
        intake=True,
    )
    assert row["appointment"]["desired_service"] == "Design · Simples · Coloração"
    assert data(calls["audit"])["reading"]["intake"]["consent"] == text
    assert [e["service"] for e in row["events"]] == ["iris:rit", "verb"]
    for change in (dict(authorization="conditional"), dict(consent="Confira os dois")):
        denied, _ = run(
            reading("Vou pedir a conferência.", intake=intake | change),
            vote("customer", order_matches=True),
            message=text,
            facts=facts,
            intake=True,
        )
        assert not denied.get("appointment") and denied["failure"] == "invalid_request"


@pytest.mark.parametrize("withdrawn,selected", [("service:iris", "iris"), ("iris", "service:iris")])
def test_equivalent_keys_cannot_bypass_a_withdrawal(withdrawn, selected):
    row, calls = run(
        reading(
            agenda=request("slots", services=[selected]),
            events=[event("withdraw", withdrawn)],
        ),
        vote("customer"),
        tools=Availability(),
    )
    assert list(calls) == ["generation"] and row["failure"] == "scope_conflict"


@pytest.mark.parametrize(
    "code,change",
    [
        ("service:nope", {}),
        ("service:iris ", {}),
        ("service:service:iris", {}),
        ("service:iris:rit", {}),
        ("service:rit", {}),
        ("service:#0", {}),
        ("service:@0", {}),
        ("service:iris", dict(id="other")),
        ("service:iris", dict(status="inactive")),
        ("service:iris", dict(availability="unavailable")),
    ],
)
@pytest.mark.parametrize("field", ["events", "groups", "agenda"])
def test_only_exact_publication_keys_can_be_expanded(code, change, field):
    facts = {"service:iris": variant("iris", 6500) | change}
    plan = reading("Tudo bem.", agenda=None)
    plan[field] = dict(
        events=[event("query", code)], groups=[[code]], agenda=request("slots", services=[code])
    )[field]
    row, calls = run(plan, vote("customer"), facts=facts, tools=Availability())
    assert list(calls) == ["generation"]
    assert row["failure"] == "invalid_service" and not row.get("final")


def test_publication_and_variant_sharing_an_id_are_ambiguous():
    item = variant("verb", 6500)
    item["price"]["variants"][0]["id"] = "iris"
    plan = dialogue.Reading.model_validate(reading(groups=[["service:iris"]]))
    with pytest.raises(ValueError, match="ambiguous_service"):
        dialogue.bind_selection(plan, FACTS | {"service:verb": item}, "Quanto?")


@pytest.mark.parametrize("collision", [False, True])
def test_service_can_itself_be_the_parent_id_of_a_variant(collision):
    facts = {"service:service": variant("iris", 6500) | dict(id="service")}
    if collision:
        facts["service:rit"] = service("rit", "Esmaltação", 6500)
    key = "service:rit"
    row, calls = run(
        reading("Design simples por R$ 65.", groups=[[key]], events=[event("query", key)]),
        vote("prices", claims=[("price", "prices")]),
        facts=facts,
        message="Quanto fica o design simples?",
    )
    if collision:
        assert list(calls) == ["generation"] and row["failure"] == "ambiguous_service"
        return
    assert row["final"] and row["events"][0]["service"] == key
    assert data(calls["audit"])["prices"][0]["parts"][0]["service"] == "service:service"
    assert row["quote"][0]["items"][0]["service"] == key


def test_recalculation_uses_same_catalog_without_rewriting_evidence_keys():
    proposal = "A coloração fica R$ 137."
    row, calls = run(
        reading("O design custa R$ 63.", groups=[["iris"]]),
        vote("customer", issue="A cliente perguntou pela coloração."),
        message="Quanto custa a coloração?",
        repair=answer(proposal) | dict(revised_groups=[["service:verb"]]),
        again=vote("prices", "service:verb", claims=[("price", "prices")]),
    )
    assert row["final"] == proposal and row["recalculation"] == [["verb"]]
    assert data(calls["reaudit"])["reading"]["groups"] == [["verb"]]
    assert row["reaudit"]["references"] == ["prices", "service:verb"]
