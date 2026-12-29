"""Two appointments in one utterance. Only the offered appointment may be created."""

from copy import deepcopy
from types import SimpleNamespace

import pytest
from test_luna_identity54 import action
from test_luna_review52 import FACTS, answer, data, reading, run, service, vote

from rj_studio_ai import livia_pg
from rj_studio_ai.livia_pg import agenda52, agenda_chat, slot_proof

ACCEPT = "Pode marcar essa outra também. Me relembra os dois dias, as horas e quem atende?"
FIRST = "O design continua na sexta, 14/03, às 9h30, com a Nara."
NEW = "Coloração confirmada para quarta-feira, 19/03, às 15h, com a Sol."
PAIR = NEW + " " + FIRST
REVIEW = vote(
    "customer",
    "agenda",
    "conditional",
    claims=[("operation", "conditional"), ("visit_status", "agenda")],
    clock_roles=["arrival", "arrival"],
    booking_claim="book",
)


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


class Desk(agenda52._Calendar):
    """Keep real delivery selection, commit validation and receipt projection."""

    current = True

    def __init__(self):
        self.customer = dict(id="owner", version=3, name="Ana Lara")
        self.inbound, self.person, self.today = 9, "owner", "2031-03-01"
        self.db = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchone=lambda: None))
        self.first = dict(
            id="private-first",
            version=4,
            customer=self.person,
            sender=None,
            day="2031-03-14",
            status="confirmed",
            start=570,
            end=610,
            items=[dict(service="iris", name="Design", staff="a", start=570)],
        )
        self.future = [self.first]
        self.view = dict(
            now=540,
            pairsVersion=1,
            visits=[self.first],
            staff=[
                dict(id="a", name="Nara", version=2, skills=[]),
                dict(id="b", name="Sol", version=3, skills=[]),
            ],
            services=[dict(id="iris", name="Design"), dict(id="verb", name="Coloração")],
        )
        command = dict(
            op="visit",
            day="2031-03-19",
            items=[dict(service="verb", name="Coloração", staff="b", start=900)],
        )
        self.offer = dict(
            id="xy1",
            action="book",
            subject="self",
            day=command["day"],
            arrival="15:00",
            finish="16:00",
            stages=self._stages(command["items"]),
        )
        self.previous = dict(
            owner=self.owner(),
            subject_id=self.person,
            versions=self.versions([command]),
            options52={"xy1": dict(public=self.offer, command=command)},
            shown=["xy1"],
        )
        self.calls = []

    def context_for_review(self):
        return dict(
            today=self.today,
            team=self.team(),
            identity=dict(source="linked_customer"),
            visits=self.visits(),
            offers=[self.offer],
            last_shown=["xy1"],
        )

    def run(self, fn, *args):
        if fn == agenda52.carry:
            return True
        assert fn == agenda52.context
        return self.context_for_review()

    def execute(self, job, approved):
        self.calls.append((job.op, approved))
        return self.commit(job, ACCEPT)

    def accept(self, command, name):
        assert name is None
        created = dict(
            command,
            id="private-new",
            version=1,
            customer=self.person,
            sender=None,
            status="confirmed",
            start=900,
            end=960,
        )
        self.view["visits"].append(created)
        return self.proof(self.make_receipt(created, "book"))


