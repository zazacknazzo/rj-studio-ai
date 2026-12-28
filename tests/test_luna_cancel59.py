"""Current whole-visit orders. The two provider responses are independently scripted."""

import os
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from test_agenda52 import client, request, setup, trace
from test_agenda_coordinates54 import fixture
from test_agenda_interruption53 import YES, Pair
from test_agenda_team53 import fresh as isolated
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52

fresh = isolated
MESSAGE = "Desmarca pra mim a visita toda de amanhã. Vou deixar pra depois."
SENT = "Cancelei sua visita de amanhã."
QUESTION = "Quer cancelar sua visita inteira de amanhã?"
RECEIPT = vote("result", booking_claim="cancel", claims=[("operation", "result")])


def order(visit, day):
    return dict(
        decision="cancel_my_whole_visit_now",
        order="Desmarca",
        locator="amanhã",
        visit=visit,
        day=day,
        start=None,
        services=[],
    )


class Calendar:
    current = True

    def __init__(self, monkeypatch):
        monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
        monkeypatch.setattr(agenda52, "uuid4", lambda: SimpleNamespace(hex="pending"))
        monkeypatch.setattr(crm52, "agenda_write", lambda *_: nullcontext())
        self.writes = []
        self.checked = []
        self.shown = []
        self.cal, target = fixture()
        cal = self.cal
        cal.today = "2032-04-05"
        cal.customer = dict(id="owner", name="Vera Luz")
        cal.person = "owner"
        cal.db, cal.inbound = None, 5
        self.visit = cal.future[0]
        self.visit.update(customer="owner", sender=None, status="confirmed")
        for item, service in zip(self.visit["items"], cal.view["services"], strict=True):
            item["name"] = service["name"]
        self.scope = order(target["visit"], target["day"])
        self.context = dict(
            today=cal.today,
            identified=True,
            identity=dict(name_required=False, source="linked_customer", full_name_on_file=True),
            visits=cal.visits(),
            offers=[],
        )
        cal.run = self.save

    def save(self, **cmd):
        self.writes.append(cmd)
        saved = dict(self.visit, version=4, status=cmd["status"])
        return dict(self.cal.view, visits=[saved], result={"id": saved["id"]})

    def run(self, method, *args):
        if method == agenda52.context:
            return self.context
        assert method == agenda52.carry
        self.shown = args[1]
        return True

    def execute(self, job, approved):
        self.checked.append((job.op, approved))
        if approved:
            return self.cal.commit(job, self.message)
        return self.cal.read(job)

    def turn(self, *, message=MESSAGE, author=None, review=None, request_changes=None, **kwargs):
        self.message = message
        job = request("cancel", visit=self.scope["visit"], services=[], consent="customer")
        return run(
            reading(agenda=job | (request_changes or {}), cancel_scope=author or self.scope),
            review or vote("customer", "agenda", cancel_scope=self.scope),
            message=message,
            history=[],
            timestamps=[],
            tools=self,
            **kwargs,
        )


def test_direct_order_requires_no_repeat_and_reports_only_the_committed_visit(monkeypatch):
    desk = Calendar(monkeypatch)
    row, calls = desk.turn(repair=answer(SENT), again=RECEIPT)
    assert row["final"] == SENT and row["receipt_reported"]
    assert desk.checked == [("cancel", True)]
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")]
    assert row["evidence"]["agenda_proof"]["saved"] == dict(id="visit", version=4)
    assert data(calls["audit"])["reading"]["agenda"] == dict(op="cancel")
    assert "cancel_scope" not in data(calls["audit"])["reading"]
    assert "saved" not in data(calls["correction"])["result"]
    for stage, call in calls.items():
        schema = call["text"]["format"]["schema"]
        assert ("cancel_scope" in schema["required"]) == (stage in {"generation", "audit"})
    props = calls["generation"]["text"]["format"]["schema"]["$defs"]["Request"]["properties"]
    assert "cancel" in props["op"]["enum"] and "confirm" not in props["op"]["enum"]
    assert "_cancel" not in props


def test_two_visits_require_coordinates_that_actually_distinguish_them(monkeypatch):
    desk = Calendar(monkeypatch)
    desk.cal.future.append(dict(desk.visit, id="other", day="2032-04-07"))
    desk.context["visits"] = desk.cal.visits()
    row, _ = desk.turn(repair=answer(SENT), again=RECEIPT)
    assert row["receipt_reported"] and [cmd["id"] for cmd in desk.writes] == ["visit"]


