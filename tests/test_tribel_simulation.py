"""Fictional businesses using the real Agenda and traceable project intake tools."""

from datetime import date, timedelta
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_lab import check_business, isolated, profile, staff, visit, web_fixture  # noqa: F401

from rj_studio_ai.tribel import assistant, inbox
from rj_studio_ai.tribel.desk import open_view

pytestmark = isolated


@pytest.mark.parametrize(
    "vertical,expected",
    [("beleza", "book"), ("clinica", "book"), ("escritorio", "book"), ("agencia", "brief")],
)
def test_rehearsal_rolls_back_every_mutation(web, vertical, expected):
    key, owner = web.signup(vertical=vertical)
    web.request("simulation", owner, dict(revision=1, operation=uuid4().hex), 409)
    profile(web, owner, name="Flora")
    if vertical != "agencia":
        staff(web, owner)
    proof = check_business(web, owner)
    assert proof["assistant"] == "Flora"
    assert proof["outcome"] == expected
    assert proof["steps"][-1]["route"] == "handoff" and not proof["steps"][-1]["body"]
    assert len(proof["steps"]) == 3
    with web.store.company(key) as db:
        for table in (
            "crm_contacts",
            "conversations",
            "whatsapp_threads",
            "care_tasks",
            "cases",
            "case_proposals",
            "whatsapp_jobs",
        ):
            assert not db.execute("SELECT 1 FROM " + table).fetchone()
        assert not db.execute("SELECT 1 FROM agenda_records WHERE kind!='staff'").fetchone()
        assert db.execute(
            "SELECT count(*) FROM rehearsals WHERE approved_at IS NOT NULL"
        ).fetchone() == (1,)
    assert web.request("channel", owner)["state"] == "empty"
    profile(web, owner, name="Lua")
    assert not web.request("business", owner)["simulated"]
    web.request(
        "simulation/approve",
        owner,
        dict(
            id=proof["id"],
            fingerprint=proof["fingerprint"],
            operation=uuid4().hex,
            revision=proof["revision"],
            reviewed=True,
        ),
        409,
    )


def test_proof_cannot_cross_company_autoapprove_or_skip_booking(web):
    _, owner = web.signup()
    profile(web, owner)
    staff(web, owner)
    _, other = web.signup("another@loja.test", "Outra")
    profile(web, other)
    staff(web, other)
    info = check_business(web, owner, "information")
    assert not info["canReview"]
    cmd = dict(
        id=info["id"],
        fingerprint=info["fingerprint"],
        operation=uuid4().hex,
        revision=info["revision"],
        reviewed=True,
    )
    web.request("simulation/approve", owner, cmd, 409)
    form = dict(operation=uuid4().hex, revision=info["revision"])
    proof = web.request("simulation", owner, form)
    assert web.request("simulation", owner, form) == proof
    cmd.update(id=proof["id"], fingerprint=proof["fingerprint"])
    web.request("simulation/approve", other, cmd, 409)
    web.request("simulation/approve", owner, cmd | dict(reviewed=False), 422)
    web.request("simulation/approve", owner, cmd | dict(fingerprint="wrong"), 409)
    assert not web.request("business", owner)["simulated"]
    web.request("simulation/approve", owner, cmd)
    staff(web, owner, name="Outra")
    assert not web.request("business", owner)["simulated"]


@pytest.mark.parametrize("autonomy,mode", [("answer", "handoff"), ("draft", "draft")])
def test_restricted_autonomy_never_creates_an_offer_to_confirm(web, autonomy, mode):
    _, user = web.signup()
    profile(web, user, autonomy=autonomy)
    staff(web, user)
    data = check_business(web, user)
    assert data["outcome"] == mode and len(data["steps"]) == 2


def scene(web, user):
    from rj_studio_ai.tribel.directory import Directory

    return open_view(Directory(web.store, web.settings), user, write=True)


def turn(v, web):
    return inbox.locate(
        web.store,
        v.db,
        dict(id="a" * 32, tenant=v.company.tenant),
        "+15550004000",
        assistant.cases.local(v),
    )


