"""Fixed subscriptions in cents, no debits. An overdue invoice is not a paid one."""

from calendar import monthrange
from datetime import date
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field, model_validator

from rj_studio_ai.livia_pg.identity import Form, Key

from .contracts import Code, Revision, forbidden, invalid, stale
from .storage import event


class Subscription(Form):
    operation: Key
    company: Key
    revision: Revision
    action: Literal["activate", "suspend", "resume", "plan", "cancel_change"]
    plan: Code | None = None
    plan_revision: Revision | None = None

    @model_validator(mode="after")
    def require_terms(self):
        choosing = self.action in ("activate", "plan")
        if (self.plan is not None) != choosing or (self.plan_revision is not None) != choosing:
            raise ValueError("Confirme o plano e sua versão.")
        return self


class Reconcile(Form):
    operation: Key
    invoice: Key
    revision: Revision
    cents: int = Field(ge=1, le=999_999_999)
    paid: bool


def today(db):
    return db.execute("SELECT (now() AT TIME ZONE 'America/Sao_Paulo')::date AS day").fetchone()[
        "day"
    ]


def anniversary(anchor, months):
    year, month = divmod(anchor.year * 12 + anchor.month - 1 + months, 12)
    return date(year, month + 1, min(anchor.day, monthrange(year, month + 1)[1]))


def next_cycle(anchor, last):
    offset = (last.year - anchor.year) * 12 + last.month - anchor.month
    return anniversary(anchor, offset + 1)


def sale(db, plan, revision=None):
    if not plan or plan == "sandbox":
        invalid("Escolha um plano comercial.")
    row = db.execute(
        """SELECT code,monthly_cents,revision FROM plans WHERE code=%s AND enabled
                 AND monthly_cents IS NOT NULL FOR SHARE""",
        (plan,),
    ).fetchone()
    if not row:
        invalid("Este plano não está disponível.")
    if revision is not None and row["revision"] != revision:
        stale()
    return row


def issue(db, tenant, plan, day):
    key = uuid4().hex
    db.execute(
        """INSERT INTO invoices(id,tenant,plan,due,monthly_cents)
                   VALUES (%s,%s,%s,%s,%s)""",
        (key, tenant, plan["code"], day, plan["monthly_cents"]),
    )
    event(db, "billing", "invoice.created", tenant=tenant, target=key, revision=1)
    return key


