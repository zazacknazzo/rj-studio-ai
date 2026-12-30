"""An unchanged appointment has its own evidence, even without a spoken timetable."""

import pytest
from test_luna_identity54 import action
from test_luna_readback68 import RECALL, ballot
from test_luna_review52 import answer, data, reading, run, vote
from test_luna_two_visits67 import NEW, PAIR, REVIEW, Desk

from rj_studio_ai.livia_pg import visit_summary

ACCEPT = "Pode reservar essa opção também, sem mexer no que já combinei."
SUMMARY = NEW + " O design segue como combinado."
CHECK = ballot(scope="unchanged", clock_roles=["arrival"])


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


class Calendar(Desk):
    def execute(self, job, approved):
        self.calls.append((job.op, approved))
        return self.commit(job, ACCEPT)


def attempt(text=SUMMARY, review=CHECK, desk=None, **job):
    desk = desk or Calendar()
    row, calls = run(
        reading(text, agenda=action() | job),
        review,
        message=ACCEPT,
        tools=desk,
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    return desk, row, calls


@pytest.mark.parametrize(
    "text",
    [
        SUMMARY,
        "Nada muda no design. Sua coloração com a Sol é dia 19 de março, às 15h.",
        "Marquei sua coloração às 15h e o outro compromisso está mantido.",
        "Fica de pé o design e reservei sua coloração para as 15h.",
        "Reservei às 15h. O outro horário fica de pé. Se precisar ajustar ou mudar, me avise.",
        "A renovação da cor ficou para as 15h. O design está mantido.",
    ],
)
def test_an_unchanged_visit_requires_no_new_timetable_or_names(text):
    desk, row, calls = attempt(text)
    assert list(calls) == ["generation", "audit"]
    schema = calls["audit"]["text"]["format"]["schema"]["properties"]["visit_readback"]
    assert "unchanged" in schema["properties"]["scope"]["enum"]
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 2
    assert desk.first == Desk().first and row["final"] == text and row["receipt_reported"]
    saved = row["evidence"]["agenda_proof"]["saved"]
    assert saved["reminder"]["id"] == desk.first["id"] != saved["id"]


def test_only_the_exact_rendering_reviewed_before_commit_can_be_sent():
    text = SUMMARY.replace("19/03", "19 de março")
    authored = text.replace("15h", "[[inicio]]")
    desk, row, calls = attempt(authored)
    assert desk.calls == [("book", True)] and row["final"] == text
    reviewed = data(calls["audit"])
    assert reviewed["proposal"] == answer(text)
    assert visit_summary.readback(CHECK, dict(reviewed, authored=authored))
    for wrong in (authored, text + "!", text.replace("15h", "15:00")):
        assert not visit_summary.readback(
            CHECK, dict(reviewed, authored=authored, proposal=answer(wrong))
        )


@pytest.mark.parametrize(
    "text",
    [
        PAIR,
        SUMMARY.replace("15h", "9h30"),
        SUMMARY.replace("19/03", "14/03"),
        SUMMARY.replace("quarta-feira", "terça"),
        SUMMARY.replace("Sol", "Nara"),
        SUMMARY.replace("design", "design com a Nara"),
        SUMMARY.replace("design", "design de 19/03"),
        SUMMARY.replace("design", "design de 14 de março"),
        SUMMARY.replace("design", "coloração"),
        SUMMARY.replace("Coloração", "Design"),
        "Design confirmado às 15h. A coloração segue como combinado.",
        SUMMARY + " Custa R$ 88.",
    ],
)
def test_an_unchanged_visit_cannot_supply_or_hide_a_schedule_or_price(text):
    desk, row, _ = attempt(text)
    assert not desk.calls and row.get("final") != text and not row.get("receipt_reported")


@pytest.mark.parametrize(
    "review",
    [
        ballot(scope="new_only", clock_roles=["arrival"]),
        ballot(scope="unclear", clock_roles=["arrival"]),
        ballot(RECALL, scope="unchanged", clock_roles=["arrival"]),
        dict(CHECK, booking_claim="reschedule"),
        dict(CHECK, clock_roles=["previous"]),
        dict(CHECK, references=["customer", "conditional"]),
        dict(CHECK, references=["agenda", "conditional"]),
        dict(CHECK, claims=REVIEW["claims"][:1]),
        dict(CHECK, claims=REVIEW["claims"][1:]),
        dict(CHECK, approved=False, authorized=False, issue="Sem autorização."),
        dict(CHECK, unverified_money=True),
    ],
)
def test_each_claim_needs_its_own_authority_and_source(review):
    desk, row, _ = attempt(review=review)
    assert not desk.calls and row.get("final") != SUMMARY and not row.get("receipt_reported")


def test_the_unchanged_visit_must_still_be_current_at_commit():
    class Changed(Calendar):
        def execute(self, job, approved):
            self.first["version"] += 1
            return super().execute(job, approved)

    desk, row, _ = attempt(desk=Changed())
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 1
    assert row["evidence"]["agenda_proof"]["kind"] == "expired"
    assert row.get("final") != SUMMARY and not row.get("receipt_reported")


def test_the_receipt_must_also_cover_the_unchanged_visit():
    class Incomplete(Calendar):
        def execute(self, job, approved):
            proof = super().execute(job, approved)
            proof["saved"].pop("reminder")
            return proof

    desk, row, _ = attempt(desk=Incomplete())
    assert desk.calls == [("book", True)] and row["validation"] == "receipt_scope"
    assert not row["final"] and not row.get("receipt_reported")