def test_generic_order_does_not_choose_the_only_visit(monkeypatch):
    desk = Calendar(monkeypatch)
    desk.scope.update(locator="minha visita", day=None)
    row, _ = desk.turn(
        message="Desmarca minha visita.",
        repair=dict(message=QUESTION, shown=["pending"]),
        again=vote("result", status_question="ask_cancel"),
    )
    assert not desk.writes and row["final"] == QUESTION


@pytest.mark.parametrize(
    "missing",
    [
        "author",
        "auditor",
        "citation",
        "consent",
        "condition",
        "whole_order",
        "current_locator",
        "exact_visit",
        "date",
        "same_coordinates",
        "specific_coordinate",
        "single_match",
        "linked_identity",
        "changed_plan",
    ],
)
def test_missing_evidence_can_only_offer_an_audited_check(monkeypatch, missing):
    desk = Calendar(monkeypatch)
    first, second, changes = desk.scope.copy(), desk.scope.copy(), {}
    refs = ["customer", "agenda"]
    if missing == "author":
        first = {"decision": "unclear"}
    elif missing == "auditor":
        second = None
    elif missing == "citation":
        refs.remove("customer")
    elif missing == "consent":
        changes["consent"] = None
    elif missing == "condition":
        changes["condition"] = "se der"
    elif missing == "whole_order":
        first["order"] = second["order"] = "amanhã"
    elif missing == "current_locator":
        first["locator"] = second["locator"] = "sexta"
    elif missing == "exact_visit":
        second["visit"] = "other"
    elif missing == "date":
        first["day"] = second["day"] = "2032-04-11"
    elif missing == "same_coordinates":
        second["start"] = "13:00"
    elif missing == "specific_coordinate":
        first["day"] = second["day"] = None
    elif missing == "single_match":
        desk.context["visits"].append(dict(desk.context["visits"][0], id="other"))
    elif missing == "linked_identity":
        desk.context["identity"].update(source="declared_contact")
    elif missing == "changed_plan":
        second["decision"] = "unclear"
    row, _ = desk.turn(
        author=first,
        review=vote(*refs, cancel_scope=second),
        request_changes=changes,
        repair=dict(message=QUESTION, shown=["pending"]),
        again=vote("result", status_question="ask_cancel"),
    )
    assert not desk.writes and desk.checked == [("check_cancel", False)]
    assert row["final"] == QUESTION and desk.shown == ["pending"]


@pytest.mark.parametrize("change", ["owner", "version", "scope", "extra", "midnight"])
def test_recheck_under_lock_never_retargets_an_order(monkeypatch, change):
    desk = Calendar(monkeypatch)
    if change == "owner":
        desk.cal.person = "another"
    elif change == "version":
        desk.visit["version"] += 1
    elif change == "scope":
        desk.visit["items"][0]["staff"] = "b"
    elif change == "extra":
        desk.cal.future.append(dict(desk.visit, id="other"))
    else:
        desk.cal.today = "2032-04-06"
    row, _ = desk.turn(repair=answer(SENT), again=RECEIPT)
    assert desk.checked == [("cancel", True)] and not desk.writes
    assert row["evidence"]["agenda_proof"]["kind"] == "expired" and not row["final"]


def test_final_change_vetoes_the_operation_even_with_both_scope_objects(monkeypatch):
    desk = Calendar(monkeypatch)
    row, _ = desk.turn(
        message=MESSAGE + " Não, deixa marcado mesmo.",
        review=vote(
            "customer", "agenda", cancel_scope=desk.scope, authorized=False, issue="Ela desistiu."
        ),
        repair=answer("Tudo bem!"),
        again=vote("customer"),
    )
    assert not desk.checked and not desk.writes and row["effects_denied"]


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")
def test_direct_order_commits_exactly_the_reviewed_version(fresh, monkeypatch):
    pair = Pair(monkeypatch)
    root = fresh("explicit-cancel")
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        d.send(YES, ref)
        (before,) = d.agenda()["visits"]
        pair.calls.clear()
        scope = order(agenda52._ref(before), before["day"])
        pair.plan = reading(
            agenda=request("cancel", visit=scope["visit"], services=[], consent="customer"),
            cancel_scope=scope,
        )
        pair.override[2] = vote("customer", "agenda", cancel_scope=scope)
        pair.override[4] = RECEIPT
        pair.reply = SENT
        assert d.send(MESSAGE, ref)[1] == SENT
        (after,) = d.agenda()["visits"]
        row, state, *_ = trace(d)[-1]
        assert after["id"] == before["id"] and after["version"] == before["version"] + 1
        assert after["status"] == "cancelled" and after["items"] == before["items"]
        assert row["receipt_reported"] and state["receipt"]["completed"] == "cancel"