def attempt(text=PAIR, review=REVIEW, desk=None, facts=FACTS, **job):
    desk = desk or Desk()
    row, calls = run(
        reading(text, agenda=action() | job),
        review,
        tools=desk,
        message=ACCEPT,
        facts=facts,
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    return desk, row, calls


@pytest.mark.parametrize(
    "text",
    [
        PAIR,
        FIRST + "\n" + NEW,
        PAIR.replace("14/03", "dia 14/03"),
        "Em 14/03 às 9h30 design com Nara, em 19/03 às 15h coloração com Sol.",
    ],
)
def test_authorized_summary_uses_the_validated_receipt_once(text):
    desk, row, calls = attempt(text)
    assert list(calls) == ["generation", "audit"]
    assert desk.calls == [("book", True)]
    assert row["status"] == "approved" and row["final"] == text and row["receipt_reported"]
    assert desk.view["visits"][0] == Desk().first and len(desk.view["visits"]) == 2
    assert row["evidence"]["agenda_proof"]["saved"]["reminder"]["id"] == desk.first["id"]
    assert data(calls["audit"])["proposal"] == answer(text)
    assert "private-first" not in str(calls) and "_reminder" not in str(calls)


@pytest.mark.parametrize(
    "wrong",
    [
        PAIR.replace("14/03", "15/03"),
        PAIR.replace("19/03", "18/03"),
        PAIR.replace("quarta-feira", "quinta"),
        PAIR.replace("sexta", "terça"),
        PAIR.replace("19/03", "19/03/2032"),
        PAIR.replace("14/03, ", ""),
        PAIR.replace("9h30", "15h"),
        PAIR.replace("15h", "9h30"),
        PAIR.replace("9h30", "9h45"),
        PAIR + " Às 17h.",
        PAIR.replace("Sol", "Nara"),
        PAIR.replace("Nara", "Sol"),
        PAIR.replace("Nara", "Nara Prado"),
        PAIR.replace(", com a Sol", ", com a Outra Profissional"),
        PAIR.replace("design", "coloração"),
        PAIR.replace("Coloração", "Design"),
        PAIR.replace(". O design", " ou o design"),
    ],
)
def test_inconsistent_utterance_cannot_write_or_leak_to_repair(wrong):
    desk, row, calls = attempt(wrong)
    assert not desk.calls and row["effects_denied"]
    assert wrong not in str(data(calls["correction"]))


@pytest.mark.parametrize(
    "change",
    [
        dict(booking_claim=None),
        dict(clock_roles=None),
        dict(clock_roles=["previous", "arrival"]),
        dict(references=["customer", "conditional"]),
        dict(claims=REVIEW["claims"][:1]),
        dict(claims=REVIEW["claims"][1:]),
        dict(approved=False, authorized=False, issue="Sem autorização."),
    ],
)
def test_independent_vote_must_certify_both_sources(change):
    desk, row, _ = attempt(review=REVIEW | change)
    assert not desk.calls and row["effects_denied"]


@pytest.mark.parametrize("job", [dict(condition="se couber"), dict(consent=None), dict(visit="x")])
def test_summary_cannot_supply_missing_authority(job):
    desk, row, _ = attempt(**job)
    assert not desk.calls and row["effects_denied"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.first.update(version=5),
        lambda d: d.first.update(status="cancelled"),
        lambda d: d.first.update(customer="someone-else"),
        lambda d: d.first.update(sender="someone-else"),
        lambda d: d.view["staff"][0].update(name="Sara"),
        lambda d: d.future.clear(),
        lambda d: d.previous.update(shown=[]),
    ],
)
def test_commit_checks_both_current_visits_before_writing(mutate):
    class Race(Desk):
        def execute(self, job, approved):
            mutate(self)
            return super().execute(job, approved)

    desk, row, calls = attempt(desk=Race())
    assert desk.calls == [("book", True)] and len(desk.view["visits"]) == 1
    assert row["evidence"]["agenda_proof"]["kind"] == "expired"
    assert not row.get("receipt_reported") and row["final"] != PAIR
    assert PAIR not in str(data(calls["correction"]))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p["saved"].pop("reminder"),
        lambda p: p["saved"]["reminder"].update(version=8),
        lambda p: p["slot"]["stages"][0].update(professional="Outra"),
        lambda p: p.update(offer="wrong"),
    ],
)
def test_no_prepared_success_on_incomplete_or_mismatched_receipt(mutate):
    class Incomplete(Desk):
        def execute(self, job, approved):
            proof = super().execute(job, approved)
            mutate(proof)
            return proof

    desk, row, calls = attempt(desk=Incomplete())
    assert len(calls) == 2 and desk.calls == [("book", True)]
    assert row["validation"] == "receipt_scope" and not row["final"]


def test_delivery_rechecks_both_appointments_and_staff(monkeypatch):
    desk, row, _ = attempt()
    records = deepcopy(desk.view["visits"])
    team = {p["id"]: p["name"] for p in desk.view["staff"]}
    # This test supplies an in-memory database, including its customer lookup.
    monkeypatch.setattr(
        livia_pg, "crm", SimpleNamespace(person=lambda *_: desk.person), raising=False
    )

    def execute(sql, args=()):
        if "private_turns" in sql:
            result = (row["evidence"]["agenda_proof"], "opaque", None, None, [])
        elif "JOIN agenda_records" in sql:
            result = next(
                ((v,) for v in records if args == (9, v["id"], str(v["version"]), "opaque")), None
            )
        else:
            assert "staff" in sql
            return team.items()
        return SimpleNamespace(fetchone=lambda: result)

    db = SimpleNamespace(execute=execute)
    assert agenda_chat.current_delivery(db, 9)
    for visit in records:
        visit["version"] += 1
        assert not agenda_chat.current_delivery(db, 9)
        visit["version"] -= 1
    team["a"] = "Outra"
    assert not agenda_chat.current_delivery(db, 9)


