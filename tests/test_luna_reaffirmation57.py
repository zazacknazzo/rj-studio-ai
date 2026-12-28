"""Two inbound messages, one delivered visit. No provider or database required."""

import copy
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from test_agenda52 import request
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52, dialogue

FIRST = "Pode marcar os dois pra mim."
ECHO = "Isso, confirmo os dois às 14h."
BOOKED = "Reservei a coloração e o design para as 14h."
CHECK = "Vou conferir antes de confirmar."
CONSISTENT = dict(h2="consistent", customer="consistent")
APPROVAL = dict(
    original_request="ordered_visit",
    time_scope="whole_visit",
    change_quote=None,
    decision="accepts",
)


@pytest.mark.parametrize(
    "action,count,applies",
    [
        ("book", 1, False),
        ("book", 2, True),
        ("reschedule", 2, True),
        ("cancel", 2, False),
        ("confirm", 2, False),
    ],
)
def test_arrival_guidance_is_scoped_to_multistage_slots(action, count, applies):
    offer = dict(id="one", action=action, stages=[dict(id="verb"), dict(id="iris")][:count])
    if action in {"book", "reschedule"}:
        offer["arrival"] = "14:00"
    context = dict(timeline={}, agenda=dict(offers=[offer]))
    for name, model in (("reading52", dialogue.Internal), ("audit52", dialogue.Verdict)):
        payload = dialogue.wire(name, model, "", context)
        assert (agenda52.VISIT_SCOPE in payload["instructions"]) is applies
        schema = payload["text"]["format"]["schema"]
        if name == "reading52" and applies:
            assert list(schema["properties"])[:2] == ["visit_reply", "agenda"]
            assert schema["required"] == list(schema["properties"])
        else:
            assert "visit_reply" not in schema["properties"]


def test_whole_visit_and_stages_are_visible_without_changing_the_offer():
    slot = dict(
        id="one",
        action="book",
        arrival="14:00",
        stages=[dict(id="verb", at="14:00"), dict(id="iris", at="17:30")],
    )
    context = dict(timeline={}, agenda=dict(offers=[slot]))
    before = copy.deepcopy(context)
    for name, model in (("reading52", dialogue.Internal), ("audit52", dialogue.Verdict)):
        payload = dialogue.wire(name, model, "", context)
        view = data(payload)["agenda"]
        assert view["offers"] == before["agenda"]["offers"]
        assert view["one_visit"] == dict(
            offer="one", start_for_entire_visit="14:00", included_services=["verb", "iris"]
        )
    assert context == before


class Desk(agenda52._Calendar):
    """Keep delivery scope, binding, coordinates and commit checks in production code."""

    current = True

    def __init__(self, message, stamp, shown):
        self.body, self.stamp = message, stamp
        self.person = "owner"
        self.customer = dict(id=self.person, name="Bianca Luz", version=1)
        self.today = "2032-04-05"
        self.future = []
        self.view = dict(
            staff=[dict(id="s", version=1, name="Sol")],
            services=[dict(id="verb", name="Coloração"), dict(id="iris", name="Design")],
            visits=[],
            pairsVersion=1,
            now=600,
        )
        self.inbound = 4
        self.db = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchone=lambda: None))
        items = [
            dict(service="verb", staff="s", start=840),
            dict(service="iris", staff="s", start=1050),
        ]
        cmd = dict(op="visit", day="2032-04-06", items=items)
        option = dict(
            id="one",
            action="book",
            day=cmd["day"],
            arrival="14:00",
            stages=self._stages(items),
            finish="18:30",
        )
        self.previous = dict(
            owner=self.owner(),
            subject_id=self.person,
            versions=self.versions([cmd]),
            options52={"one": dict(public=option, command=cmd)},
            shown=["one"] if shown else [],
        )

    def run(self, fn, *args):
        if fn == agenda52.context:
            return dict(
                offers=[item["public"] for item in self.delivered().values()],
                identity=dict(full_name_on_file=True, name_required=False),
                _unanswered=[self.stamp],
            )
        assert fn == agenda52.carry and not args[1]
        return True

    def execute(self, job, approved):
        assert approved and job.op == "book"
        return self.commit(job, self.body)

    def accept(self, cmd, name):
        assert cmd["op"] == "visit" and name is None
        self.view["visits"].append(dict(cmd, id="created", status="confirmed", version=1))
        return dict(
            kind="receipt", completed="book", saved=dict(id="created", version=1), finish="18:30"
        )


