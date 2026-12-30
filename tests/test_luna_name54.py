"""An interrupted acceptance is not a new source of identity or consent."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Event

import pytest
from test_luna_conditional54 import PROOF, REVIEW, Desk, action
from test_luna_decisions54 import event
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52

NAME = "Elisa Sá"
ECHO = dict(
    references=[*REVIEW["references"], "h0", "h2"],
    identity_echo_review=dict(
        source="h0", name="elisa sá", h2="same_holder", customer="same_holder"
    ),
)
CITATIONS = dict(source="h0", h2="h2", customer="customer", other=["agenda", "conditional"])
NAMED_ECHO = dict(ECHO, references=CITATIONS)
LOCAL = os.getenv("LIVIA_PG_TEST") == os.getenv("LIVIA_WORKER_TEST") == "1"
if LOCAL:
    from test_pg_pilot import salon as disposable

    salon = disposable


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def interrupted(
    *,
    linked=True,
    match=True,
    role="user",
    source="h2",
    cited=True,
    pending=True,
    current="É esse mesmo!",
    first="Pode reservar o das dez.",
    subject="self",
    extra=(),
    review=None,
):
    stamp = datetime.now(UTC) - timedelta(seconds=15)

    class Existing(Desk):
        def run(self, fn, *args):
            if fn == agenda52.matches_linked_customer:
                assert args == (NAME,)
                return match
            state = super().run(fn, *args)
            if fn == agenda52.context:
                state["identity"] = dict(full_name_on_file=linked, name_required=not linked)
                state["_unanswered"] = [stamp] if pending else []
            return state

        def execute(self, job, approved):
            self.job = job
            return super().execute(job, approved)

    desk = Existing(PROOF)
    row, calls = run(
        reading(
            "Pronto, reservei pra você!",
            agenda=action() | dict(subject=subject),
            events=[event("choose"), *extra],
            refs=["h2", "customer"] if cited else ["customer"],
            introduction=dict(value=NAME, value_source=source),
        ),
        REVIEW
        | dict(
            references=[*REVIEW["references"], "h2"],
            sequence_review=dict(h2="consistent", customer="consistent"),
        )
        | (review or {}),
        message=current,
        tools=desk,
        zone="UTC",
        history=[
            dict(role=role, content="Sou elisa sá, tem design terça?"),
            dict(role="assistant", content="Tenho às 10h. Quer reservar?"),
            dict(role="user", content=first),
        ],
        timestamps=[(stamp - timedelta(minutes=i)).strftime(crm52._STAMP) for i in (2, 1, 0)],
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    return desk, row, calls


@pytest.mark.parametrize("source", ["h2", "customer"])
@pytest.mark.parametrize("echo", [ECHO, NAMED_ECHO], ids=["legacy", "named"])
def test_two_acceptances_discard_only_the_verified_echo(source, echo):
    desk, row, calls = interrupted(source=source, review=echo)
    audit = data(calls["audit"])
    assert audit["agenda"]["unanswered"] == ["h2"]
    assert row["identity_echo_ignored"] and "identity_reference" not in audit
    assert row["identity_echo_verified"] and audit["identity_echo"] == ["h2", "customer"]
    schema = calls["audit"]["text"]["format"]["schema"]
    assert "identity_echo_review" in schema["required"]
    review = schema["properties"]["identity_echo_review"]
    assert review["required"] == ["source", "name", "h2", "customer"]
    assert review["properties"]["source"]["enum"] == ["h0", "unclear"]
    refs = schema["properties"]["references"]
    assert refs["required"] == ["source", "h2", "customer", "other"]
    assert refs["additionalProperties"] is False
    assert refs["properties"]["source"]["enum"] == ["h0", "unclear"]
    for key in audit["identity_echo"]:
        assert refs["properties"][key]["enum"] == [key]
    claim = schema["$defs"]["Claim"]["properties"]["references"]
    assert claim["type"] == "array" and claim["minItems"] == 1
    assert refs["properties"]["other"]["items"] == claim["items"]
    assert set(row["audit"]["references"]) == set(ECHO["references"])
    assert audit["reading"]["agenda"].get("name") is None
    assert [e["kind"] for e in row["events"]] == ["choose"]
    assert desk.job.name is None and desk.job.consent == audit["customer"]
    assert desk.calls == [("book", True)] and row["receipt_reported"]


@pytest.mark.parametrize(
    "citations",
    [
        dict(source="h0", h2="h2", other=["agenda", "conditional"]),
        dict(source="h0", h2="h2", other=["agenda", "conditional", "customer"]),
        dict(CITATIONS, customer="h2"),
        dict(CITATIONS, source="unclear", other=["agenda", "conditional", "h0"]),
    ],
)
def test_named_echo_citations_cannot_be_inferred_from_a_complete_review(citations):
    desk, row, _ = interrupted(review=dict(ECHO, references=citations))
    assert row["failure"] == "schema"
    assert not desk.calls and not row.get("receipt_reported")


def test_auditor_can_abstain_without_citing_a_previous_holder():
    review = dict(ECHO["identity_echo_review"], source="unclear", name="")
    desk, row, _ = interrupted(
        review=dict(
            identity_echo_review=review,
            references=dict(CITATIONS, source="unclear"),
            approved=False,
            authorized=False,
            issue="Não consegui confirmar a titular.",
        )
    )
    assert "h0" not in row["audit"]["references"]
    assert not row["identity_echo_verified"] and row["effects_denied"]
    assert not desk.calls and row["final"] == "Vou conferir."


def test_explicit_citations_cannot_turn_a_previous_acceptance_into_a_name_source():
    desk, row, calls = interrupted(
        source="customer",
        pending=False,
        review=dict(
            identity_echo_review=dict(source="h2", name=NAME, customer="same_holder"),
            references=dict(source="h2", customer="customer", other=["agenda", "conditional"]),
        ),
    )
    refs = calls["audit"]["text"]["format"]["schema"]["properties"]["references"]
    assert refs["properties"]["source"]["enum"] == ["h0", "h2", "unclear"]
    assert not row["identity_echo_verified"] and row["effects_denied"]
    assert not desk.calls and not row.get("receipt_reported")


@pytest.mark.parametrize(
    "change",
    [
        dict(linked=False),
        dict(match=False),
        dict(role="assistant"),
        dict(source="h1"),
        dict(source="h9"),
        dict(cited=False),
        dict(pending=False),
        dict(subject="other"),
        dict(extra=[event("query") | dict(subject="other")]),
    ],
)
def test_uncorroborated_echo_cannot_reach_a_write(change):
    desk, row, calls = interrupted(**change)
    assert not desk.calls and list(calls) == ["generation"]
    assert row["failure"] == "name_origin" and not row.get("identity_echo_ignored")


@pytest.mark.parametrize(
    "review",
    [
        dict(approved=False, authorized=False, issue="Sem autorização."),
        dict(sequence_review=dict(h2="consistent", customer="conflict")),
        dict(sequence_review=dict(h2="unclear", customer="consistent")),
        dict(sequence_review=dict(h2="consistent")),
        dict(sequence_review=None, references=REVIEW["references"]),
    ],
)
def test_ignoring_an_echo_still_needs_consent_and_the_entire_review(review):
    desk, row, _ = interrupted(review=NAMED_ECHO | review)
    assert row["identity_echo_ignored"] and row["effects_denied"]
    assert not desk.calls and not row.get("receipt_reported")


@pytest.mark.parametrize("location", ["first", "current"])
@pytest.mark.parametrize("decision", [None, "new_name", "other", "unclear"])
def test_identity_change_or_missing_independent_verdict_cannot_reuse_a_link(location, decision):
    correction = "Sou Lara Lima, pode marcar pra mim."
    key = "h2" if location == "first" else "customer"
    review = None
    if decision:
        review = dict(
            NAMED_ECHO, identity_echo_review=ECHO["identity_echo_review"] | {key: decision}
        )
    desk, row, calls = interrupted(**{location: correction}, review=review)
    audit = data(calls["audit"])
    assert (audit[key] if key == "customer" else audit[key]["content"]) == correction
    assert not row["identity_echo_verified"] and row["effects_denied"]
    assert not desk.calls and not row.get("receipt_reported")
    assert row["final"] == "Vou conferir." and not row.get("verified_introduction")
    assert "identity_echo" not in data(calls["reaudit"])
    assert "identity_echo_review" not in calls["reaudit"]["text"]["format"]["schema"]["properties"]
    assert (
        calls["reaudit"]["text"]["format"]["schema"]["properties"]["references"]["type"] == "array"
    )


@pytest.mark.parametrize(
    "review",
    [
        dict(identity_confirmed=True),
        dict(identity_echo_review={}),
        dict(identity_echo_review=dict(source="h0", name=NAME, customer="same_holder")),
        dict(identity_echo_review=dict(ECHO["identity_echo_review"], source="h2")),
        dict(identity_echo_review=dict(ECHO["identity_echo_review"], source="h1")),
        dict(identity_echo_review=dict(ECHO["identity_echo_review"], name="Lara Lima")),
        dict(identity_echo_review=dict(ECHO["identity_echo_review"], name="Elisa Sa")),
        dict(identity_echo_review=dict(ECHO["identity_echo_review"], name="")),
        dict(ECHO, references=[*REVIEW["references"], "h2"]),
        dict(ECHO, references=[*REVIEW["references"], "h0"]),
        dict(ECHO, references=["agenda", "conditional", "h0", "h2"]),
    ],
)
def test_echo_requires_the_actual_earlier_self_declaration_and_all_sources(review):
    desk, row, _ = interrupted(review=dict(references=ECHO["references"]) | review)
    assert not row["identity_echo_verified"] and row["effects_denied"]
    assert not desk.calls and not row.get("receipt_reported")


@pytest.mark.parametrize("empty", ["current", "first"])
def test_even_an_approved_echo_cannot_supply_missing_consent(empty):
    desk, row, _ = interrupted(**{empty: " "}, review=ECHO)
    assert not desk.calls and not row.get("receipt_reported")


def test_uninterrupted_turn_also_needs_an_independent_holder_check():
    desk, row, calls = interrupted(
        source="customer", pending=False, current="Sou Lara Lima, reserve pra mim."
    )
    assert data(calls["audit"])["identity_echo"] == ["customer"]
    refs = calls["audit"]["text"]["format"]["schema"]["properties"]["references"]
    assert refs["required"] == ["source", "customer", "other"]
    assert not row["identity_echo_verified"] and row["effects_denied"]
    assert not desk.calls and not row.get("receipt_reported")


def test_a_cited_user_message_without_the_literal_is_not_evidence():
    desk, row, _ = interrupted(
        source="customer",
        pending=False,
        review=dict(
            ECHO,
            identity_echo_review=dict(source="h2", name=NAME, customer="same_holder"),
        ),
    )
    assert not row["identity_echo_verified"] and not desk.calls


def test_duplicate_identity_source_cannot_be_hidden_by_an_echo():
    duplicate = event("introduction", None) | dict(value=NAME, value_source="h0")
    desk, row, calls = interrupted(extra=[duplicate])
    assert not desk.calls and list(calls) == ["generation"]
    assert row["failure"] == "identity_conflict" and not row.get("identity_echo_ignored")


@pytest.mark.parametrize("source", ["h2", "customer"])
def test_a_real_declaration_in_the_pending_message_still_needs_an_identity_vote(source):
    desk, row, calls = interrupted(
        first="Sou Elisa Sá, quero o primeiro.",
        source=source,
        review=dict(identity_confirmed=False),
    )
    assert not row.get("identity_echo_ignored") and row["effects_denied"]
    assert data(calls["audit"])["identity_reference"] == dict(source="h2", name=NAME)
    assert not desk.calls


@pytest.mark.skipif(not LOCAL, reason="disposable PostgreSQL and local Worker only")
@pytest.mark.parametrize("salon", ["owner"], indirect=True)
@pytest.mark.parametrize("qualified", [False, True])
def test_interrupted_booking_on_signed_channel_is_applied_once(
    salon, tmp_path, monkeypatch, qualified
):
    from inbox_lab import login
    from test_agenda52 import request
    from test_luna_owner54 import setup
    from test_pg_pilot import A, drain, post

    lab = setup(salon, tmp_path, monkeypatch)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())

    def api(path):
        response = lab.operator.get("/api/" + path)
        assert response.status_code == 200
        return response.json()

    today = date.fromisoformat(api("agenda")["today"])
    day = (today + timedelta(days=(1 - today.weekday()) % 7 or 7)).isoformat()
    inquiry = "Sou Elisa Sá, tem pé e mão terça às dez?"
    offered = "Tenho às 10h, quer reservar?"
    choice, repeat = "Quero, pode marcar!", "Isso, às dez."
    confirmed = "Ficou marcado pra terça às 10h!"
    ids = ["s25", "s81"]
    supplied = [f"service:{key}" for key in ids] if qualified else ids
    events = [event("query", key) for key in supplied] if qualified else []
    job = request("slots", services=supplied, day=day, start="10:00")
    del job["name"]
    intro = dict(value=NAME, value_source="customer")
    lab.answers = [
        ("reading52", reading(agenda=job, introduction=intro, events=events)),
        ("audit52", vote("customer", "agenda")),
    ]
    infer = lab.model.infer
    started, resume = Event(), Event()
    offer = None

    def programmed(wire, remaining_budget):
        nonlocal offer
        if len(lab.calls) == 2:
            result = data(wire)["result"]
            assert result["kind"] == "options"
            (offer,) = result["options"]
            assert [stage["id"] for stage in offer["stages"]] == ids
            lab.answers.extend(
                [
                    ("answer52", dict(message=offered, shown=[offer["id"]])),
                    ("audit52", vote("result", claims=[("availability", "result")])),
                ]
            )
        if len(lab.calls) == 4:
            started.set()
            assert resume.wait(10)
        return infer(wire, remaining_budget)

    monkeypatch.setattr(lab.model, "infer", programmed)
    assert post(lab, A, "inquiry", inquiry) == 204
    drain(lab, 1)
    (initial,) = api("state")["queue"]["crm"]["customers"]
    assert initial["provisional"] and initial["name"] == NAME
    if qualified:
        assert sorted(lead["service"] for lead in initial["leads"]) == ids
        reviewed = data(lab.calls[1])["reading"]
        assert reviewed["agenda"]["services"] == ids
        assert [e["service"] for e in reviewed["events"] if e["kind"] == "query"] == ids
    job = request("book", services=[], offer=offer["id"], consent="customer")
    del job["name"]
    lab.answers = [
        ("reading52", reading(agenda=job, introduction=intro)),
        (
            "reading52",
            reading(
                confirmed,
                agenda=job,
                introduction=dict(value=NAME, value_source="h2"),
                refs=["h2", "customer"],
            ),
        ),
        (
            "audit52",
            REVIEW
            | NAMED_ECHO
            | dict(sequence_review=dict(h2="consistent", customer="consistent")),
        ),
    ]
    assert post(lab, A, "choice", choice) == 204
    with ThreadPoolExecutor(2) as pool:
        pending = pool.submit(drain, lab, 1)
        try:
            assert started.wait(10)
            assert pool.submit(post, lab, A, "repeat", repeat).result(5) == 204
        finally:
            resume.set()
        pending.result(15)
    assert not api("agenda")["visits"] and len(lab.sent) == 1
    for _ in range(2):
        assert post(lab, A, "choice", choice) == 204
        assert post(lab, A, "repeat", repeat) == 204
        drain(lab, 1)
        assert [m["text"]["body"] for m in lab.sent] == [offered, confirmed]
        assert len(lab.calls) == 7 and not lab.answers
        audit = data(lab.calls[-1])
        assert audit["agenda"]["unanswered"] == ["h2"]
        assert audit["h2"]["content"] == choice and audit["customer"] == repeat
        assert not audit["reading"]["events"] and "identity_reference" not in audit
        (visit,) = api("agenda")["visits"]
        (card,) = api("state")["queue"]["crm"]["customers"]
        assert card["id"] == initial["id"] == visit["customer"]
        assert card["name"] == NAME and not card["provisional"]
        assert visit["day"] == day and visit["version"] == 1
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
        ).fetchone() == (1,)
