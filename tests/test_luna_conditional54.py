"""Same authorized choice as CP22, with or without a prepared reply. No network."""

import pytest
from test_luna_identity54 import Capture, action
from test_luna_review52 import answer, data, reading, run, vote


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


TEXT = "Te espero na sexta pra fazer o design!"
RECOVERY = "Vou conferir antes de te confirmar."
PROOF = dict(kind="receipt", completed="book", offer="xy1", saved=dict(id="private", version=1))
REVIEW = vote(
    "customer", "agenda", "conditional", claims=[("operation", "conditional")], booking_claim="book"
)


class Desk(Capture):
    def __init__(self, outcome):
        super().__init__()
        self.outcome = outcome

    def execute(self, job, approved):
        self.calls.append((job.op, approved))
        return self.outcome


def attempt(text=TEXT, review=REVIEW, proof=PROOF, **kwargs):
    desk = Desk(proof)
    row, calls = run(
        reading(text, agenda=action()),
        review,
        tools=desk,
        message="Pode marcar a primeira então",
        **kwargs,
    )
    return row, calls, desk.calls


def test_no_model_dependency_after_the_receipt():
    row, calls, writes = attempt()  # Unexpected correction or reaudit raises inside the fake.
    assert list(calls) == ["generation", "audit"]
    assert writes == [("book", True)]
    assert row["status"] == "approved" and row["receipt_reported"] and row["final"] == TEXT
    audit = data(calls["audit"])
    assert audit["phase"] == "conditional" and audit["proposal"] == answer(TEXT)
    assert audit["conditional"] == audit["agenda"]["offers"][0]
    assert "result" not in audit and "saved" not in audit["conditional"]
    schema = calls["audit"]["text"]["format"]["schema"]
    assert {"booking_claim", "unverified_money"} <= set(schema["required"])


def test_author_who_needs_the_result_keeps_the_second_pair():
    row, calls, writes = attempt(
        "",
        vote("customer", "agenda"),
        proof={k: v for k, v in PROOF.items() if k != "offer"},
        repair=answer(TEXT),
        again=vote("result", claims=[("operation", "result")], booking_claim="book"),
    )
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert writes == [("book", True)] and row["final"] == TEXT and row["receipt_reported"]


@pytest.mark.parametrize(
    "text,review",
    [
        (TEXT, vote("customer", issue="Sem consentimento.", authorized=False)),
        (TEXT, dict(REVIEW, booking_claim="cancel")),
        (TEXT, dict(REVIEW, booking_claim=None)),
        (TEXT, dict(REVIEW, claims=[dict(category="operation", references=["agenda"])])),
        ("Reservei por R$ 20.", REVIEW),
    ],
)
def test_unsupported_success_cannot_write_or_leak_to_repair(text, review):
    row, calls, writes = attempt(text, review, repair=answer(RECOVERY), again=vote("customer"))
    assert not writes and row["effects_denied"]
    assert row["final"] == RECOVERY and "conditional" not in data(calls["reaudit"])
    assert text not in str(data(calls["correction"]))


@pytest.mark.parametrize("kind", ["conflict", "expired", "need_name", "unavailable"])
def test_failed_commit_reopens_only_speech(kind):
    row, calls, writes = attempt(
        proof=dict(kind=kind), repair=answer(RECOVERY), again=vote("customer")
    )
    assert writes == [("book", True)]
    assert row["final"] == RECOVERY and not row.get("receipt_reported")
    for stage in ("correction", "reaudit"):
        wire = data(calls[stage])
        assert wire["result"]["kind"] == kind and "conditional" not in wire
        assert TEXT not in str(wire)


@pytest.mark.parametrize(
    "change", [dict(offer=None), dict(offer="other"), dict(completed="cancel"), dict(saved={})]
)
def test_unrelated_or_incomplete_receipt_is_never_reported(change):
    row, calls, writes = attempt(proof=PROOF | change)
    assert writes == [("book", True)] and len(calls) == 2
    assert row["status"] == "review" and row["validation"] == "receipt_scope"
    assert not row.get("final") and not row.get("receipt_reported")