def choice(form, **changes):
    return assistant.Choice(
        **(
            dict(
                action="book",
                risk="routine",
                name="Sol Exemplo",
                day=form["day"],
                items=[
                    {k: x for k, x in item.items() if k != "staffVersion"} for item in form["items"]
                ],
            )
            | changes
        )
    )


def test_new_booking_suppresses_ambiguous_acceptance_and_rollback_on_conflict(web):
    _, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    f = visit(user, web, pro)
    with scene(web, user) as view:
        t = turn(view, web)
        s = assistant.automated(view)
        plan = assistant.plan(s, t, choice(f), "1")
        assert "R$ 120,00" in plan.body
        assert not view.db.execute("SELECT 1 FROM agenda_records WHERE kind='customers'").fetchone()
        t["pending"] = plan.proposal
        for words in (["Sim", "mas amanhã não"], ["Sim, mas só à tarde"], ["Confirmado por mim"]):
            assert not assistant.accept(s, t, "1", words).effect
        assert not assistant.accept(s, t, "outro", ["Sim"]).effect
        assert not assistant.accept(s, t, "1", ["Não"]).effect
    web.request("agenda", user, f)
    with scene(web, user) as view:
        result = assistant.accept(assistant.automated(view), t, "1", ["Sim"])
        assert result.reason == "changed" and not result.effect
    data = web.request("agenda", user)
    assert len(data["visits"]) == len(data["customers"]) == 1


def test_confirm_move_cancel_only_this_contacts_future_visit(web):
    _, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    form = visit(user, web, pro)
    with scene(web, user) as view:
        t = turn(view, web)
        s = assistant.automated(view)
        plan = assistant.plan(s, t, choice(form), "one")
        t["pending"] = plan.proposal
        saved = assistant.accept(s, t, "one", ["Sim, pode!"])
        assert not assistant.accept(s, t, "one", ["Sim"]).effect
        key = saved.effect["id"]
        newday = (date.fromisoformat(form["day"]) + timedelta(days=1)).isoformat()
        move = choice(form, day=newday, action="move", visit=key)
        t["pending"] = assistant.plan(s, t, move, "one").proposal
        assert assistant.accept(s, t, "one", ["Pode confirmar"]).effect["id"] == key
        cancel = assistant.Choice(action="cancel", visit=key, risk="routine")
        other = inbox.locate(
            web.store,
            view.db,
            dict(id=t["channel"], tenant=view.company.tenant),
            "+15550004001",
            assistant.cases.local(view),
        )
        assert assistant.plan(s, other, cancel, "one").route == "handoff"
        assert view.db.execute(
            "SELECT count(*) FROM agenda_records WHERE kind='visits'"
        ).fetchone() == (1,)
        t["pending"] = assistant.plan(s, t, cancel, "one").proposal
        assert not assistant.accept(s, t, "one", ["sim"]).effect
        assert assistant.accept(s, t, "one", ["Confirmo cancelamento"]).effect["id"] == key
    rows = web.request("agenda", user)["visits"]
    assert len(rows) == 1 and rows[0]["status"] == "cancelled" and rows[0]["day"] == newday


def test_multi_service_and_quote_changed_does_not_create_partial_customer(web):
    _, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    form = visit(user, web, pro)
    form["items"].append(dict(staff=pro, service="ret", start=600))
    with scene(web, user) as view:
        t = turn(view, web)
        plan = assistant.plan(assistant.automated(view), t, choice(form), "one")
        assert "Retorno" in plan.body and "Avaliação" in plan.body
        t["pending"] = plan.proposal
    profile(web, user, price=9999)
    with scene(web, user) as view:
        actor = assistant.automated(view)
        assert not assistant.accept(actor, t, "one", ["Sim"]).effect
        assert not view.db.execute("SELECT 1 FROM agenda_records WHERE kind='customers'").fetchone()
        new = assistant.plan(actor, t, choice(form), "one")
        assert "99,99" in new.body
        t["pending"] = new.proposal
        assert assistant.accept(actor, t, "one", ["confirmo"]).effect
    result = web.request("agenda", user)
    assert len(result["customers"]) == len(result["visits"]) == 1
    assert len(result["visits"][0]["items"]) == 2


