"""Adapter for one authorized operation. Never retain a company store between requests."""

from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from threading import RLock
from types import SimpleNamespace

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import driver, studio

from . import heritage
from .contracts import forbidden, stale
from .storage import refuse


class Current(studio.Published):
    def read(self, db):
        # Publishing is append-only, including a restoration. Avoid parsing the entire
        # catalogue history on each agenda/CRM request.
        rev, active, draft, at, doc, latest = db.execute("""
              SELECT e.revision,e.active,e.draft,p.at,p.document,(SELECT max(version)
              FROM publications) FROM editorial e JOIN publications p ON p.version=e.active
              WHERE e.singleton=1""").fetchone()
        if active != latest:
            refuse()
        return dict(
            revision=rev,
            active=active,
            draft=studio.Document.model_validate_json(draft).model_dump(),
            versions=[
                dict(
                    version=active,
                    at=at,
                    document=studio.Document.model_validate_json(doc).model_dump(),
                )
            ],
        )


class Desk:
    def __init__(
        self,
        db,
        tenant,
        name,
        managers,
        *,
        modules,
        restrictions,
        calendar_only=None,
        automated=False,
    ):
        if not managers or [tuple(x) for x in db.execute("SELECT manager FROM agenda_control")] != [
            (next(iter(managers)),)
        ]:
            refuse()
        self.db = db
        self.tx = driver.Transaction(db)
        self.tenant_key = tenant
        self.channel = "tenant-" + tenant
        self.team_managers = tuple(managers)
        self.calendar_only_actor = calendar_only
        self.inherited_calendar = bool(
            calendar_only
            and db.execute(
                "SELECT 1 FROM inherited_calendar WHERE actor=%s", (calendar_only,)
            ).fetchone()
        )
        self.enabled_modules = frozenset(modules)
        self.contact_restrictions = restrictions
        self.own_agenda = "agenda" in self.enabled_modules
        self.manual_only = not automated
        self.paused = not automated
        self.invalidated = False
        self.journal = SimpleNamespace(lock=RLock())
        self.profile = Current(self, name, False)

    @contextmanager
    def _connect(self):
        yield self.tx
        if self.tx.aborted:
            raise HTTPException(409, "Operação interrompida. Confira o registro.")

    def audit(self, actor, event, target=None):
        self.db.execute(
            """INSERT INTO company_events(actor,event,object_id) VALUES (%s,%s,%s)""",
            (actor, event, target),
        )

    def invalidate(self):
        self.invalidated = True
        return self.db.execute("""UPDATE company_settings SET revision=revision+1,
            simulation_revision=NULL,simulation_policy=NULL,reviewed_by=NULL,reviewed_at=NULL
            RETURNING revision""").fetchone()[0]


def managers(control, tenant):
    rows = control.execute(
        """SELECT p.email, m.revision,m.role FROM memberships m
        JOIN principals p ON p.id=m.principal
        WHERE m.tenant=%s AND m.enabled AND p.enabled AND p.verified_at IS NOT NULL
        AND m.role IN ('owner','manager') ORDER BY (role='owner') DESC, p.email
        FOR SHARE OF m,p""",
        (tenant,),
    ).fetchall()
    if not rows or rows[0]["role"] != "owner":
        forbidden()
    return {r["email"]: r["revision"] for r in rows}


@dataclass(frozen=True)
class View:
    company: object
    desk: Desk
    member: dict

    @property
    def db(self):
        return self.desk.db

    def record(self, action, target=None):
        self.desk.audit(self.company.actor, action, target)

    def once(self, action, form, apply):
        digest = sha256(canonical([action, form.model_dump(mode="json")]).encode()).hexdigest()
        row = self.db.execute(
            """SELECT digest,result FROM operation_receipts
                WHERE actor=%s AND operation=%s""",
            (self.company.actor, form.operation),
        ).fetchone()
        if row:
            if row[0] != digest:
                stale()
            return row[1]
        result = apply()
        self.record(action, result.get("id"))
        self.db.execute(
            """INSERT INTO operation_receipts(actor,operation,digest,result)
                    VALUES (%s,%s,%s,%s)""",
            (self.company.actor, form.operation, digest, Jsonb(result)),
        )
        return result


@contextmanager
def open_view(directory, token, module=None, *, write=False, owner=False):
    # Hold the authority snapshot until the separate operational transaction commits.
    # All mutations and their receipts live in the same database.
    with directory.access(token) as (control, m):
        m.require(module, owner=owner, write=write)
        team = managers(control, m.tenant)
        if (m.email in team) != (m.role != "agenda"):
            forbidden()
        with directory.store.company(m.tenant, write=write) as db:
            desk = Desk(
                db,
                m.tenant,
                m.name,
                team,
                calendar_only=m.email if m.role == "agenda" else None,
                modules=m.entitlements,
                restrictions=heritage.contact_restrictions(directory.store, m.tenant),
            )
            member = dict(
                company=m.tenant,
                email=m.email,
                role="operator",
                operators=list(team),
                manager_versions=team,
            )
            yield View(m, desk, member)
        if m.preview and m.role == "owner":
            control.execute(
                """INSERT INTO admin_events(actor,event,tenant)
                 SELECT %s,'migration.viewed',%s WHERE NOT EXISTS(
                    SELECT FROM admin_events WHERE tenant=%s AND actor=%s
                    AND event='migration.viewed')""",
                (m.actor, m.tenant, m.tenant, m.actor),
            )
        if desk.invalidated:
            # Already committed in the company DB. Even a crash before this
            # second write cannot pass the eligibility check on the new edition.
            control.execute(
                """UPDATE channels SET state='paused',revision=revision+1,
                           wake_at=NULL WHERE tenant=%s AND state IN ('requested','active')""",
                (m.tenant,),
            )
