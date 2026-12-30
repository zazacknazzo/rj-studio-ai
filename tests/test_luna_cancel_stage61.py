"""Two independent readings, one exact removal and an owner-bound receipt."""

import os
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from test_agenda52 import client, request, setup, trace
from test_agenda_interruption53 import YES, Pair, count
from test_agenda_team53 import fresh as isolated
from test_luna_cancel59 import MESSAGE, RECEIPT, SENT, Calendar, order
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda, agenda52, agenda_forms, crm52

fresh = isolated
PARTIAL = "Desmarca só o pé de amanhã. Mantenha a mão no horário dela."
NOTICE = vote(
    "result", booking_claim="cancel", claims=[("operation", "result")], partial_notice=True
)


def partial(scope):
    return dict(
        scope,
        decision="cancel_my_stage_now",
        locator="pé de amanhã",
        services=["f-23"],
        service_quotes=["pé"],
    )


class StageCalendar(Calendar):
    def __init__(self, monkeypatch):
        super().__init__(monkeypatch)
        self.scope = partial(self.scope)
        self.receipt = None
        for item, end in zip(self.visit["items"], [825, 855], strict=True):
            item.update(end=end, cents=4350, waitStart=0, waitEnd=0)
        self.cal.remember = self.remember

    def remember(self, proof, **kwargs):
        self.receipt = kwargs.get("receipt")
        return proof

    def save(self, **cmd):
        assert cmd["op"] == "cancel_stage"
        self.writes.append(cmd)
        form = agenda_forms.CancelStage(**cmd, key="action", conversation="conversation")
        book = object.__new__(agenda.Book)
        book.ai = book.own_agenda = book.full = book.writable = True
        book.now = datetime(2032, 4, 5, tzinfo=UTC)
        book.state = dict(
            visits={self.visit["id"]: self.visit},
            customers={"owner": dict(conversation="conversation")},
        )

        def save_visit(visit, _, *, removed_stage):
            assert removed_stage == form.service
            return dict(visit, version=visit["version"] + 1)

        book.save_visit = save_visit
        saved = book.cancel_stage(form)
        return dict(self.cal.view, visits=[saved], result={"id": saved["id"]})


def test_remove_only_one_item_and_replay_the_actual_partial_receipt(monkeypatch):
    desk = StageCalendar(monkeypatch)
    desk.visit.update(status="pending", sender="owner", fit=True)
    desk.context["visits"] = desk.cal.visits()
    first, second = desk.context["visits"][0]["stages"]
    message = "Retirei o pé de amanhã. A mão continua às 13h45."
    row, calls = desk.turn(message=PARTIAL, repair=answer(message), again=NOTICE)
    assert row["final"] == message and row["receipt_reported"]
    assert desk.writes == [dict(op="cancel_stage", id="visit", version=3, service="f-23")]
    assert data(calls["audit"])["reading"]["agenda"] == {"op": "cancel"}
    assert "cancel_scope" not in data(calls["audit"])["reading"]
    assert desk.cal.view["visits"] == [
        dict(desk.visit, start=825, items=desk.visit["items"][1:], version=4)
    ]
    proof = row["evidence"]["agenda_proof"]
    assert proof["status"] == "pending" and not proof["cancelled"]
    assert proof["removed_stage"] == first and proof["remaining_stages"] == [second]
    assert proof["completed"] == "cancel" and proof["finish"] == "14:15"
    assert data(calls["correction"])["result"]["removed_stage"] == first
    assert "saved" not in data(calls["correction"])["result"]
    assert desk.cal.proof(desk.receipt) == proof
    desk.cal.view["visits"][0]["version"] += 1
    assert desk.cal.proof(desk.receipt) == {"kind": "expired"}


def test_removing_last_stage_preserves_arrival_and_recomputes_finish(monkeypatch):
    desk = StageCalendar(monkeypatch)
    desk.scope.update(services=["f-82"], service_quotes=["mão"], locator="a mão")
    row, _ = desk.turn(
        message="Desmarca só a mão de amanhã.",
        request_changes=dict(services=["f-82"]),
        repair=answer("Retirei a mão. O pé continua às 13h."),
        again=NOTICE,
    )
    assert row["receipt_reported"]
    assert desk.cal.view["visits"] == [
        dict(desk.visit, end=825, items=desk.visit["items"][:1], version=4)
    ]
    assert row["evidence"]["agenda_proof"]["finish"] == "13:45"


