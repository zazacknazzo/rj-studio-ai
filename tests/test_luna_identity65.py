"""An active, consecutive request can locate a literal, never supply permission."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from test_luna_conditional54 import PROOF, REVIEW, Desk, action
from test_luna_decisions54 import event
from test_luna_query_name62 import Queries
from test_luna_review52 import FACTS, answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52

NAME = "Célia Prado"
INTRO = "Aqui quem fala é célia  prado."
REQUEST = "Procuro design sem pigmento."
ACCEPT = "Sim, reserve essa opção para mim."
OFFER = dict(
    id="xy1",
    action="book",
    subject="self",
    day="2031-11-12",
    stages=[dict(id="iris", at="11:30")],
    arrival="11:30",
    finish="12:00",
)


def attempt(
    monkeypatch,
    *,
    group=(INTRO, REQUEST),
    source="h3",
    active=None,
    refs=None,
    earlier="Vocês aceitam cartão?",
    latest=ACCEPT,
    role="user",
    linked=False,
    shown=True,
    offer=OFFER,
    request=None,
    events=(),
    subject="self",
    duplicate=False,
    shift=timedelta(),
    review=None,
    outcome=PROOF,
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    history = [
        dict(role="user", content=earlier),
        dict(role="assistant", content="Aceitamos."),
        *[dict(role=role if n == 0 else "user", content=t) for n, t in enumerate(group)],
        dict(role="assistant", content="Encontrei uma vaga às 11h30. Fica bom?"),
    ]
    start = datetime.now(UTC) - timedelta(minutes=8)
    times = [start + timedelta(seconds=n) for n in range(len(history))]
    times[2] += shift
    if duplicate:
        times[0] = times[2]
    stamps = [t.strftime(crm52._STAMP) for t in times]

    class Calendar(Desk):
        def run(self, fn, *args):
            result = super().run(fn, *args)
            if fn == agenda52.context:
                result.update(
                    identity=dict(full_name_on_file=linked, name_required=not linked),
                    offers=[offer],
                    last_shown=[offer["id"]] if shown else [],
                )
            return result

        def execute(self, job, approved):
            self.job = job
            return super().execute(job, approved)

    desk = Calendar(outcome)
    plan = reading(
        "Seu design ficou agendado!",
        introduction=dict(value=NAME, value_source=source),
        agenda=action() | (request or {}),
        refs=refs or ["customer", source],
        events=list(events),
        quote_subject=subject,
    )
    row, calls = run(
        plan,
        REVIEW
        | dict(references=[*REVIEW["references"], "h2"], identity_confirmed=True)
        | (review or {}),
        tools=desk,
        zone="UTC",
        history=history,
        timestamps=stamps,
        facts=dict(FACTS, focus=stamps[2:-1] if active is None else [stamps[i] for i in active]),
        message=latest,
        repair=answer("Vou verificar."),
        again=vote("customer"),
    )
    return desk, row, calls, times


@pytest.mark.parametrize("group", [(INTRO, REQUEST), (INTRO, REQUEST, "Para o fim da manhã.")])
def test_correct_only_the_index_in_the_active_exchange(monkeypatch, group):
    desk, row, calls, times = attempt(monkeypatch, group=group)
    assert list(calls) == ["generation", "audit"]
    assert row["receipt_reported"] and desk.calls == [("book", True)]
    assert row["verified_introduction"] == dict(
        source="h2", name=NAME, declared_at=times[2].isoformat()
    )
    audit = data(calls["audit"])
    assert audit["identity_reference"] == dict(source="h2", name=NAME)
    assert "identity_confirmed" in calls["audit"]["text"]["format"]["schema"]["required"]
    assert audit["h2"]["content"] == INTRO and audit["h3"]["content"] == REQUEST
    assert audit["reading"]["events"][0]["value_source"] == "h2"
    assert audit["conditional"] == OFFER == desk.job._selection
    assert desk.job.day == OFFER["day"] and desk.job.start == OFFER["arrival"]
    assert desk.job._identity == (NAME, OFFER["id"], ACCEPT, times[2])
    assert desk.job.consent == ACCEPT == audit["customer"]


@pytest.mark.parametrize(
    "change",
    [
        dict(group=(REQUEST, "Tem algo livre?"), earlier=INTRO, active=[0, 2, 3]),
        dict(group=(INTRO, REQUEST, INTRO)),
        dict(group=("Celia Prado", REQUEST)),
        dict(group=("Célia Prado-Leal", REQUEST)),
        dict(group=("Célia", REQUEST, "Prado")),
        dict(latest=ACCEPT + " " + NAME),
        dict(role="assistant"),
        dict(source="h0", active=[0, 2, 3]),
        dict(source="h4"),
        dict(source="customer", refs=["customer"]),
        dict(refs=["customer"]),
        dict(active=[3]),
        dict(active=[2]),
        dict(linked=True),
        dict(duplicate=True),
        dict(shift=-timedelta(hours=25)),
        dict(shift=timedelta(hours=1)),
        dict(shown=False),
        dict(offer=OFFER | dict(subject="other")),
        dict(request=dict(op="reschedule")),
        dict(request=dict(subject="other")),
        dict(subject="mixed"),
        dict(request=dict(offer="not-shown")),
        dict(request=dict(consent=None)),
        dict(request=dict(condition="sob condição")),
        dict(events=[event("choose") | dict(subject="other")]),
    ],
)
def test_no_recovery_outside_the_same_request_or_booking(monkeypatch, change):
    desk, row, calls, _ = attempt(monkeypatch, **change)
    assert not desk.calls and list(calls) == ["generation"]
    assert row.get("failure") == "name_origin" and not row.get("verified_introduction")


@pytest.mark.parametrize(
    "change",
    [
        dict(review=dict(identity_confirmed=None)),
        dict(review=dict(references=[*REVIEW["references"], "h3"])),
        dict(group=("Minha irmã é Célia Prado.", REQUEST), review=dict(identity_confirmed=False)),
        dict(latest="Aqui é Simone Lopes.", review=dict(identity_confirmed=False)),
        dict(review=dict(approved=False, authorized=False, issue="Autorização ausente.")),
    ],
)
def test_only_an_independent_vote_on_the_actual_source_can_allow_a_write(monkeypatch, change):
    desk, row, calls, _ = attempt(monkeypatch, **change)
    assert data(calls["audit"])["identity_reference"]["source"] == "h2"
    assert row["effects_denied"] and not desk.calls and not row.get("receipt_reported")
    assert not row.get("verified_introduction")


def test_conflict_at_commit_withholds_the_prepared_reply(monkeypatch):
    desk, row, calls, _ = attempt(monkeypatch, outcome=dict(kind="identity_review"))
    assert list(calls) == ["generation", "audit"] and desk.calls == [("book", True)]
    assert row["handoff"] and not row["final"] and not row.get("verified_introduction")
    cal = SimpleNamespace(
        delivered=lambda: {OFFER["id"]: dict(public=OFFER, command={})},
        customer={"id": "bound"},
        declared=lambda: "Nara Alves",
    )
    assert agenda52._Calendar.commit(cal, desk.job, ACCEPT)["kind"] == "identity_review"
    assert agenda52._Calendar.commit(cal, desk.job, "Aguarde.")["kind"] == "not_authorized"
    changed = dict(OFFER, day="2031-11-13")
    cal.delivered = lambda: {OFFER["id"]: dict(public=changed, command={})}
    assert agenda52._Calendar.commit(cal, desk.job, ACCEPT)["kind"] == "expired"


@pytest.mark.parametrize("source", ["h0", "customer"])
@pytest.mark.parametrize("decision", ["accepted", "veto", "rejected_reply", "linked"])
def test_initial_search_keeps_a_current_declaration_for_review(monkeypatch, source, decision):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    stamp = datetime.now(UTC) - timedelta(seconds=15)

    class Search(Queries):
        def run(self, fn, *args):
            state = super().run(fn, *args)
            if fn == agenda52.context and decision == "linked":
                state["identity"] = dict(full_name_on_file=True, name_required=False)
            return state

    desk = Search([])
    plan = reading(
        agenda=action() | dict(op="slots", offer=None, services=["iris"], consent=None),
        introduction=dict(value=NAME, value_source=source),
        refs=["customer", "h0"] if source == "h0" else ["customer"],
        events=[event("query")],
    )
    review = vote("customer", "h0", identity_confirmed=decision != "veto")
    recheck = vote("result", "identity_reference", identity_confirmed=decision != "rejected_reply")
    row, calls = run(
        plan,
        vote("customer") if decision == "linked" else review,
        message=REQUEST,
        tools=desk,
        history=[dict(role="user", content=INTRO)],
        timestamps=[stamp.strftime(crm52._STAMP)],
        zone="UTC",
        repair=answer("Quer consultar outra data?"),
        again=vote("customer") if decision in {"linked", "veto"} else recheck,
    )
    assert desk.jobs == ["slots"] and not row.get("receipt_reported")
    if decision == "linked":
        assert row["identity_echo_ignored"] and "identity_reference" not in data(calls["audit"])
    else:
        assert data(calls["audit"])["identity_reference"] == dict(source="h0", name=NAME)
    if decision == "accepted":
        assert row["verified_introduction"] == dict(
            source="h0", name=NAME, declared_at=stamp.isoformat()
        )
    else:
        assert not row.get("verified_introduction")
        assert decision == "linked" or row["effects_denied"]
