"""A confirmation and the same appointment in a recap are one effect."""

import pytest
from test_luna_identity54 import action
from test_luna_review52 import answer, data, reading, run, vote
from test_luna_two_visits67 import FIRST, ITINERARY, NEW, REVIEW, Desk, multi

from rj_studio_ai.livia_pg import slot_proof

MESSAGE = "Pode reservar também. Me passa os dias, os serviços e os horários para anotar?"
LEAD = "A coloração de 19/03 às 15h ficou marcada."
OLD = "Você tem design na sexta, 14/03, às 9h30"
CHOICE = "coloração na quarta, 19/03, às 15h."
RECAP = OLD + ", e " + CHOICE
REPORT = LEAD + " " + RECAP


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


class Calendar(Desk):
    def execute(self, job, approved):
        self.calls.append((job.op, approved))
        return self.commit(job, MESSAGE)


def report(text=REPORT, *, desk=None, **change):
    desk = desk or Calendar()
    roles = ["arrival"] * len(slot_proof.review_clocks(text))
    row, calls = run(
        reading(text, agenda=action()),
        dict(REVIEW, clock_roles=roles) | change,
        tools=desk,
        message=MESSAGE,
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    return desk, row, calls


@pytest.mark.parametrize(
    "text",
    [
        REPORT,
        RECAP,
        RECAP + " " + LEAD,
        LEAD + " " + NEW + " " + FIRST,
        NEW + " " + OLD + ".",
        FIRST + " " + CHOICE,
        REPORT.replace("19/03", "19 de março de 2031", 1),
        REPORT.replace("15h", "15:00", 1).replace("9h30", "09:30"),
    ],
)
def test_each_complete_mention_is_checked_against_the_same_single_write(text):
    desk, row, calls = report(text)
    assert list(calls) == ["generation", "audit"]
    assert data(calls["audit"])["proposal"] == answer(text)
    assert row["final"] == text and row["receipt_reported"]
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 2
    assert desk.first == Desk().first
    saved = row["evidence"]["agenda_proof"]["saved"]
    assert saved["id"] == "private-new" and saved["reminder"]["id"] == desk.first["id"]


@pytest.mark.parametrize(
    "wrong",
    [
        REPORT.replace("19/03", "18/03", 1),
        REPORT.replace("19/03,", "13/03,"),
        REPORT.replace("14/03", "19/03"),
        REPORT.replace("19/03", "19 de março de 2030", 1),
        REPORT.replace("quarta", "quinta"),
        REPORT.replace("sexta", "quarta"),
        REPORT.replace("15h", "15h30", 1),
        REPORT.replace("15h.", "16h."),
        REPORT.replace("9h30", "15h"),
        REPORT.replace("coloração", "design", 1),
        REPORT.replace("e coloração", "e design"),
        REPORT.replace("design", "coloração"),
        REPORT.replace("ficou marcada", "com a Nara ficou marcada"),
        REPORT.replace("15h.", "15h com a Nara."),
        REPORT.replace("9h30", "9h30 com a Sol"),
        REPORT.replace("15h.", "15h com a Bia."),
        REPORT.replace("9h30", "9h30 com a bia"),
        REPORT.replace("19/03 às", "às"),
        REPORT.replace("19/03 às 15h", "19/03"),
        REPORT.replace("e coloração", "e"),
        REPORT.replace("e coloração", "ou coloração"),
        REPORT + " Às 16h.",
        LEAD + " " + LEAD + " " + RECAP,
        OLD + ". " + RECAP,
    ],
)
def test_an_inconsistent_or_incomplete_repeat_cannot_authorize_a_write(wrong):
    desk, row, calls = report(wrong)
    assert row["effects_denied"] and not desk.calls
    assert wrong not in str(data(calls["correction"]))


@pytest.mark.parametrize(
    "change",
    [
        dict(clock_roles=["arrival", "arrival"]),
        dict(clock_roles=["previous", "arrival", "arrival"]),
        dict(clock_roles=["arrival", "previous", "previous"]),
        dict(clock_roles=["arrival", "departure", "arrival"]),
        dict(booking_claim="reschedule"),
        dict(claims=REVIEW["claims"][:1]),
        dict(claims=REVIEW["claims"][1:]),
        dict(approved=False, authorized=False, issue="Não houve aceite."),
    ],
)
def test_the_reviewer_still_has_to_support_every_clock_and_both_sources(change):
    desk, row, _ = report(**change)
    assert not desk.calls and row["effects_denied"]


def test_the_previous_role_can_only_describe_the_existing_appointment():
    desk, row, _ = report(clock_roles=["arrival", "previous", "arrival"])
    assert desk.calls == [("book", True)] and row["final"] == REPORT


def test_the_prior_itinerary_can_omit_names_but_must_keep_its_services_and_times():
    old = ITINERARY.replace(" com a Nara", "")
    details = old + " " + CHOICE
    roles = ["arrival", "previous", "previous", "arrival"]
    desk, row, calls = multi(details, LEAD, roles=roles)
    assert row["final"] == LEAD + " " + details
    assert len(calls) == 2 and desk.calls == [("book", True)]
    for wrong in (details.replace("10h30", "10h15"), details.replace("escova", "design")):
        desk, row, _ = multi(wrong, LEAD, roles=roles)
        assert not desk.calls and row["effects_denied"]


def test_repeating_the_new_choice_does_not_bypass_the_receipt_guard():
    class MissingPrior(Calendar):
        def execute(self, job, approved):
            result = super().execute(job, approved)
            result["saved"].pop("reminder")
            return result

    desk, row, calls = report(desk=MissingPrior())
    assert len(calls) == 2 and desk.calls == [("book", True)]
    assert row["validation"] == "receipt_scope" and not row["final"]