@pytest.mark.parametrize("change", ["holder", "sender", "version", "other", "time", "staff"])
def test_partial_authority_is_rechecked_on_the_locked_snapshot(monkeypatch, change):
    desk = StageCalendar(monkeypatch)
    if change == "holder":
        desk.visit["customer"] = "another"
    elif change == "sender":
        desk.visit["sender"] = "another"
    elif change == "version":
        desk.visit["version"] += 1
    elif change == "other":
        desk.cal.future.append(dict(desk.visit, id="other"))
    elif change == "time":
        desk.visit["items"][1]["start"] += 5
    elif change == "staff":
        desk.cal.view["staff"][0]["version"] += 1
    row, _ = desk.turn(message=PARTIAL, repair=answer("Não foi possível."), again=vote("result"))
    assert desk.checked == [("cancel", True)] and not desk.writes
    assert row["evidence"]["agenda_proof"] == {"kind": "expired"}


@pytest.mark.parametrize("review", [RECEIPT, dict(NOTICE, partial_notice=False)])
def test_inaccurate_notice_is_held_without_losing_the_partial_receipt(monkeypatch, review):
    desk = StageCalendar(monkeypatch)
    row, _ = desk.turn(message=PARTIAL, repair=answer(SENT), again=review)
    assert row["status"] == "review" and not row["final"] and not row.get("receipt_reported")
    proof = desk.cal.proof(desk.receipt)
    assert proof == row["evidence"]["agenda_proof"]
    assert proof["removed_stage"]["id"] == "f-23" and not proof["cancelled"]
    assert len(desk.writes) == 1


@pytest.mark.parametrize("reported", [True, False])
@pytest.mark.parametrize("case", ["whole", "omitted", "absence", "notice", "status", "question"])
def test_prior_stage_removal_only_proves_the_partial_effect(monkeypatch, reported, case):
    desk = StageCalendar(monkeypatch)
    result, _ = desk.turn(
        message=PARTIAL, repair=answer("Retirei o pé. A mão segue marcada."), again=NOTICE
    )
    proof = result["evidence"]["agenda_proof"]
    desk.cal.future = desk.cal.view["visits"]
    desk.context.update(
        visits=desk.cal.visits(),
        last_operation=dict(
            {k: v for k, v in proof.items() if k not in {"kind", "saved"}},
            receipt_reported=reported,
        ),
    )
    text = "Cancelei a visita inteira."
    claims = [("operation", "agenda")]
    claim = "cancel"
    if case == "omitted":
        claim = None
    elif case == "absence":
        text, claims, claim = "Não ficou nada marcado.", [("no_booking", "agenda")], None
    elif case == "notice":
        text = "Retirei o pé e mantive a mão."
    elif case == "status":
        text, claims, claim = "A mão está marcada.", [("visit_status", "agenda")], None
    elif case == "question":
        text, claims, claim = "Quer conferir o horário da mão?", [], None
    review = vote("agenda", booking_claim=claim, claims=claims, partial_notice=case == "notice")
    row, calls = run(
        reading(text, agenda=None),
        review,
        tools=desk,
        message="E a mão?",
        history=[],
        timestamps=[],
        repair=answer(text),
        again=review,
    )
    assert "partial_notice" in calls["audit"]["text"]["format"]["schema"]["required"]
    if case in {"notice", "status", "question"}:
        assert row["final"] == text and len(calls) == 2
    else:
        assert row["status"] == "review" and not row["final"]
    assert len(desk.writes) == 1


@pytest.mark.parametrize(
    "change",
    ["veto", "whole", "different", "no_quote", "bad_quote", "only", "duplicate", "other_visit"],
)
def test_disputed_stage_never_authorizes_or_offers_a_whole_visit(monkeypatch, change):
    desk = StageCalendar(monkeypatch)
    other = desk.scope.copy()
    if change == "whole":
        other = order(other["visit"], other["day"])
    elif change == "different":
        other.update(services=["f-82"], service_quotes=["mão"])
    elif change == "veto":
        other = None
    elif change == "no_quote":
        other.pop("service_quotes")
    elif change == "bad_quote":
        other.update(service_quotes=["sobrancelhas"])
    elif change == "only":
        desk.visit["items"].pop()
    elif change == "duplicate":
        desk.visit["items"].append(dict(desk.visit["items"][0], start=850))
    elif change == "other_visit":
        desk.cal.future.append(dict(desk.visit, id="other", items=desk.visit["items"][:1]))
    desk.context["visits"] = desk.cal.visits()
    row, _ = desk.turn(
        message=PARTIAL,
        review=vote("customer", "agenda", cancel_scope=other),
        repair=answer("Pode confirmar qual etapa?"),
        again=vote("customer"),
    )
    assert not desk.writes
    assert row["evidence"]["agenda_proof"]["kind"] == "missing_visit"


@pytest.mark.parametrize("late", [False, True])
def test_copied_composition_never_breaks_a_tie_even_if_both_readers_infer_it(monkeypatch, late):
    desk = Calendar(monkeypatch)
    desk.scope.update(services=["f-23", "f-82"])
    desk.cal.future.append(dict(desk.visit, id="other", items=desk.visit["items"][:1]))
    if not late:
        desk.context["visits"] = desk.cal.visits()
    desk.turn(repair=answer("Pode confirmar qual visita?"), again=vote("customer"))
    assert not desk.writes


