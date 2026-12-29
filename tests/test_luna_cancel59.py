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

from rj_studio_ai.livia_pg import agenda52, cancel_visit, crm52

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


@pytest.mark.parametrize("swap", [False, True])
def test_equivalent_arrivals_and_extra_matching_details_preserve_the_order(monkeypatch, swap):
    desk = Calendar(monkeypatch)
    later = [dict(item, start=item["start"] + 120) for item in desk.visit["items"]]
    desk.cal.future.append(dict(desk.visit, id="later", items=later, start=900, end=975))
    desk.context["visits"] = desk.cal.visits()
    first = dict(desk.scope, start="13:00")
    second = dict(desk.scope, start="13h00", services=["f-23", "f-82"])
    if swap:
        first, second = second, first
    row, _ = desk.turn(
        message="Desmarca a visita toda de amanhã às 13h, pé e mão.",
        author=first,
        review=vote("customer", "agenda", cancel_scope=second),
        request_changes=dict(start=first["start"]),
        repair=answer(SENT),
        again=RECEIPT,
    )
    assert row["receipt_reported"] and [cmd["id"] for cmd in desk.writes] == ["visit"]


@pytest.mark.parametrize("hour", ["00h00", "09:05", "23h59"])
def test_structured_arrival_is_canonical(hour):
    scope = cancel_visit.Scope.model_validate(dict(order("v", None), start=hour))
    assert scope.start == hour.replace("h", ":")


@pytest.mark.parametrize(
    "hour", ["24:00", "23h60", "9h00", "09h", "13:0", "13H00", "13.00", "１３h００", "13h00 "]
)
def test_invalid_arrival_is_never_discarded_as_an_extra_field(hour):
    with pytest.raises(ValueError, match="invalid_arrival"):
        cancel_visit.Scope.model_validate(dict(order("v", None), start=hour))


@pytest.mark.parametrize("late", [False, True])
def test_shared_day_alone_must_be_unique_before_and_under_lock(monkeypatch, late):
    desk = Calendar(monkeypatch)
    # Both full readings uniquely select the first visit. Only the day is shared.
    item = dict(desk.visit["items"][0], start=900)
    desk.cal.future.append(dict(desk.visit, id="extra", items=[item], start=900, end=945))
    if not late:
        desk.context["visits"] = desk.cal.visits()
    row, _ = desk.turn(
        message="Desmarca a visita toda de amanhã às 13h, pé e mão.",
        author=dict(desk.scope, start="13:00"),
        review=vote("customer", "agenda", cancel_scope=dict(desk.scope, services=["f-23", "f-82"])),
        repair=answer(SENT) if late else dict(message=QUESTION, shown=["pending"]),
        again=RECEIPT if late else vote("result", status_question="ask_cancel"),
    )
    assert not desk.writes
    if late:
        assert desk.checked == [("cancel", True)]
        assert row["evidence"]["agenda_proof"]["kind"] == "expired" and not row["final"]
    else:
        assert desk.checked == [("check_cancel", False)] and row["final"] == QUESTION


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
        "no_common_coordinate",
        "extra_day",
        "extra_arrival",
        "extra_services",
        "partial_services",
        "malformed_arrival",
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
    elif missing == "no_common_coordinate":
        second.update(day=None, start="13:00")
    elif missing == "extra_day":
        first.update(day=None, start="13:00")
        second.update(day="2032-04-11", start="13h00")
    elif missing == "extra_arrival":
        second["start"] = "13h45"
    elif missing == "extra_services":
        first["services"] = ["f-82", "f-23"]
    elif missing == "partial_services":
        second["services"] = ["f-23"]
    elif missing == "malformed_arrival":
        first["start"] = "13h"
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


@pytest.mark.parametrize("both", [False, True])
def test_full_quote_can_include_the_visit_locator(monkeypatch, both):
    desk = Calendar(monkeypatch)
    full = dict(
        desk.scope,
        order="Desmarca pra mim a visita toda de amanhã",
        locator="visita toda de amanhã",
    )
    row, _ = desk.turn(
        author=full,
        review=vote("customer", "agenda", cancel_scope=full if both else desk.scope),
        repair=answer(SENT),
        again=RECEIPT,
    )
    assert row["receipt_reported"] and len(desk.writes) == 1


@pytest.mark.parametrize("quote", ["", "amanhã", "amanhã.", "amanhã!", "amanhã amanhã"])
def test_a_locator_alone_is_never_authorization(quote):
    scope = cancel_visit.Scope.model_validate(dict(order("v", None), order=quote))
    assert not scope.grounded(quote)


@pytest.mark.parametrize(
    "change", ["none", "different_name", "stale", "no_consent", "veto", "missing_source"]
)
def test_citing_the_original_holder_never_supplies_or_replaces_consent(monkeypatch, change):
    from datetime import UTC, datetime, timedelta

    desk = Calendar(monkeypatch)
    desk.message = MESSAGE
    name = "Vera Luz" if change != "different_name" else "Sandra Vaz"
    stamp = datetime.now(UTC) - timedelta(hours=25 if change == "stale" else 1)
    job = request(
        "cancel",
        visit=desk.scope["visit"],
        services=[],
        consent=None if change == "no_consent" else "customer",
    )
    plan = reading(
        agenda=job,
        introduction=dict(value=name, value_source="h0"),
        refs=["h0"],
        cancel_scope=desk.scope,
    )
    refs = ["customer", "agenda"]
    if change != "missing_source":
        refs += ["identity_reference", "h0"]
    review = vote(*refs, identity_confirmed=change != "veto", cancel_scope=desk.scope)
    row, _ = run(
        plan,
        review,
        message=MESSAGE,
        history=[dict(role="user", content="Sou " + name)],
        timestamps=[stamp.strftime(crm52._STAMP)],
        zone="UTC",
        tools=desk,
        repair=answer(SENT),
        again=RECEIPT,
    )
    if change == "none":
        assert row["receipt_reported"] and len(desk.writes) == 1
    else:
        assert not desk.writes and not row["final"]