def test_search_distinguishes_the_only_new_choice_from_the_existing_appointment():
    desk = Desk()
    agenda = desk.context_for_review() | dict(offers=[], last_shown=[])
    context = dict(
        agenda=agenda,
        result=dict(kind="options", requested_day=desk.offer["day"], options=[desk.offer]),
        reading=dict(agenda=dict(op="slots", subject="self", services=["verb"])),
    )
    ballot = vote(
        "customer",
        "result",
        "agenda",
        claims=[("appointment_slot", "result"), ("visit_status", "agenda")],
        date_roles=["destination", "current"],
        clock_roles=["arrival", "arrival"],
    )
    line = NEW.replace("confirmada", "disponível").replace("15h", "[[vaga]]") + " " + FIRST

    def evaluate(text, review):
        msg, error = slot_proof.bind(text, ["xy1"], context)
        evidence = dict(context, proposal=dict(message=msg, shown=["xy1"]))
        return msg, slot_proof.review_offer(error, review, evidence)

    assert evaluate(line, ballot) == (line.replace("[[vaga]]", "15h"), None)
    for change in (
        dict(date_roles=None),
        dict(clock_roles=["arrival"]),
        dict(claims=ballot["claims"][:1]),
    ):
        assert evaluate(line, ballot | change)[1]
    for wrong in (
        line.replace("Nara", "Sol"),
        line.replace("9h30", "9h"),
        line.replace("14/03", "13/03"),
    ):
        assert evaluate(wrong, ballot)[1]


@pytest.mark.parametrize(
    "wrong",
    [
        PAIR.replace("design", "design especial"),
        PAIR.replace("design", "design e maquiagem"),
        PAIR.replace("Coloração", "Coloração e make"),
        PAIR.replace("Coloração", "Coloração completa"),
    ],
)
def test_a_longer_or_additional_published_service_cannot_hide_in_either_visit(wrong):
    facts = FACTS | {
        "service:detail": service("detail", "Design especial", 9900),
        "service:other": service("other", "Maquiagem", 8900) | dict(synonyms="Make"),
        "service:full": service("full", "Coloração completa", 16000),
    }
    desk, row, _ = attempt(wrong, facts=facts)
    assert not desk.calls and row["effects_denied"]
    desk, row, _ = attempt(facts=facts)
    assert desk.calls == [("book", True)] and row["final"] == PAIR


def test_same_arrival_on_different_days_does_not_imply_a_transfer():
    desk = Desk()
    desk.first.update(start=900, end=940)
    desk.first["items"][0]["start"] = 900
    text = PAIR.replace("9h30", "15h")
    desk, row, _ = attempt(text, desk=desk)
    assert desk.calls == [("book", True)] and row["final"] == text
    assert [v["day"] for v in desk.view["visits"]] == ["2031-03-14", "2031-03-19"]


def test_same_arrival_reschedule_still_needs_a_verified_transfer():
    desk = Desk()
    agenda = desk.context_for_review()
    current = agenda["visits"][0]
    move = dict(
        desk.offer,
        action="reschedule",
        visit=current["id"],
        arrival="09:30",
        stages=current["stages"],
        finish=current["finish"],
    )
    context = dict(
        agenda=agenda,
        result=dict(kind="options", requested_day=move["day"], options=[move]),
        reading=dict(
            agenda=dict(op="slots", subject="self", services=["iris"], visit=current["id"])
        ),
    )
    ballot = vote(
        "customer",
        "result",
        "agenda",
        claims=[("appointment_slot", "result"), ("visit_status", "agenda")],
        date_roles=["current", "destination"],
        clock_roles=["arrival", "arrival"],
    )
    text = FIRST + " Posso mudar o design para quarta, 19/03, às 9h30, com a Nara."

    def evaluate(review):
        msg, error = slot_proof.bind(text, ["xy1"], context)
        evidence = dict(context, proposal=dict(message=msg, shown=["xy1"]))
        return slot_proof.review_offer(error, review, evidence)

    assert not evaluate(ballot)
    assert not evaluate(dict(ballot, clock_roles=["previous", "arrival"]))
    assert evaluate(dict(ballot, date_roles=["destination", "current"]))
    assert evaluate(dict(ballot, claims=ballot["claims"][:1]))
    assert evaluate(dict(ballot, references=["customer", "result"]))
    assert not slot_proof._two_visits(text, move, context)


def test_repeating_the_new_date_without_the_existing_time_does_not_prove_both_visits():
    text = NEW + " Seu design com a Nara também segue para 19/03."
    desk, row, calls = attempt(text, review=dict(REVIEW, clock_roles=["arrival"]))
    assert not desk.calls and row["effects_denied"]
    assert text not in str(data(calls["correction"]))


