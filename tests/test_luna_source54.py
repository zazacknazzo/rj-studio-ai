"""A historical name is never fresh identification or a source of permission."""

from datetime import UTC, datetime, timedelta

import pytest
from test_luna_identity54 import Capture, action
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue

NAME = "Nádia Campos"


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def prior(text, *, role="user", hours=2):
    stamp = (datetime.now(UTC) - timedelta(hours=hours)).strftime(crm52._STAMP)
    return dict(role=role, content=text), stamp


def attempt(history, decision, *, refs=("h0", "customer"), board=None, job=None, **kwargs):
    board = board or Capture()
    plan = reading(
        agenda=job or action(),
        introduction=dict(value=NAME, value_source="customer"),
        refs=list(refs),
    )
    params = dict(
        message="Pode marcar o primeiro pra mim.",
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    row, calls = run(
        plan,
        decision,
        tools=board,
        zone="UTC",
        history=[item for item, _ in history],
        timestamps=[stamp for _, stamp in history],
        **(params | kwargs),
    )
    return board, row, calls


def test_returning_holder_can_ask_about_someone_else_without_reintroducing_herself():
    class Linked(Capture):
        def run(self, method, *args):
            state = super().run(method, *args)
            if method == dialogue.agenda52.context:
                state.update(identity=dict(full_name_on_file=True, name_required=False))
            return state

        def execute(self, job, approved):
            self.calls.append((job.op, approved))
            assert job.subject == "other" and not job.name
            return dict(kind="options", options=[], needs_name=False)

    earlier = prior("sou nádia campos. vcs fazem design?")
    job = action() | dict(op="slots", offer=None, subject="other", services=["iris"], consent=None)
    decision = vote("customer", "h0", "agenda", identity_confirmed=True)
    reply = "De manhã não achei vaga pra ela. Pode ser à tarde?"
    board, row, calls = attempt(
        [earlier],
        decision,
        board=Linked(),
        job=job,
        message="quem vai é a minha prima, lúcia lima. tem de manhã?",
        repair=answer(reply),
        again=vote("result", "identity_reference", identity_confirmed=True),
    )
    assert board.calls == [("slots", False)]
    assert row["final"] == reply and row["identity_source"] == "history"
    assert row["events"][0]["value_source"] == "h0"
    assert (
        row["verified_introduction"]["declared_at"]
        == datetime.strptime(earlier[1], crm52._STAMP).replace(tzinfo=UTC).isoformat()
    )
    for stage in ("audit", "reaudit"):
        assert data(calls[stage])["identity_reference"] == dict(source="h0", name=NAME)
        assert "identity_confirmed" in calls[stage]["text"]["format"]["schema"]["required"]


@pytest.mark.parametrize("case", ["approved", "veto", "third_party", "uncited", "missing"])
def test_recovered_origin_requires_a_separate_identity_check_and_current_permission(case):
    text = "Quem vai é Nádia Campos, minha prima" if case == "third_party" else "Sou nádia campos"
    decision = vote("customer", "h0", "agenda", identity_confirmed=True)
    if case == "veto":
        decision.update(approved=False, authorized=False, issue="Sem autorização.")
    elif case == "third_party":
        decision.update(identity_confirmed=False)
    elif case == "uncited":
        decision.update(references=["customer", "agenda"])
    elif case == "missing":
        decision.pop("identity_confirmed")
    board, row, calls = attempt([prior(text)], decision)
    assert data(calls["audit"])["identity_reference"]["source"] == "h0"
    if case == "approved":
        assert board.calls == [("book", True)]
        assert board.job._identity[0] == NAME
        assert board.job.consent == data(calls["audit"])["customer"]
    else:
        assert not board.calls and row["effects_denied"]
        assert not row.get("verified_introduction")


@pytest.mark.parametrize(
    "history,refs",
    [
        ([prior(NAME)], ["customer"]),
        ([prior(NAME, role="assistant")], ["customer", "h0"]),
        ([prior(NAME, hours=25)], ["customer", "h0"]),
        ([prior(NAME, hours=-1)], ["customer", "h0"]),
        ([prior(NAME), prior(NAME, hours=1)], ["customer", "h0", "h1"]),
        ([prior(NAME)] * 2, ["customer", "h0"]),
        ([prior("Nadia Campos")], ["customer", "h0"]),
    ],
)
def test_only_one_visible_selected_customer_source_with_provable_time(history, refs):
    board, row, calls = attempt(history, vote("customer", "h0", identity_confirmed=True), refs=refs)
    assert not board.calls and list(calls) == ["generation"]
    assert row["failure"] == "name_origin" and not row["final"]
