"""Tribel control is deliberately separate from customer operations."""

from hashlib import sha256
from typing import Literal

from fastapi import HTTPException, Request
from psycopg.types.json import Jsonb
from pydantic import Field, model_validator

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg.identity import Form, Key

from . import billing, costs, observe
from .contracts import Code, Name, Revision, forbidden, invalid, stale, text
from .policy import MODULES, VERTICALS
from .storage import event


class Offer(Form):
    operation: Key
    code: Code
    name: Name
    revision: Revision | None = None
    modules: list[str] = Field(min_length=1, max_length=len(MODULES))
    enabled: bool = True

    @model_validator(mode="after")
    def compatible(self):
        chosen = set(self.modules)
        if (
            not chosen <= MODULES
            or len(self.modules) != len(chosen)
            or "crm" not in chosen
            or ("intake" in chosen and "tasks" not in chosen)
            or ("projects" in chosen and "intake" not in chosen)
        ):
            raise ValueError("Módulos incompatíveis")
        return self


class Plan(Offer):
    monthly_cents: int = Field(ge=1, le=999_999_999)
    cap_microbrl: int = Field(ge=0, le=100_000_000_000)


class Vertical(Offer):
    guidance: text(1800, 10)
    safeguards: list[Literal["clinical", "legal", "project"]] = Field(max_length=3)


class Acknowledge(Form):
    operation: Key
    id: Key


def catalogue(db, actor, form):
    code = form.code
    plan = isinstance(form, Plan)
    query = (
        "SELECT * FROM plans WHERE code=%s FOR UPDATE"
        if plan
        else "SELECT * FROM verticals WHERE code=%s FOR UPDATE"
    )
    before = db.execute(query, (code,)).fetchone()
    if (before and before["revision"] != form.revision) or (not before and form.revision):
        stale()
    if plan:
        if code in ("sandbox", "piloto-rj"):
            forbidden()
        if (
            before
            and db.execute(
                "SELECT id FROM tenants WHERE plan=%s OR next_plan=%s LIMIT 1", (code, code)
            ).fetchone()
        ):
            raise HTTPException(409, "Crie outro plano para preservar as assinaturas em vigor.")
        rev = db.execute(
            """INSERT INTO plans AS p(code,name,modules,monthly_cents,cap_microbrl,enabled)
             VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(code) DO UPDATE SET
                name=excluded.name,modules=excluded.modules,enabled=excluded.enabled,
                monthly_cents=excluded.monthly_cents,cap_microbrl=excluded.cap_microbrl,
                revision=p.revision+1 RETURNING revision""",
            (
                code,
                form.name,
                sorted(form.modules),
                form.monthly_cents,
                form.cap_microbrl,
                form.enabled,
            ),
        ).fetchone()["revision"]
    else:
        if db.execute(
            """SELECT 1 FROM tenants t JOIN pending_imports i ON i.tenant=t.id
                  WHERE t.vertical=%s LIMIT 1""",
            (code,),
        ).fetchone():
            raise HTTPException(409, "Aguarde a conclusão da conferência desta Agenda.")
        safeguards = set(form.safeguards)
        required = set(before["safeguards"]) if before else set()
        if code in VERTICALS:
            required.update(VERTICALS[code][3])
        if "projects" in form.modules:
            required.add("project")
        if not required <= safeguards:
            invalid("Mantenha as proteções obrigatórias deste segmento.")
        if (
            before
            and (not form.enabled or not set(before["modules"]) <= set(form.modules))
            and db.execute("SELECT id FROM tenants WHERE vertical=%s LIMIT 1", (code,)).fetchone()
        ):
            raise HTTPException(409, "Preserve os módulos de empresas já cadastradas.")
        rev = db.execute(
            """INSERT INTO verticals AS v(code,name,modules,guidance,safeguards,enabled)
             VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(code) DO UPDATE SET
                name=excluded.name,modules=excluded.modules,enabled=excluded.enabled,
                guidance=excluded.guidance,safeguards=excluded.safeguards,
                revision=v.revision+1 RETURNING revision""",
            (
                code,
                form.name,
                sorted(form.modules),
                form.guidance,
                sorted(safeguards),
                form.enabled,
            ),
        ).fetchone()["revision"]
        if before:
            db.execute(
                """UPDATE channels SET state='paused',revision=revision+1,wake_at=NULL
                   WHERE state IN ('active','requested') AND tenant IN
                   (SELECT id FROM tenants WHERE vertical=%s)""",
                (code,),
            )
    event(db, actor, "plan.save" if plan else "vertical.save", target=code, revision=rev)
    return dict(id=code, revision=rev)


def acknowledge(db, actor, form):
    incident = db.execute(
        """UPDATE incidents SET acknowledged_by=%s,acknowledged_at=now()
          WHERE id=%s AND resolved_at IS NULL AND acknowledged_at IS NULL
          RETURNING tenant""",
        (actor, form.id),
    ).fetchone()
    if not incident:
        stale()
    event(db, actor, "incident.ack", tenant=incident["tenant"], target=form.id)
    return {"id": form.id}


