"""A calendar query must not refresh a name copied from a previous turn."""

from datetime import UTC, datetime, timedelta

import pytest
from test_luna_decisions54 import event
from test_luna_identity54 import action
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52

NAME = "Iara Torres"


class Queries:
    current = True

    def __init__(self, pending):
        self.pending = pending
        self.jobs = []

    def run(self, fn, *args):
        if fn == agenda52.context:
            return dict(
                identity=dict(full_name_on_file=False, name_required=True),
                offers=[],
                visits=[],
                _unanswered=self.pending,
            )
        assert fn == agenda52.carry
        return True

    def execute(self, job, approved):
        assert not approved and job.name is None and job._identity is None
        self.jobs.append(job.op)
        if job.op == "list":
            return dict(kind="list", visits=[])
        assert job.op == "slots"
        return dict(kind="options", options=[], needs_name=True)


def query(
    monkeypatch,
    *,
    op="list",
    source="h0",
    subject="self",
    extra=(),
    current="Tenho alguma coisa marcada para o mês que vem?",
    pending=False,
    role="user",
    veto=False,
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    now = datetime.now(UTC) - timedelta(minutes=1)
    stamp = now.strftime(crm52._STAMP)
    desk = Queries([now] if pending else [])
    history = [dict(role=role, content="Sou Iara Torres. Tenho uma dúvida.")]
    if not pending:
        history.append(dict(role="assistant", content="Claro! Como posso ajudar?"))
    services = ["iris", "verb"]
    job = action() | dict(op=op, offer=None, consent=None, subject=subject, services=services)
    row, calls = run(
        reading(
            agenda=job,
            introduction=dict(value=NAME, value_source=source),
            refs=["h0", "customer"],
            events=[event("query", code) for code in services] + list(extra),
        ),
        vote("customer", "agenda", authorized=False, issue="Titular incerta.")
        if veto
        else vote("customer", "agenda"),
        tools=desk,
        zone="UTC",
        message=current,
        history=history,
        # Two distinct messages can share a minute. This is not proof of identity.
        timestamps=[stamp] * len(history),
        repair=answer("Para quem seria?" if veto else "Não encontrei nada."),
        again=vote("customer" if veto else "result"),
    )
    return desk, row, calls


@pytest.mark.parametrize("op", ["list", "slots"])
@pytest.mark.parametrize("source", ["h0", "customer"])
def test_a_past_name_does_not_block_or_identify_a_self_query(monkeypatch, op, source):
    desk, row, calls = query(monkeypatch, op=op, source=source)
    assert desk.jobs == [op]
    assert row["status"] == "approved" and row["identity_echo_ignored"]
    assert [e["kind"] for e in row["events"]] == ["query", "query"]
    assert not row.get("identity_source") and not row.get("verified_introduction")
    assert not row.get("receipt_reported")
    if op == "slots":
        assert row["evidence"]["agenda_proof"]["needs_name"]
    for stage in ("audit", "correction", "reaudit"):
        view = data(calls[stage])
        assert "identity_reference" not in view
        assert view["reading"]["agenda"]["name"] is None
        assert all(e["kind"] == "query" for e in view["reading"]["events"])


@pytest.mark.parametrize(
    "change",
    [
        dict(subject="other"),
        dict(subject="unknown"),
        dict(extra=[event("query") | dict(subject="other")]),
        dict(extra=[event("choose")]),
        dict(role="assistant"),
        dict(op="book"),
        dict(op="check_cancel"),
    ],
)
def test_no_identity_exception_outside_a_self_query(monkeypatch, change):
    desk, row, calls = query(monkeypatch, **change)
    assert row["failure"] == "name_origin" and not row.get("identity_echo_ignored")
    assert not desk.jobs and list(calls) == ["generation"]


def test_a_current_introduction_is_not_an_echo(monkeypatch):
    desk, row, _ = query(
        monkeypatch, source="customer", current="Sou Iara Torres. E meus horários?"
    )
    assert desk.jobs == ["list"] and row["identity_source"] == "current"
    assert row["events"][-1]["kind"] == "introduction"


def test_an_unanswered_introduction_still_requires_independent_review(monkeypatch):
    _, row, calls = query(monkeypatch, pending=True)
    assert data(calls["audit"])["identity_reference"] == dict(name=NAME, source="h0")
    assert row["effects_denied"] and not row.get("verified_introduction")


def test_a_review_veto_still_removes_private_results(monkeypatch):
    _, row, calls = query(monkeypatch, veto=True)
    assert row["effects_denied"] and row["final"] == "Para quem seria?"
    assert "result" not in data(calls["correction"])
    assert "result" not in data(calls["reaudit"])
