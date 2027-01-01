"""Synthetic, manually reconciled subscriptions. No provider and no prices by default."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_lab import isolated, live_plan, offer, subscribe, web_fixture  # noqa: F401

from rj_studio_ai.tribel import billing

pytestmark = isolated


def test_plans_payment_receipts_and_resume(web):
    tenant, user = web.signup()
    admin = web.admin()
    assert web.request("tribel", admin)["finance"]["monthly_recurring"] == 0
    web.request("tribel", user, status=403)
    assert web.request("subscription", user)["subscription"]["monthly_cents"] is None
    web.request("subscription", admin, status=403)
    form = offer()
    web.request("tribel/plan", user, form, 403)
    web.request("tribel/plan", admin, form | dict(cap_microbrl=-1), 422)
    web.request("tribel/plan", admin, form | dict(modules=["agenda"]), 422)
    web.request("tribel/plan", admin, form)
    repeat = dict(
        operation=uuid4().hex,
        action="activate",
        plan="essencial",
        plan_revision=1,
        revision=2,
        company=tenant,
    )
    with ThreadPoolExecutor(2) as pool:
        first, second = list(
            pool.map(lambda _: web.request("tribel/subscription", admin, repeat), range(2))
        )
    assert first == second
    web.request("tribel/plan", admin, offer(revision=1), 409)
    panel = web.request("tribel", admin)
    assert panel["finance"] == dict(
        monthly_recurring=12345, outstanding=12345, overdue=0, receipts_this_month=0
    )
    assert len(panel["invoices"]) == 1
    assert not any(
        x in str(panel) for x in ["@solar.test", "@tribel.test", "google_sub", "customer"]
    )
    invoice = panel["invoices"][0]
    settle = dict(operation=uuid4().hex, invoice=invoice["id"], revision=1, paid=True, cents=12345)
    web.request("tribel/reconcile", admin, settle | dict(cents=0), 422)
    web.request("tribel/reconcile", admin, settle | dict(cents=1), 409)
    for _ in range(2):
        web.request("tribel/reconcile", admin, settle)
    assert web.request("subscription", user)["invoices"][0]["status"] == "paid"
    assert web.request("tribel", admin)["finance"]["receipts_this_month"] == 12345
    web.request("tribel/reconcile", admin, settle | dict(operation=uuid4().hex), 409)
    web.request("tribel/reconcile", admin, settle | dict(revision=2, paid=False), 409)
    web.request(
        "tribel/reconcile", admin, settle | dict(revision=2, paid=False, operation=uuid4().hex)
    )
    subscribe(web, admin, tenant, 3, "suspend")
    web.request("context", user, status=403)
    assert web.request("tribel", admin)["finance"]["monthly_recurring"] == 0
    subscribe(web, admin, tenant, 4, "resume")
    web.request("context", user, status=401)
    assert len(web.request("tribel", admin)["invoices"]) == 1
    with web.store.control() as db:
        assert db.execute("SELECT count(*) n FROM reconciliations").fetchone()["n"] == 2


def test_anniversary_rollover_and_no_charges_while_suspended(web, monkeypatch):
    now = date(2026, 1, 31)
    monkeypatch.setattr(billing, "today", lambda _: now)
    admin, tenant, user = live_plan(web)
    web.request("tribel/plan", admin, offer("novo", monthly_cents=9999))
    subscribe(web, admin, tenant, 3, "plan", plan="novo")
    assert web.request("subscription", user)["subscription"]["monthly_cents"] == 12345
    assert billing.roll(web.store) == 0
    now = date(2026, 3, 31)
    assert billing.roll(web.store) == 2
    assert billing.roll(web.store) == 0
    invoices = web.request("tribel", admin)["invoices"]
    assert [(i["due"], i["monthly_cents"]) for i in invoices] == [
        ("2026-03-31", 9999),
        ("2026-02-28", 9999),
        ("2026-01-31", 12345),
    ]
    subscribe(web, admin, tenant, 5, "suspend")
    now = date(2026, 9, 8)
    assert billing.roll(web.store) == 0
    subscribe(web, admin, tenant, 6, "resume")
    result = web.request("tribel", admin)
    assert len(result["invoices"]) == 4 and result["invoices"][0]["due"] == "2026-09-08"
    assert result["finance"]["overdue"] == 42342
    assert billing.next_cycle(date(2028, 1, 31), date(2028, 1, 31)) == date(2028, 2, 29)


def test_verticals_guardrails_and_no_customer_details(web):
    admin = web.admin()
    v = dict(
        operation=uuid4().hex,
        modules=["crm", "tasks", "intake", "projects"],
        guidance="Somente triagem inicial",
        code="estudio",
        name="Novo Estúdio",
        safeguards=[],
    )
    web.request("tribel/vertical", admin, v, 422)
    v["safeguards"] = ["project"]
    web.request("tribel/vertical", admin, v)
    data = web.request("tribel", admin)
    old = next(x for x in data["verticals"] if x["code"] == "escritorio")
    web.request("tribel/vertical", admin, old | dict(operation=uuid4().hex, safeguards=[]), 422)
    tenant, user = web.signup(vertical="estudio")
    web.request(
        "tribel/vertical", admin, v | dict(operation=uuid4().hex, enabled=False, revision=1), 409
    )
    assert web.request("context", user)["modules"] == sorted(v["modules"])
    web.request(
        "contacts",
        user,
        dict(
            op="customer",
            key=uuid4().hex,
            name="Privado",
            phone="11000000000",
            preferences="Preferência interna",
        ),
    )
    web.request("crm", admin, status=403)
    assert tenant in str(web.request("tribel", admin))
    assert "Privado" not in str(web.request("tribel", admin))


def test_effective_grant_survives_schedule_and_cancel_and_boundary_suspension(web, monkeypatch):
    from rj_studio_ai.tribel.ingress import context

    now = date(2026, 12, 1)
    monkeypatch.setattr(billing, "today", lambda _: now)
    admin, key, _ = live_plan(web)
    web.request("tribel/plan", admin, offer("ouro"))
    subscribe(web, admin, key, 3, "plan", plan="ouro")
    with web.store.control() as db:
        assert context(db, key).revision == 3
        history = db.execute("SELECT * FROM commercial_history WHERE revision=4").fetchone()
        assert history["next_plan"] == "ouro" and history["action"] == "plan"
    subscribe(web, admin, key, 4, "cancel_change")
    with web.store.control() as db:
        assert context(db, key).revision == 3
    subscribe(web, admin, key, 5, "plan", plan="ouro")
    now = date(2027, 1, 1)
    subscribe(web, admin, key, 6, "suspend")
    panel = web.request("tribel", admin)
    assert len(panel["invoices"]) == 2 and panel["invoices"][0]["plan"] == "ouro"
    assert panel["companies"][0]["state"] == "suspended"
    assert panel["companies"][0]["revision"] == 8
    assert not billing.roll(web.store)


def test_demo_suspension_preserves_uniqueness(web):
    from rj_studio_ai.tribel import provision

    user = web.login("dona@solar.test")
    tenant = web.request(
        "account/signup", user, dict(name="Inicial", vertical="beleza", operation=uuid4().hex)
    )["id"]
    assert provision.provision_one(web.store)
    admin = web.admin()
    subscribe(web, admin, tenant, 2, "suspend")
    assert not web.request("account", user)["verticals"]
    web.request(
        "account/signup", user, dict(name="Dupla", vertical="beleza", operation=uuid4().hex), 409
    )
    subscribe(web, admin, tenant, 3, "resume")
    assert len(web.request("tribel", admin)["companies"]) == 1


def test_history_cursor_has_no_500_invoice_ceiling(web):
    admin, key, member = live_plan(web)
    web.request("tribel/invoices", member, {}, 403)
    with web.store.control() as db:
        db.execute(
            """INSERT INTO invoices(id,tenant,plan,due,monthly_cents)
          SELECT replace(gen_random_uuid()::text,'-',''),%s,'essencial',current_date-i-3,12345
             FROM generate_series(1,501) i""",
            (key,),
        )
    seen = set()
    cursor = None
    for n in range(6):
        data = web.request("tribel/invoices", admin, dict(after=cursor, unpaid=True))
        cursor = data["after"]
        assert bool(cursor) == (n < 5)
        seen.update(i["id"] for i in data["invoices"])
    assert len(seen) == 502


@pytest.mark.parametrize("action", ["activate", "plan"])
def test_contracted_conditions_have_to_match_displayed_revision(web, action):
    key, _ = web.signup()
    token = web.admin()
    call = web.request
    if action == "plan":
        call("tribel/plan", token, offer())
        subscribe(web, token, key)
    call("tribel/plan", token, offer("beta"))
    state = call("tribel", token)
    form = dict(
        operation=uuid4().hex,
        action=action,
        company=key,
        revision=state["companies"][0]["revision"],
        plan="beta",
    )
    call("tribel/plan", token, offer("beta", monthly_cents=89900, revision=1))
    call("tribel/subscription", token, form | dict(plan_revision=1), 409)
    call("tribel/subscription", token, form, 422)
    after = call("tribel", token)
    assert state["companies"] == after["companies"] and state["invoices"] == after["invoices"]
    call("tribel/subscription", token, form | dict(plan_revision=2))