def command(directory, token, form, execute):
    with directory.session(token, "tribel") as (db, user):
        actor = user["principal"]
        # Rare, human interventions. Serialize receipts across tabs and admins.
        db.execute("SELECT pg_advisory_xact_lock(722107)")
        digest = sha256(canonical([type(form).__name__, form.model_dump()]).encode()).hexdigest()
        receipt = db.execute(
            """SELECT digest,result FROM platform_receipts
                   WHERE actor=%s AND operation=%s""",
            (actor, form.operation),
        ).fetchone()
        if receipt:
            if receipt["digest"] != digest:
                stale()
            return receipt["result"]
        result = execute(db, actor, form)
        db.execute(
            """INSERT INTO platform_receipts(actor,operation,digest,result)
                       VALUES (%s,%s,%s,%s)""",
            (actor, form.operation, digest, Jsonb(result)),
        )
        return result


def dashboard(directory, token):
    with directory.session(token, "tribel") as (db, user):
        companies = db.execute("""SELECT t.id,t.name,t.state,t.vertical,t.plan,t.revision,
            t.created_at,t.provisioned_at,t.failures,t.next_plan,t.paused_at,t.billing_anchor,
            (SELECT count(*) FROM memberships m WHERE m.tenant=t.id AND m.enabled) AS seats,
            (SELECT coalesce(sum(i.monthly_cents),0) FROM invoices i
               WHERE i.tenant=t.id AND i.paid_at IS NULL
               AND i.due<(now() AT TIME ZONE 'America/Sao_Paulo')::date) AS overdue
            FROM tenants t ORDER BY t.created_at DESC,t.id""").fetchall()
        return dict(
            at=db.execute("SELECT now() AS at").fetchone()["at"],
            companies=companies,
            channels=db.execute("""SELECT tenant,state,requested_at,activated_at,
                  expires_at,last_scan,last_verified FROM channels
                  WHERE state<>'retired' ORDER BY tenant""").fetchall(),
            limit=directory.settings.max_companies,
            finance=billing.summary(db),
            invoices=billing.balances(db),
            plans=db.execute("SELECT * FROM plans ORDER BY monthly_cents NULLS FIRST").fetchall(),
            verticals=db.execute("SELECT * FROM verticals ORDER BY name").fetchall(),
            modules=sorted(MODULES),
            statistics=db.execute("SELECT * FROM statistics ORDER BY tenant").fetchall(),
            incidents=db.execute("""SELECT id,tenant,code,level,first_seen,last_seen,
                occurrences,acknowledged_at,resolved_at FROM incidents
                WHERE resolved_at IS NULL OR id IN (
                  SELECT id FROM incidents WHERE resolved_at IS NOT NULL
                  ORDER BY resolved_at DESC,id DESC LIMIT 200)
                ORDER BY (resolved_at IS NULL) DESC,last_seen DESC,id""").fetchall(),
            health=observe.snapshot(db, directory.store),
            usage=costs.stats(db),
            audit=db.execute("""SELECT seq,at,tenant,event,revision FROM admin_events
                WHERE event NOT LIKE 'login.%' AND event<>'company.open'
                ORDER BY seq DESC LIMIT 100""").fetchall(),
        )


def install(app, directory, token, guide=None):
    @app.get("/api/tribel")
    def panel(req: Request):
        result = dashboard(directory, token(req))
        if guide is not None:
            result["firstAccess"] = guide.stats()
        return result

    @app.post("/api/tribel/plan")
    def plan(req: Request, form: Plan):
        return command(directory, token(req), form, catalogue)

    @app.post("/api/tribel/vertical")
    def vertical(req: Request, form: Vertical):
        return command(directory, token(req), form, catalogue)

    @app.post("/api/tribel/subscription")
    def subscription(req: Request, form: billing.Subscription):
        return command(directory, token(req), form, billing.subscribe)

    @app.post("/api/tribel/invoices")
    def bills(req: Request, form: billing.Ledger):
        with directory.session(token(req), "tribel") as (db, user):
            return billing.page(db, form)

    @app.post("/api/tribel/reconcile")
    def reconcile(req: Request, form: billing.Reconcile):
        return command(directory, token(req), form, billing.reconcile)

    @app.post("/api/tribel/acknowledge")
    def ack(req: Request, form: Acknowledge):
        return command(directory, token(req), form, acknowledge)

    @app.get("/api/subscription")
    def status(req: Request):
        with directory.access(token(req)) as (db, m):
            m.require(owner=True)
            sub = db.execute(
                """SELECT t.state,t.billing_anchor,p.name,p.monthly_cents,
                least(p.cap_microbrl,(SELECT cap FROM origin_imports WHERE tenant=t.id))
                AS cap_microbrl,n.name AS next_plan FROM tenants t JOIN plans p ON p.code=t.plan
                LEFT JOIN plans n ON n.code=t.next_plan WHERE t.id=%s""",
                (m.tenant,),
            ).fetchone()
            return dict(
                subscription=sub,
                invoices=billing.balances(db, m.tenant),
                usage=costs.stats(db, m.tenant),
            )