@pytest.mark.parametrize("vertical", ["clinica", "escritorio", "agencia"])
def test_explicit_human_cases_are_protected_even_for_free_prose(web, vertical):
    _, user = web.signup(vertical=vertical)
    profile(web, user)
    with scene(web, user) as view:
        t = turn(view, web)
        actor = assistant.automated(view)
        c = assistant.Choice(action="say", risk="routine", speech="Texto não conferido.")
        assert assistant.plan(actor, t, c, "x").route == "draft"
        for risk in ["medical", "legal", "exception", "uncertain", "dispute", "human"]:
            r = assistant.plan(actor, t, c.model_copy(update=dict(risk=risk)), "x")
            assert r.route == "handoff" and not r.body
        c = assistant.Choice(action="fact", risk="routine", topic="hours")
        assert assistant.plan(actor, t, c, "x").body == "Diariamente das 9h às 18h."
        c = assistant.Choice(action="fact", risk="routine", topic="ausente")
        assert assistant.plan(actor, t, c, "x").route == "handoff"


def test_brief_is_only_a_pending_request_and_its_owner_controls_changes(web):
    _, user = web.signup(vertical="agencia")
    profile(web, user)
    with scene(web, user) as view:
        t = turn(view, web)
        actor = assistant.automated(view)
        proposal = assistant.Choice(
            action="brief",
            risk="routine",
            name="Helena Exemplo",
            title="Projeto A",
            fields=dict(objective="Campanha", brand="A"),
        )
        t["pending"] = assistant.plan(actor, t, proposal, "x").proposal
        assert not view.db.execute("SELECT FROM cases").fetchone()
        r = assistant.accept(actor, t, "x", ["sim"])
        assert r.effect["kind"] == "brief" and "aprovação" in r.body
        identity = r.effect["id"]
        approved = view.db.execute("SELECT approved FROM cases").fetchone()
        assert approved == (None,)
        other = inbox.locate(
            web.store,
            view.db,
            dict(id=t["channel"], tenant=view.company.tenant),
            "+15550004001",
            assistant.cases.local(view),
        )
        update = proposal.model_copy(update=dict(project=identity, title=None))
        assert assistant.plan(actor, other, update, "x").route == "handoff"
    assert web.request("tasks", user)["count"] == 1


def test_all_offered_days_are_bookable_within_the_assistant_horizon(web):
    _, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    form = visit(user, web, pro, at=1020)
    with scene(web, user) as view:
        t = turn(view, web)
        s = assistant.automated(view)
        now = assistant.cases.local(s).date()
        end = (now + timedelta(days=366)).isoformat()
        later = (now + timedelta(days=367)).isoformat()
        at_limit = choice(form, day=end)
        search = choice(form, day=end, action="slots")
        response = assistant.plan(s, t, search, "one")
        assert assistant.spoken_day(end) in response.body
        assert assistant.spoken_day(later) not in response.body
        t["pending"] = assistant.plan(s, t, at_limit, "one").proposal
        assert t["pending"]
        own = assistant.accept(s, t, "one", ["Sim"]).effect["id"]
        assert assistant.plan(s, t, choice(form, day=later), "one").route == "handoff"
        assert (
            assistant.plan(s, t, choice(form, day=later, action="move", visit=own), "one").route
            == "handoff"
        )
        other = inbox.locate(
            web.store,
            view.db,
            dict(id=t["channel"], tenant=view.company.tenant),
            "+15550004001",
            assistant.cases.local(view),
        )
        other["pending"] = assistant.plan(s, other, choice(form), "one").proposal
        other_id = assistant.accept(s, other, "one", ["Sim"]).effect["id"]
        for ask in (search, at_limit, choice(form, day=end, action="move", visit=other_id)):
            none_left = assistant.plan(s, other, ask, "one")
            assert none_left.route == "send" and not none_left.proposal
            assert "Não encontrei vaga" in none_left.body
            assert assistant.spoken_day(later) not in none_left.body