@pytest.mark.parametrize("op", ["check_cancel", "cancel"])
@pytest.mark.parametrize("review_copied", [False, True])
def test_explicit_whole_order_with_calendar_labels_needs_blind_review(
    monkeypatch, review_copied, op
):
    desk = Calendar(monkeypatch)
    scope = dict(desk.scope, locator="amanhã às 13h", start="13:00")
    copied = dict(scope, services=["f-23", "f-82"], service_quotes=["Pedicure", "Manicure"])
    row, calls = desk.turn(
        message="Desmarca os dois serviços de amanhã às 13h.",
        request_changes=dict(op=op, services=copied["services"]),
        author=copied,
        review=vote("customer", "agenda", cancel_scope=copied if review_copied else scope),
        repair=answer(SENT),
        again=RECEIPT,
    )
    assert row["reading"]["agenda"]["op"] == op
    audit = data(calls["audit"])
    assert audit["reading"]["agenda"] == {"op": "cancel"}
    assert "cancel_scope" not in audit["reading"] and "result" not in audit
    assert "cancel_scope" in calls["audit"]["text"]["format"]["schema"]["required"]
    assert desk.checked == [("cancel", True)] and row["receipt_reported"]
    assert desk.writes == [dict(op="status", id="visit", version=3, status="cancelled")]


@pytest.mark.parametrize(
    "change",
    [
        "no_review",
        "no_consent",
        "different_visit",
        "missing_day",
        "missing_time",
        "false_order",
        "false_locator",
        "false_service",
        "other_id",
        "stage",
        "tie",
        "late_tie",
    ],
)
def test_lookup_cannot_infer_a_whole_order_or_use_copied_names(monkeypatch, change):
    desk = Calendar(monkeypatch)
    first = dict(
        desk.scope,
        locator="amanhã às 13h",
        start="13:00",
        services=["f-23", "f-82"],
        service_quotes=["Pedicure", "Manicure"],
    )
    second = first.copy()
    changes = dict(op="check_cancel")
    if change == "no_review":
        second = None
    elif change == "no_consent":
        changes["consent"] = None
    elif change == "different_visit":
        second["visit"] = "other"
    elif change == "missing_day":
        second["day"] = None
    elif change == "missing_time":
        second["start"] = None
    elif change == "false_order":
        first["order"] = "Cancele"
    elif change == "false_locator":
        second["locator"] = "hoje"
    elif change == "false_service":
        first["service_quotes"] = ["Pedicure", "Corte"]
    elif change == "other_id":
        first["services"] = ["f-23", "f-20"]
    elif change == "stage":
        second.update(decision="cancel_my_stage_now", services=["f-23"], service_quotes=["pé"])
    else:
        desk.cal.future.append(dict(desk.visit, id="other", items=desk.visit["items"][:1]))
        if change == "tie":
            desk.context["visits"] = desk.cal.visits()
    row, _ = desk.turn(
        message="Desmarca os dois serviços de amanhã às 13h.",
        author=first,
        request_changes=changes,
        review=vote("customer", "agenda", cancel_scope=second),
        repair=answer(QUESTION),
        again=vote("customer"),
    )
    assert not desk.writes
    if change == "stage":
        assert row["evidence"]["agenda_proof"]["kind"] == "missing_visit"
    if change == "late_tie":
        assert row["evidence"]["agenda_proof"]["kind"] == "expired"


@pytest.mark.parametrize("consent", ["customer", None])
def test_partial_scope_mislabeled_lookup_cannot_offer_a_whole_visit(monkeypatch, consent):
    desk = Calendar(monkeypatch)
    desk.scope.update(decision="cancel_my_stage_now", services=["f-23"], service_quotes=["pé"])
    row, _ = desk.turn(
        message="Desmarca só o pé de amanhã.",
        request_changes=dict(op="check_cancel", consent=consent),
        repair=answer("Qual etapa?"),
        again=vote("customer"),
    )
    assert not desk.writes and not desk.shown
    assert row["evidence"]["agenda_proof"]["kind"] == "missing_visit"


@pytest.mark.parametrize(
    "locator,allowed",
    [
        ("amanhã; os dois serviços das 13h", True),
        ("sexta; os dois serviços das 13h", False),
        ("amanhã; os dois serviços das 17h", False),
        ("os dois serviços das 13h; amanhã", False),
        ("amanhã; amanhã", False),
        ("amanhã; ", False),
        ("amanhã; Desmarca", False),
    ],
)
def test_separate_locator_quotes_need_the_original_order(monkeypatch, locator, allowed):
    desk = Calendar(monkeypatch)
    first = dict(
        desk.scope,
        start="13:00",
        locator="os dois serviços das 13h",
        services=["f-23", "f-82"],
        service_quotes=["pedicure", "manicure"],
    )
    second = dict(desk.scope, start="13:00", locator=locator)
    row, _ = desk.turn(
        message="Não consigo ir amanhã. Desmarca os dois serviços das 13h, por favor.",
        author=first,
        review=vote("customer", "agenda", cancel_scope=second),
        repair=answer(SENT),
        again=RECEIPT,
    )
    assert bool(desk.writes) is allowed
    assert bool(row.get("receipt_reported")) is allowed