@pytest.mark.parametrize("cited_by_both", [False, True])
def test_only_two_direct_service_citations_can_resolve_distinct_visits(monkeypatch, cited_by_both):
    desk = Calendar(monkeypatch)
    desk.scope.update(services=["f-23", "f-82"])
    desk.cal.future.append(dict(desk.visit, id="other", items=desk.visit["items"][:1]))
    desk.context["visits"] = desk.cal.visits()
    cited = dict(desk.scope, service_quotes=["pé", "mão"])
    desk.turn(
        message="Desmarca amanhã a visita inteira de pé e mão.",
        author=cited,
        review=vote("customer", "agenda", cancel_scope=cited if cited_by_both else desk.scope),
        repair=answer(SENT),
        again=RECEIPT,
    )
    assert bool(desk.writes) is cited_by_both


@pytest.mark.parametrize("change", ["ok", "auditor", "owner", "current"])
def test_a_cited_identity_need_not_be_repeated_in_general_references(monkeypatch, change):
    desk = Calendar(monkeypatch)
    desk.message = MESSAGE
    if change == "owner":
        desk.cal.customer["name"] = "Outra Pessoa"
    job = request(
        "cancel",
        visit=desk.scope["visit"],
        services=[],
        consent=None if change == "current" else "customer",
    )
    plan = reading(
        agenda=job, introduction=dict(value="Vera Luz", value_source="h0"), cancel_scope=desk.scope
    )
    row, _ = run(
        plan,
        vote(
            "customer",
            "agenda",
            "identity_reference",
            identity_confirmed=change != "auditor",
            cancel_scope=desk.scope,
        ),
        message=MESSAGE,
        history=[dict(role="user", content="Sou Vera Luz.")],
        timestamps=[(datetime.now(UTC) - timedelta(minutes=5)).strftime(crm52._STAMP)],
        zone="UTC",
        tools=desk,
        repair=answer(SENT),
        again=RECEIPT,
    )
    if change == "ok":
        assert row["receipt_reported"] and len(desk.writes) == 1
    else:
        assert not desk.writes


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")
def test_stage_removal_keeps_confirmed_items_and_only_unlinks_one_lead(fresh, monkeypatch):
    pair = Pair(monkeypatch)
    root = fresh("partial-cancel")
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        d.send(YES, ref)
        (before,) = d.agenda()["visits"]
        pair.calls.clear()
        scope = partial(order(agenda52._ref(before), before["day"]))
        pair.plan = reading(
            agenda=request("cancel", visit=scope["visit"], services=[], consent="customer"),
            cancel_scope=scope,
        )
        pair.override[2] = vote("customer", "agenda", cancel_scope=scope)
        pair.override[4] = NOTICE
        pair.reply = "Retirei o pé. A mão segue marcada às 14h45."
        assert d.send(PARTIAL, ref)[1] == pair.reply
        (after,) = d.agenda()["visits"]
        assert after["items"] == before["items"][1:]
        assert after["start"] == before["items"][1]["start"]
        assert after["version"] == before["version"] + 1
        for key in ("id", "status", "customer", "sender", "day", "end", "note", "origin", "fit"):
            assert after[key] == before[key]
        row, state, _, inbound = trace(d)[-1]
        assert row["receipt_reported"] and state["receipt"]["removed_stage"]["id"] == "f-23"
        replay = agenda52.execute(
            d.store,
            SimpleNamespace(inbound_message_id=inbound),
            SimpleNamespace(body=PARTIAL),
            lambda: True,
            agenda52.Request.model_validate(pair.plan["agenda"]),
            approved=True,
        )
        assert replay == row["evidence"]["agenda_proof"]
        assert count(
            d, "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:cancel_stage'"
        ) == [(1,)]
        assert count(
            d,
            "SELECT body->>'service',body->>'visit' FROM crm_leads WHERE customer=? ORDER BY 1",
            (before["customer"],),
        ) == [("f-23", None), ("f-82", after["id"])]
        assert count(
            d,
            "SELECT body->>'stage',body->>'withdrawn' FROM crm_leads WHERE customer=? "
            "AND body->>'service'='f-23'",
            (before["customer"],),
        ) == [("lost", "true")]
        pair.calls.clear()
        pair.plan = reading("A mão continua às 14h45.", agenda=None)
        pair.override.clear()
        pair.override[2] = vote("agenda", claims=[("visit_status", "agenda")])
        d.send("E a mão?", ref)
        last = pair.calls[0][1]["agenda"]["last_operation"]
        assert last["removed_stage"]["id"] == "f-23"
        assert [s["id"] for s in last["remaining_stages"]] == ["f-82"]
        assert d.agenda()["visits"] == [after]
