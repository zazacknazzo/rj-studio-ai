"""An author's identity selection is not authority to write. No external services."""

import unicodedata
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from test_luna_review52 import CalendarSpy, answer, data, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def action():
    return dict(
        op="book",
        subject="self",
        services=[],
        offer="xy1",
        consent="customer",
        day=None,
        weekday=None,
        condition=None,
        start=None,
        earliest=None,
        latest=None,
        departure=None,
        staff=[],
        offsets=[],
        visit=None,
    )


class Capture(CalendarSpy):
    def execute(self, job, approved):
        self.job = job
        if not job.name:
            self.calls.append((job.op, approved))
            return dict(kind="need_name", options=[{"id": job.offer}])
        return super().execute(job, approved)

    def run(self, method, *args):
        if method is dialogue.agenda52.carry:
            return True
        return super().run(method, *args)

    current = True
    claim = None


def attempt(body, name, source="customer", prior=None, approved=True, **kwargs):
    board = Capture()
    stamp = (datetime.now(UTC) - timedelta(minutes=3)).strftime(crm52._STAMP)
    choice = dict(value=name, value_source=source) if name else None
    refs = [source, "agenda"] if source != "customer" else ["customer", "agenda"]
    plan = reading(introduction=choice, agenda=action(), **kwargs)
    row, calls = run(
        plan,
        vote(*refs, identity_confirmed=approved),
        message=body,
        tools=board,
        zone="UTC",
        history=[dict(role="user", content=prior), dict(role="assistant", content="Qual deles?")]
        if prior
        else [],
        timestamps=[stamp, None] if prior else [],
        repair=answer("Qual seu nome completo?" if not name else "Tudo bem."),
        again=vote("customer"),
    )
    return board, row, calls


def test_author_must_account_for_identity_once_without_any_consent_field():
    board, row, calls = attempt("É pra mim. Sou lara lima. Marca esse.", "Lara Lima")
    schema = calls["generation"]["text"]["format"]["schema"]
    assert "introduction" in schema["required"]
    assert "introduction" not in schema["$defs"]["Event"]["properties"]["kind"]["enum"]
    assert "name" not in schema["$defs"]["Request"]["properties"]
    assert schema["$defs"]["Introduction"]["properties"]["value_source"]["enum"] == ["customer"]
    assert board.calls == [("book", True)]
    assert board.job.name == "Lara Lima"
    assert board.job.consent == "É pra mim. Sou lara lima. Marca esse."
    assert row["events"][0]["value"] == board.job.name
    assert row["events"][0]["kind"] == "introduction"
    assert row["identity_source"] == "current"
    assert row["evidence"]["agenda_proof"]["kind"] == "receipt"
    assert "introduction" not in data(calls["audit"])["reading"]


def test_verified_history_uses_only_the_customer_and_never_supplies_consent():
    board, row, calls = attempt("Reserve o primeiro.", "Lara Lima", "h0", "Sou lara lima.")
    source = calls["generation"]["text"]["format"]["schema"]["$defs"]["Introduction"]
    assert source["properties"]["value_source"]["enum"] == ["customer", "h0"]
    assert board.job.name == "Lara Lima" and board.job.consent == "Reserve o primeiro."
    assert row["verified_introduction"]["source"] == "h0"
    assert row["identity_source"] == "history"
    assert board.job._identity[0] == "Lara Lima"
    board, row, _ = attempt("Reserve o primeiro.", "Lara Lima", "h0", "Sou lara lima.", False)
    assert not board.calls and row["effects_denied"]


@pytest.mark.parametrize(
    "name,source", [("Outra Pessoa", "customer"), ("Lara Lima", "h1"), ("Lara Lima", "h5")]
)
def test_no_unsupported_identity_can_reach_the_calendar(name, source):
    board, row, _ = attempt("Pode reservar.", name, source, "Sou lara lima.")
    assert not board.calls and row["failure"] == "name_origin" and not row["final"]


def test_no_name_cannot_make_a_receipt_or_repeat_an_action():
    board, row, calls = attempt("Quero o primeiro, pode reservar.", None)
    assert board.calls == [("book", True)] and board.job.name is None
    assert row["evidence"]["agenda_proof"]["kind"] == "need_name"
    assert not row.get("receipt_reported")
    assert "need_name" in calls["correction"]["instructions"]
    assert len(calls) == 4


@pytest.mark.parametrize(
    "message,name,ok",
    [
        ("meu nome é inês  da luz.", "Inês da Luz", True),
        (unicodedata.normalize("NFD", "aqui é Inês Luz"), "INÊS LUZ", True),
        ("Ines Luz", "Inês Luz", False),
        ("Aline Souza", "Line Souza", False),
        ("Aline Souza-Silva", "Aline Souza", False),
        ("Aline Souza", "Aline Sou", False),
        ("Aline\nSouza", "Aline Souza", False),
        ("Aline Souza", "Aline", False),
    ],
)
def test_literal_guarantees(message, name, ok):
    assert crm52.contains_name(message, name) is ok


def test_malformed_full_introduction_cannot_silently_succeed_at_commit():
    event = crm52.Event(
        kind="introduction",
        subject="self",
        value="Falsa Silva",
        quote="ana silva",
        value_source="customer",
        condition=None,
        service=None,
        when=None,
        field=None,
    )
    assert not crm52._name(None, SimpleNamespace(), [event])