def persist(db, actor, row, action):
    row["revision"] += 1
    key = row["id"]
    if action not in ("plan", "cancel_change"):
        row["effective_revision"] = row["revision"]
        db.execute(
            """UPDATE channels SET state='paused',revision=revision+1,wake_at=NULL
             WHERE tenant=%s AND state IN ('requested','active')""",
            (key,),
        )
    db.execute(
        """UPDATE tenants SET effective_revision=%(effective_revision)s,
          state=%(state)s,plan=%(plan)s,revision=%(revision)s,
          billing_anchor=%(billing_anchor)s,next_plan=%(next_plan)s,
          paused_at=CASE WHEN %(state)s='suspended' THEN now() ELSE NULL END
          WHERE id=%(id)s""",
        row,
    )
    db.execute(
        """INSERT INTO commercial_history(actor,tenant,state,plan,revision,next_plan,action)
            VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (actor, key, row["state"], row["plan"], row["revision"], row["next_plan"], action),
    )
    event(
        db,
        actor,
        "subscription." + action,
        tenant=key,
        target=row["plan"],
        revision=row["revision"],
    )
    return dict(id=key, state=row["state"], revision=row["revision"])


def latest(db, key):
    return db.execute("SELECT max(due) last FROM invoices WHERE tenant=%s", (key,)).fetchone()[
        "last"
    ]


def renew(db, row, day):
    if row["plan"] == "piloto-rj":
        return 0
    anchor = row["billing_anchor"]
    last = latest(db, row["id"])
    if not anchor or not last:
        raise HTTPException(409, "Concilie o histórico da assinatura.")
    count = 0
    while (due := next_cycle(anchor, last)) <= day:
        if row["next_plan"]:
            row["plan"], row["next_plan"] = row["next_plan"], None
            persist(db, "billing", row, "changed")
        issue(db, row["id"], sale(db, row["plan"]), due)
        last = due
        count += 1
    return count


def roll(store):
    with store.control() as db:
        day = today(db)
        rows = db.execute("""SELECT * FROM tenants WHERE state='active' ORDER BY id
                     FOR UPDATE SKIP LOCKED""").fetchall()
        return sum(renew(db, row, day) for row in rows)


def subscribe(db, actor, form):
    row = db.execute("SELECT * FROM tenants WHERE id=%s FOR UPDATE", (form.company,)).fetchone()
    if not row or row["revision"] != form.revision or not row["provisioned_at"]:
        stale()
    if db.execute(
        "SELECT 1 FROM pending_imports WHERE tenant=%s",
        (form.company,),
    ).fetchone():
        forbidden()
    day = today(db)
    if row["state"] == "active":
        renew(db, row, day)
        # The expected revision was checked under the tenant lock. Keep both
        # financial entries and the requested administrative action atomic.
    if form.action == "suspend" and row["state"] in ("active", "trial"):
        row["state"] = "suspended"
        # A resume must not resurrect any token or channel approval.
        db.execute("UPDATE memberships SET revision=revision+1 WHERE tenant=%s", (form.company,))
    elif form.action == "resume" and row["state"] == "suspended":
        row["state"] = "trial" if row["plan"] == "sandbox" else "active"
        if row["state"] == "active" and row["plan"] != "piloto-rj":
            last = latest(db, row["id"])
            if not last or not row["billing_anchor"]:
                stale()
            if next_cycle(row["billing_anchor"], last) <= day:
                row["billing_anchor"] = day
                row["plan"] = row["next_plan"] or row["plan"]
                row["next_plan"] = None
                issue(db, row["id"], sale(db, row["plan"]), day)
    elif form.action == "activate" and row["state"] == "trial":
        plan = sale(db, form.plan, form.plan_revision)
        row.update(state="active", billing_anchor=day, plan=plan["code"])
        issue(db, row["id"], plan, day)
    elif form.action == "plan" and row["state"] == "active":
        if row["plan"] == "piloto-rj":
            forbidden()
        if form.plan in (row["plan"], row["next_plan"]):
            invalid("Escolha outro plano para o próximo ciclo.")
        row["next_plan"] = sale(db, form.plan, form.plan_revision)["code"]
    elif form.action == "cancel_change" and row["state"] == "active" and row["next_plan"]:
        row["next_plan"] = None
    else:
        forbidden()
    return persist(db, actor, row, form.action)


def reconcile(db, actor, form):
    row = db.execute("SELECT * FROM invoices WHERE id=%s FOR UPDATE", (form.invoice,)).fetchone()
    if (
        not row
        or row["revision"] != form.revision
        or row["monthly_cents"] != form.cents
        or bool(row["paid_at"]) == form.paid
    ):
        stale()
    revision = row["revision"] + 1
    db.execute(
        """UPDATE invoices SET revision=%s,paid_at=CASE WHEN %s THEN now() ELSE NULL END
                   WHERE id=%s""",
        (revision, form.paid, row["id"]),
    )
    db.execute(
        "INSERT INTO reconciliations(invoice,revision,paid,actor) VALUES (%s,%s,%s,%s)",
        (row["id"], revision, form.paid, actor),
    )
    event(
        db,
        actor,
        "invoice.reconciled" if form.paid else "invoice.reopened",
        tenant=row["tenant"],
        target=row["id"],
        revision=revision,
    )
    return dict(id=row["id"], revision=revision, paid=form.paid)


class Ledger(Form):
    company: Key | None = None
    after: Key | None = None
    unpaid: bool = False


def page(db, form):
    cursor = None
    if form.after:
        cursor = db.execute(
            """SELECT due FROM invoices WHERE id=%s AND
                     (%s::text IS NULL OR tenant=%s)""",
            (form.after, form.company, form.company),
        ).fetchone()
        if not cursor:
            stale()
    invoices = db.execute(
        """SELECT id,tenant,plan,due,monthly_cents,revision,paid_at,
        CASE WHEN paid_at IS NOT NULL THEN 'paid'
             WHEN due<(now() AT TIME ZONE 'America/Sao_Paulo')::date THEN 'overdue'
             ELSE 'open' END AS status FROM invoices
        WHERE (%s::text IS NULL OR tenant=%s) AND (NOT %s OR paid_at IS NULL)
        AND (%s::text IS NULL OR (due,id)<(%s::date,%s))
        ORDER BY due DESC,id DESC LIMIT 101""",
        (
            form.company,
            form.company,
            form.unpaid,
            form.after,
            (cursor or {}).get("due"),
            form.after,
        ),
    ).fetchall()
    return dict(invoices=invoices[:100], after=invoices[99]["id"] if len(invoices) > 100 else None)


def balances(db, tenant=None):
    return db.execute(
        """SELECT id,tenant,plan,due,monthly_cents,revision,paid_at,
        CASE WHEN paid_at IS NOT NULL THEN 'paid'
             WHEN due<(now() AT TIME ZONE 'America/Sao_Paulo')::date THEN 'overdue'
             ELSE 'open' END AS status FROM invoices
        WHERE (%s::text IS NULL OR tenant=%s)
        ORDER BY (paid_at IS NULL) DESC,due DESC,id LIMIT 500""",
        (tenant, tenant),
    ).fetchall()


def summary(db):
    return db.execute("""SELECT
        (SELECT coalesce(sum(p.monthly_cents),0) FROM tenants t JOIN plans p ON p.code=t.plan
          WHERE t.state='active') AS monthly_recurring,
        coalesce(sum(monthly_cents) FILTER(WHERE paid_at IS NULL),0) AS outstanding,
        coalesce(sum(monthly_cents) FILTER(WHERE paid_at IS NULL
          AND due < (now() AT TIME ZONE 'America/Sao_Paulo')::date),0) AS overdue,
        coalesce(sum(monthly_cents) FILTER(WHERE
            date_trunc('month',paid_at AT TIME ZONE 'America/Sao_Paulo')=
            date_trunc('month',now() AT TIME ZONE 'America/Sao_Paulo')),0) AS receipts_this_month
        FROM invoices""").fetchone()
