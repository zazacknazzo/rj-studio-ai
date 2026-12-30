"""A readback of just the reminder needs a separate proof of the new booking."""

import pytest
from test_luna_readback68 import BOOK, RECALL, ballot, denied
from test_luna_two_visits67 import FIRST, NEW, PAIR, REVIEW, Desk, attempt

ROLES = ["arrival", "previous"]
CHECK = ballot(RECALL, clock_roles=ROLES)


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "text,roles",
    [
        (PAIR, ROLES),
        (FIRST + "\n" + NEW, ROLES[::-1]),
        (
            "Na quarta, 19 de março, às 15h, reservei sua coloração. "
            "Ficou de pé seu design de sexta, 14 de março, às 9h30.",
            ROLES,
        ),
    ],
)
def test_a_separately_proved_booking_needs_no_second_draft(text, roles):
    desk, row, calls = attempt(text, review=dict(CHECK, clock_roles=roles))
    assert list(calls) == ["generation", "audit"]
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 2
    assert desk.first == Desk().first
    assert row["final"] == text and row["receipt_reported"]
    assert row["evidence"]["agenda_proof"]["saved"]["reminder"]["id"] == desk.first["id"]


@pytest.mark.parametrize(
    "text",
    [
        FIRST,
        NEW,
        PAIR.replace("19/03", "14/03"),
        PAIR.replace("14/03", "14/04"),
        PAIR.replace("15h", "15h10"),
        PAIR.replace("9h30", "15h"),
        PAIR.replace("Coloração", "Design"),
        PAIR.replace("design", "coloração"),
        PAIR.replace("Sol", "Nara"),
        PAIR.replace("Nara", "Sol"),
        PAIR + " Às 18h.",
    ],
)
def test_the_review_cannot_replace_explicit_evidence_for_either_visit(text):
    denied(text, CHECK)


@pytest.mark.parametrize(
    "review",
    [
        ballot(BOOK, clock_roles=ROLES),
        ballot(RECALL, RECALL, clock_roles=ROLES),
        ballot(dict(RECALL, services=BOOK["services"]), clock_roles=ROLES),
        ballot(dict(RECALL, professionals=BOOK["professionals"]), clock_roles=ROLES),
        ballot(dict(RECALL, starts=BOOK["starts"]), clock_roles=ROLES),
        dict(CHECK, clock_roles=ROLES[::-1]),
        dict(CHECK, clock_roles=["arrival", "other"]),
        dict(CHECK, claims=REVIEW["claims"][:1]),
        dict(CHECK, claims=REVIEW["claims"][1:]),
        dict(CHECK, booking_claim="reschedule"),
        dict(CHECK, approved=False, authorized=False, issue="Falta o aceite."),
    ],
)
def test_the_reminder_must_be_exact_and_independent_of_authority(review):
    denied(PAIR, review)


def test_change_of_owner_still_blocks_the_write_and_the_prepared_reply():
    class Changed(Desk):
        def execute(self, job, approved):
            self.first["customer"] = "different-owner"
            return super().execute(job, approved)

    desk, row, _ = attempt(PAIR, review=CHECK, desk=Changed())
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 1
    assert row["evidence"]["agenda_proof"]["kind"] == "expired"
    assert not row.get("receipt_reported") and row.get("final") != PAIR
