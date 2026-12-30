"""A public availability search cannot infer a holder from another exchange."""

from datetime import UTC, datetime, timedelta

import pytest
from test_luna_decisions54 import event
from test_luna_identity54 import action
from test_luna_query_name62 import Queries
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52

NAME = "Érica Vidal"
INTRO = "Aqui é a Érica Vidal. Estou interessada no design."


def query(
    monkeypatch,
    *,
    history=(INTRO,),
    latest="Prefiro a unidade central, há algum horário?",
    source="customer",
    prior=None,
    pending=0,
    review=True,
    recheck=True,
    cite=True,
    approved=True,
    linked=False,
    operation="slots",
    subject="self",
    events=None,
    shift=timedelta(),
    duplicate=False,
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    now = datetime.now(UTC) - timedelta(minutes=3) + shift
    times = [now + timedelta(seconds=0 if duplicate else n) for n in range(len(history))]

    class Search(Queries):
        def run(self, method, *args):
            if method == agenda52.matches_linked_customer:
                return False
            result = super().run(method, *args)
            if method == agenda52.context:
                result["identity"]["full_name_on_file"] = linked
            return result

    desk = Search(times[-pending:] if pending else [])
    job = action() | dict(
        op=operation, services=["iris"], subject=subject, offer=None, consent=None, day="2030-04-02"
    )
    plan = reading(
        agenda=job,
        refs=["customer"],
        introduction=dict(value=NAME, value_source=source),
        events=[event("interest")] if events is None else events,
    )
    check = dict(identity_confirmed=review) if review is not None else {}
    row, calls = run(
        plan,
        vote(
            "customer",
            *(["identity_reference"] if cite else []),
            issue=None if approved else "A titular mudou.",
            **check,
        ),
        message=latest,
        tools=desk,
        zone="UTC",
        history=[
            dict(role="assistant" if i == prior else "user", content=text)
            for i, text in enumerate(history)
        ],
        timestamps=[stamp.strftime(crm52._STAMP) for stamp in times],
        repair=answer("Posso ver outro período?"),
        again=vote("customer", "identity_reference", identity_confirmed=recheck)
        if review and approved and cite
        else vote("customer"),
    )
    return desk, row, calls, times


@pytest.mark.parametrize("pending", [0, 2])
def test_recover_only_the_utterance_with_the_full_literal_then_verify_it(monkeypatch, pending):
    desk, row, calls, times = query(
        monkeypatch, history=(INTRO, "De preferência com a mesma profissional."), pending=pending
    )
    assert desk.jobs == ["slots"] and row["status"] == "approved"
    assert row["verified_introduction"] == dict(
        source="h0", name=NAME, declared_at=times[0].isoformat()
    )
    assert row["events"][-1]["value_source"] == "h0"
    for stage in ("audit", "reaudit"):
        view = data(calls[stage])
        assert view["identity_reference"] == dict(source="h0", name=NAME)
        assert view["h0"]["content"] == INTRO
        assert view["reading"]["agenda"]["name"] is None
        assert "identity_confirmed" in calls[stage]["text"]["format"]["schema"]["required"]


@pytest.mark.parametrize(
    "change",
    [
        dict(history=(INTRO, "E de tarde?"), prior=1),
        dict(prior=0),
        dict(history=(INTRO, "Também gostaria de ver as opções."), pending=1),
        dict(history=(INTRO, NAME)),
        dict(history=(INTRO, "No sábado."), duplicate=True),
        dict(history=("Érica", "Vidal")),
        dict(history=("Erica Vidal",)),
        dict(history=("Érica Vidal-Costa",)),
        dict(source="h9"),
        dict(linked=True),
        dict(subject="other"),
        dict(events=[event("interest") | dict(subject="unknown")]),
        dict(events=[event("callback")]),
        dict(operation="book"),
        dict(operation="list"),
        dict(shift=timedelta(days=-2)),
        dict(shift=timedelta(hours=1)),
    ],
)
def test_unselected_name_cannot_cross_an_exchange_owner_or_action(monkeypatch, change):
    desk, row, calls, _ = query(monkeypatch, **change)
    assert list(calls) == ["generation"] and not desk.jobs
    assert row.get("failure") == "name_origin" and not row.get("verified_introduction")


@pytest.mark.parametrize(
    "change",
    [
        dict(review=None),
        dict(cite=False),
        dict(approved=False),
        dict(review=False, latest="Aqui é a Dora Menezes. A conversa anterior era da minha tia."),
        dict(review=False, history=("Érica Vidal é a profissional que me atendeu.",)),
    ],
)
def test_literal_is_not_proof_of_ownership_or_authority(monkeypatch, change):
    desk, row, calls, _ = query(monkeypatch, **change)
    assert desk.jobs == ["slots"] and "identity_reference" in data(calls["audit"])
    assert row["effects_denied"] and not row.get("verified_introduction")
    for stage in ("correction", "reaudit"):
        view = data(calls[stage])
        assert view["reading"]["events"] == [] and "identity_reference" not in view


def test_holder_verification_must_still_hold_for_the_outgoing_answer(monkeypatch):
    desk, row, calls, _ = query(monkeypatch, recheck=False)
    assert desk.jobs == ["slots"] and "identity_reference" in data(calls["reaudit"])
    assert row["validation"] == "identity_unverified" and row["effects_denied"]
    assert not row.get("verified_introduction") and not row.get("final")
