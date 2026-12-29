"""The independent reviewer links the customer's words to two distinct visits."""

import pytest
from test_luna_review52 import data
from test_luna_two_visits67 import ACCEPT, PAIR, REVIEW, Desk, attempt

BOOK = dict(
    source="conditional",
    day="2031-03-19",
    services=["verb"],
    starts=["15:00"],
    professionals=["Sol"],
)
RECALL = dict(
    source="agenda",
    day="2031-03-14",
    services=["iris"],
    starts=["09:30"],
    professionals=["Nara"],
)
COLOR = "Já reservei seu horário com a Sol para renovar o tom em 19/03 às 15h."
BROWS = "Em 14/03 às 9h30 a Nara te espera para dar forma às sobrancelhas."


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def ballot(*mentions, scope="book_and_recall", **changes):
    readback = dict(scope=scope, mentions=list(mentions))
    return dict(REVIEW, visit_readback=readback) | changes


def denied(text, review):
    desk, row, _ = attempt(text, review=review)
    assert not desk.calls and desk.view["visits"] == [Desk().first]
    assert not row.get("receipt_reported") and row.get("final") != text


@pytest.mark.parametrize(
    "text,mentions",
    [
        (COLOR + " " + BROWS, [BOOK, RECALL]),
        (BROWS + "\n" + COLOR, [RECALL, BOOK]),
        (
            "A Sol vai renovar seu tom em 19/03 às 15h. Em 14/03 às 9h30 cuidamos do seu olhar.",
            [BOOK, dict(RECALL, professionals=[])],
        ),
        (
            "O desenho das sobrancelhas segue em 14/03 às 9h30. Reservei a cor em 19/03 às 15h.",
            [dict(RECALL, professionals=[]), dict(BOOK, professionals=[])],
        ),
    ],
)
@pytest.mark.parametrize("references", [REVIEW["references"], ["agenda", "conditional"]])
def test_readback_supports_free_wording_and_either_order(text, mentions, references):
    desk, row, calls = attempt(text, review=ballot(*mentions, references=references))
    assert list(calls) == ["generation", "audit"]
    assert "visit_readback" in calls["audit"]["text"]["format"]["schema"]["properties"]
    assert "visit_readback" not in calls["generation"]["text"]["format"]["schema"]["properties"]
    assert data(calls["audit"])["customer"] == ACCEPT
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 2
    assert desk.first == Desk().first
    assert row["final"] == text and row["receipt_reported"]
    saved = row["evidence"]["agenda_proof"]["saved"]
    assert saved["id"] == "private-new" and saved["reminder"]["id"] == desk.first["id"]


@pytest.mark.parametrize(
    "before,after",
    [
        ("19/03", "18/03"),
        ("14/03", "14/04"),
        ("19/03", "19/03/2032"),
        ("14/03", "19/03"),
        ("15h", "15:15"),
        ("9h30", "09:45"),
        ("9h30", "15h"),
    ],
)
def test_reviewer_cannot_correct_explicit_numbers_silently(before, after):
    text = (COLOR + " " + BROWS).replace(before, after)
    denied(text, ballot(BOOK, RECALL))


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("field", ["source", "day", "services", "starts", "professionals"])
def test_even_a_literal_summary_cannot_override_a_misassigned_fact(index, field):
    mentions = [BOOK, RECALL]
    mentions[index] = mentions[index] | {field: mentions[1 - index][field]}
    denied(PAIR, ballot(*mentions))


@pytest.mark.parametrize(
    "review",
    [
        ballot(BOOK, RECALL, scope="unclear"),
        ballot(BOOK, RECALL, scope="new_only"),
        ballot(BOOK),
        ballot(RECALL),
        ballot(BOOK, RECALL, claims=REVIEW["claims"][:1]),
        ballot(BOOK, RECALL, claims=REVIEW["claims"][1:]),
        ballot(BOOK, RECALL, booking_claim="reschedule"),
        ballot(BOOK, RECALL, approved=False, authorized=False, issue="Sem aceite."),
    ],
)
def test_readback_cannot_substitute_for_either_proof_or_override_a_veto(review):
    denied(PAIR, review)


def test_visit_changed_after_review_prevents_the_new_booking():
    class Changed(Desk):
        def execute(self, job, approved):
            self.first["version"] += 1
            return super().execute(job, approved)

    text = COLOR + " " + BROWS
    desk, row, _ = attempt(text, review=ballot(BOOK, RECALL), desk=Changed())
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 1
    assert row["evidence"]["agenda_proof"]["kind"] == "expired"
    assert not row.get("receipt_reported") and row.get("final") != text


def test_ordinal_date_does_not_change_the_choice_or_allow_an_unrelated_day():
    from rj_studio_ai.livia_pg.visit_summary import numeric_dates

    assert numeric_dates("1º/10 e 1o/10/27") == "1/10 e 1/10/27"


def test_only_the_new_visit_requires_no_reminder():
    review = ballot(scope="new_only", claims=REVIEW["claims"][:1], clock_roles=["arrival"])
    desk, row, calls = attempt(COLOR, review=review)
    assert desk.calls == [("book", True)]
    assert row["final"] == COLOR and "reminder" not in row["evidence"]["agenda_proof"]["saved"]
    assert "visit_readback" in calls["audit"]["text"]["format"]["schema"]["required"]