def attempt(
    monkeypatch,
    *,
    message=ECHO,
    choice=None,
    sequence=CONSISTENT,
    shown=True,
    reply=APPROVAL,
    assessment=APPROVAL,
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    now = datetime.now(UTC) - timedelta(seconds=30)
    desk = Desk(message, now, shown)
    review = vote(
        "customer",
        "h2",
        "agenda",
        claims=[("operation", "conditional")] if shown else [],
        booking_claim="book" if shown else None,
    )
    if sequence is not None:
        review["sequence_review"] = sequence
    if assessment is not None and shown:
        review["visit_review"] = assessment
    job = request("book", services=[], offer="one", consent="customer") | (choice or {})
    row, calls = run(
        reading(
            BOOKED,
            agenda=job,
            refs=["h2", "customer"],
            **({"visit_reply": reply} if shown and reply is not None else {}),
        ),
        review,
        message=message,
        tools=desk,
        zone="UTC",
        history=[
            dict(role="user", content="Queria fazer coloração e design amanhã."),
            dict(role="assistant", content="Tenho coloração às 14h e depois design às 17h30."),
            dict(role="user", content=FIRST),
        ],
        timestamps=[(now - timedelta(minutes=i)).strftime(crm52._STAMP) for i in (2, 1, 0)],
        repair=answer(CHECK),
        again=vote("customer"),
    )
    if reply is not None and reply != APPROVAL:
        assert list(calls) == ["generation"]
        return desk.view["visits"], row, None
    audit = data(calls["audit"])
    if shown:
        turns = calls["generation"]["input"][1:]
        assert [part["role"] for part in turns] == ["user", "assistant", "user"]
        assert json.loads(turns[-1]["content"]) == {"h2": FIRST, "customer": message}
    assert "visit_reply" not in audit and "visit_reply" not in audit["reading"]
    if shown and not choice:
        schema = calls["audit"]["text"]["format"]["schema"]
        assert (
            list(schema["properties"])[0] == "visit_review"
            and "sequence_review" in schema["required"]
        )
        assert schema["properties"]["visit_review"]["required"] == list(APPROVAL)
        author = calls["generation"]["text"]["format"]["schema"]
        assert author["properties"]["visit_reply"] == schema["properties"]["visit_review"]
    for stage in ("generation", "audit"):
        assert (agenda52.VISIT_SCOPE in calls[stage]["instructions"]) is shown
    assert audit["agenda"]["unanswered"] == ["h2"]
    assert audit["h2"]["content"] == FIRST and audit["customer"] == message
    return desk.view["visits"], row, audit


def test_reviewer_cannot_supply_an_absent_author_assessment(monkeypatch):
    visits, row, _ = attempt(monkeypatch, reply=None)
    assert not visits and row["effects_denied"] and not row.get("receipt_reported")


@pytest.mark.parametrize(
    "missing",
    [
        dict(reply=None, assessment=None),
        dict(sequence=None),
        dict(reply=None, assessment=None, sequence=None),
    ],
)
def test_citations_cannot_replace_required_reviews(monkeypatch, missing):
    visits, row, _ = attempt(monkeypatch, message="Espera, não marca ainda.", **missing)
    assert set(row["audit"]["references"]) >= {"h2", "customer"}
    assert not visits and row["effects_denied"] and not row.get("receipt_reported")
    assert row["final"] == CHECK


def test_grouping_does_not_merge_sources_or_swallow_assistant_turns():
    context = dict(
        agenda=dict(unanswered=["h1", "h2"], identity=dict(name_required=False)),
        timeline=dict.fromkeys(["h0", "h1", "h2"]),
    )
    repeated = dict(role="user", content="Sim.")
    last = dict(role="user", content="Espera, não marca!")
    body = dict(
        instructions="",
        input=[
            dict(role="user", content="{}"),
            dict(role="assistant", content="Posso reservar?"),
            repeated,
            repeated,
            last,
        ],
    )
    original = copy.deepcopy(body)
    for identity in (dict(name_required=True), {}):
        dialogue._group_visit_reply(
            body, dict(context, agenda=dict(context["agenda"], identity=identity))
        )
        assert body == original
    dialogue._group_visit_reply(body, context)
    assert json.loads(body["input"][-1]["content"]) == dict(
        h1="Sim.", h2="Sim.", customer="Espera, não marca!"
    )
    original["input"][-2] = dict(role="assistant", content="outra oferta")
    with pytest.raises(ValueError, match="interrupted_history"):
        dialogue._group_visit_reply(original, context)


@pytest.mark.parametrize(
    "assessment",
    [
        None,
        {},
        {"decision": "accepts"},
        APPROVAL | {"time_scope": "unclear"},
        APPROVAL | {"change_quote": "Somente se começar junto."},
        APPROVAL | {"decision": "changes"},
        APPROVAL | {"decision": "undecided"},
        APPROVAL | {"decision": "other"},
    ],
)
def test_each_review_must_independently_support_the_visit(monkeypatch, assessment):
    visits, row, _ = attempt(monkeypatch, assessment=assessment)
    assert not visits and row["effects_denied"] and not row.get("receipt_reported")


@pytest.mark.parametrize(
    "reply",
    [APPROVAL | {"decision": k} for k in ("changes", "undecided", "other")]
    + [APPROVAL | {"change_quote": "agora só mais tarde"}, APPROVAL | {"time_scope": "unclear"}],
)
def test_inconsistent_author_decisions_cannot_write(monkeypatch, reply):
    visits, row, _ = attempt(monkeypatch, reply=reply)
    assert not visits and row["status"] == "review"
    assert row["failure"] == "visit_reply_conflict"


def test_reaffirming_one_arrival_books_the_whole_offered_sequence(monkeypatch):
    visits, row, audit = attempt(monkeypatch)
    (visit,) = visits
    assert [(i["service"], i["start"]) for i in visit["items"]] == [("verb", 840), ("iris", 1050)]
    assert audit["reading"]["agenda"]["consent"] == ECHO
    assert row["status"] == "approved" and row["final"] == BOOKED
    assert row["receipt_reported"] and row["evidence"]["agenda_proof"]["saved"]["id"] == visit["id"]


@pytest.mark.parametrize(
    "message,choice",
    [
        ("Só se puder fazer os dois ao mesmo tempo.", dict(condition="ao mesmo tempo")),
        ("Só quero se ambos começarem às 14h.", dict(offsets=[0, 0])),
        ("Na verdade só o design.", dict(services=["iris"])),
        ("Inverte a ordem pra mim.", dict(services=["iris", "verb"])),
        ("Mudei de ideia. Só consigo às 15h.", dict(start="15:00")),
        ("Ainda não confirma.", dict(consent=None)),
    ],
)
def test_generic_approval_cannot_override_a_structured_constraint(monkeypatch, message, choice):
    visits, row, _ = attempt(monkeypatch, message=message, choice=choice)
    assert not visits and not row.get("receipt_reported")
    assert row["status"] == "approved" and row["final"] == CHECK


@pytest.mark.parametrize(
    "sequence",
    [
        dict(h2="consistent", customer="conflict"),
        dict(h2="unclear", customer="consistent"),
        dict(h2="consistent"),
    ],
)
def test_a_conflicting_or_unreviewed_part_cannot_authorize_the_other(monkeypatch, sequence):
    visits, row, _ = attempt(monkeypatch, message="Espera, não marca ainda.", sequence=sequence)
    assert not visits and not row.get("receipt_reported")
    assert row["effects_denied"] and row["final"] == CHECK


def test_search_result_never_shown_cannot_be_booked_even_after_two_yeses(monkeypatch):
    visits, row, audit = attempt(monkeypatch, shown=False)
    assert not audit["agenda"]["offers"] and not visits
    assert not row.get("receipt_reported") and row["final"] == CHECK