WRITTEN_NEW = "Coloração com a Sol ficou marcada para quarta, 19 de março, às 15h."
ITINERARY = "Você também tem design às 9h30 e escova às 10h30 com a Nara na sexta, 14 de março."


def multi(old=ITINERARY, new=WRITTEN_NEW, *, reverse=False, split=False, roles=None):
    desk = Desk()
    desk.first["end"] = 690
    desk.first["items"].append(
        dict(service="dry", name="Escova", staff="b" if split else "a", start=630)
    )
    facts = FACTS | {"service:dry": service("dry", "Escova", 7700)}
    text = old + " " + new if reverse else new + " " + old
    if roles is None:
        roles = ["arrival"] + ["other"] * len(slot_proof.review_clocks(old))
        if reverse:
            roles.reverse()
    return attempt(text, review=dict(REVIEW, clock_roles=roles), desk=desk, facts=facts)


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize(
    "old,split",
    [
        (ITINERARY, False),
        (ITINERARY.replace("14 de março", "14/03/2031"), False),
        ("Sexta, 14 de março de 2031, design e escova com a Nara às 9h30.", False),
        ("Dia 14/03, design às 9h30 com a Nara e escova às 10h30 com a Sol.", True),
        ("Design com a Nara e escova com a Sol, chegada às 9h30 em 14 de março.", True),
    ],
)
def test_previous_itinerary_has_its_own_date_team_and_clocks(old, split, reverse):
    desk, row, calls = multi(old, reverse=reverse, split=split)
    assert desk.calls == [("book", True)] and len(calls) == 2
    assert row["receipt_reported"] and old in row["final"] and WRITTEN_NEW in row["final"]
    assert len(desk.view["visits"]) == 2
    assert len(desk.first["items"]) == 2


@pytest.mark.parametrize(
    "bad",
    [
        dict(old=ITINERARY.replace("14 de março", "14 de junho")),
        dict(old=ITINERARY.replace("março", "marçozinho")),
        dict(old=ITINERARY.replace("14 de março", "14 de março de 2032")),
        dict(old=ITINERARY.replace("14 de março", "31 de fevereiro")),
        dict(old=ITINERARY.replace("sexta", "sábado")),
        dict(old=ITINERARY.replace("10h30", "10h15")),
        dict(old=ITINERARY.replace("9h30", "10h30")),
        dict(old=ITINERARY.replace("design", "escova")),
        dict(old=ITINERARY.replace("com a Nara", "com a Nara e a Sol")),
        dict(old=ITINERARY.replace("Nara", "Sol")),
        dict(split=True),
        dict(split=True, old="14/03, design e escova às 9h30 e 10h30 com a Nara e Sol."),
        dict(split=True, old="14/03, design às 9h30 e escova às 10h30 com a Nara e Sol."),
        dict(split=True, old="14/03, design às 9h30 com a Sol e escova às 10h30 com a Nara."),
        dict(new=WRITTEN_NEW.replace("março", "maio")),
        dict(new=WRITTEN_NEW.replace("15h", "9h30")),
        dict(new=WRITTEN_NEW.replace("Sol", "Nara")),
        dict(roles=["other", "arrival", "arrival"]),
        dict(roles=["arrival", "arrival", "departure"]),
        dict(roles=["arrival", "other"]),
    ],
)
def test_previous_itinerary_cannot_substitute_a_date_name_or_stage(bad):
    desk, row, _ = multi(**bad)
    assert not desk.calls and row["effects_denied"]


def test_two_simple_visits_accept_explicit_months_without_weekdays():
    text = (
        "Design com a Nara em 14 de março às 9h30. "
        "Coloração com a Sol em 19 de março de 2031 às 15h."
    )
    desk, row, _ = attempt(text)
    assert desk.calls == [("book", True)] and row["final"] == text


@pytest.mark.parametrize("reverse", [True, False])
def test_previous_role_belongs_only_to_the_existing_booking(reverse):
    roles = ["arrival", "previous"]
    text = PAIR
    if reverse:
        roles.reverse()
        text = FIRST + " " + NEW
    desk, row, _ = attempt(text, review=REVIEW | dict(clock_roles=roles))
    assert row["final"] == text and desk.calls == [("book", True)]
    desk, row, _ = multi(
        reverse=reverse,
        roles=["previous", "previous", "arrival"]
        if reverse
        else ["arrival", "previous", "previous"],
    )
    assert row["receipt_reported"] and desk.calls == [("book", True)]
    desk, row, _ = attempt(text, review=REVIEW | dict(clock_roles=list(reversed(roles))))
    assert not desk.calls and row["effects_denied"]
