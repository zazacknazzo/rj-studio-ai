"""The account directory is the only place where a company can be selected."""

import re
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4

from fastapi import HTTPException

from .auth import issue, principal, throttle
from .contracts import deny, forbidden, invalid, stale
from .policy import MODULES
from .storage import event


@dataclass(frozen=True)
class Membership:
    tenant: str
    actor: str
    email: str
    role: str
    name: str
    vertical: str
    vertical_name: str
    guidance: str
    safeguards: tuple
    modules: frozenset
    entitlements: frozenset
    plan: str
    plan_name: str
    state: str
    revision: int
    cap: int
    policy: str
    preview: bool = False

    def require(self, module=None, *, owner=False, write=False):
        if self.preview and (write or module != "agenda"):
            forbidden()
        if owner and self.role != "owner":
            forbidden()
        if module and module not in self.modules:
            forbidden()
        if self.role == "agenda" and module != "agenda":
            forbidden()


def membership(db, user, key):
    record = db.execute(
        """SELECT t.id,t.name,t.state,t.effective_revision AS revision,t.plan,t.vertical,m.role,
        m.revision AS version,v.name AS vertical_name,p.name AS plan_name,
        least(p.cap_microbrl,(SELECT cap FROM origin_imports WHERE tenant=t.id)) AS cap_microbrl,
        p.modules AS allowed,v.modules,v.guidance,v.safeguards,
        p.revision AS plan_revision,v.revision AS vertical_revision,
        EXISTS(SELECT FROM pending_imports WHERE tenant=t.id) AS preview
        FROM tenants t JOIN memberships m ON t.id=m.tenant
        JOIN verticals v ON v.code=t.vertical JOIN plans p ON p.code=t.plan
        WHERE t.id=%s AND m.principal=%s AND t.state IN ('trial','active')
         AND m.enabled AND v.enabled AND p.enabled FOR SHARE OF t,m,p,v""",
        (key, user["principal"]),
    ).fetchone()
    if not record:
        forbidden()
    if user["scope"] == "company" and user["membership_revision"] != record["version"]:
        deny()
    allowed = MODULES.intersection(record["modules"], record["allowed"])
    entitlements = allowed
    if record["role"] != "agenda" and "crm" not in allowed:
        # An inconsistent offering cannot fall back to unrestricted manager views.
        forbidden()
    if record["role"] == "agenda":
        allowed = allowed.intersection({"agenda"})
        if not allowed:
            forbidden()
    # Older rehearsals never proved that the catalogue fit the model requests.
    policy = (
        f"{record['vertical']}:{record['vertical_revision']}:"
        f"{record['plan']}:{record['plan_revision']}:atendimento-3"
    )
    if record["preview"]:
        if record["state"] != "trial" or "agenda" not in allowed:
            forbidden()
        allowed = entitlements = frozenset({"agenda"})
    member = Membership(
        key,
        user["principal"],
        user["email"],
        record["role"],
        record["name"],
        record["vertical"],
        record["vertical_name"],
        record["guidance"],
        tuple(record["safeguards"]),
        allowed,
        entitlements,
        record["plan"],
        record["plan_name"],
        record["state"],
        record["revision"],
        record["cap_microbrl"] if record["state"] == "active" else 0,
        policy,
        record["preview"],
    )
    return member, record["version"]


class Directory:
    def __init__(self, store, settings):
        self.store = store
        self.settings = settings
        self.binding = store.digest(
            "platform", settings.admin + "\0" + settings.admin_key.get_secret_value()
        )

    @contextmanager
    def session(self, token, scope, *, exchange=False):
        if not token or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            deny()
        digest = self.store.digest("session", token)
        with self.store.control() as db:
            query = """SELECT s.*,p.email FROM sessions s JOIN principals p ON p.id=s.principal
                    WHERE s.digest=%s AND s.expires_at>clock_timestamp() AND p.enabled
                      AND p.verified_at IS NOT NULL """
            query += "FOR UPDATE OF s FOR SHARE OF p" if exchange else "FOR SHARE OF s,p"
            user = db.execute(query, (digest,)).fetchone()
            if not user:
                deny()
            if user["scope"] != scope:
                forbidden()
            if scope == "tribel" and (
                user["email"] != self.settings.admin or user["admin_binding"] != self.binding
            ):
                deny()
            if exchange:
                db.execute("DELETE FROM sessions WHERE digest=%s", (digest,))
            yield db, user

    @contextmanager
    def access(self, token):
        with self.session(token, "company") as (db, user):
            current, _ = membership(db, user, user["tenant"])
            yield db, current

    def logout(self, token):
        with self.store.control() as db:
            db.execute(
                "DELETE FROM sessions WHERE digest=%s", (self.store.digest("session", token),)
            )
        return {"ok": True}

    def home(self, token, device=None):
        with self.session(token, "identity") as (db, user):
            companies = db.execute(
                """SELECT t.id,t.name,t.state,m.role,v.name AS segment,
                    (t.state IN ('trial','active') AND p.enabled AND v.enabled
                    AND (m.role<>'agenda' OR ('agenda'=ANY(p.modules)
                         AND 'agenda'=ANY(v.modules)))) AS available
                FROM memberships m JOIN tenants t ON t.id=m.tenant
                JOIN verticals v ON v.code=t.vertical JOIN plans p ON p.code=t.plan
                WHERE m.principal=%s AND m.enabled ORDER BY t.created_at,t.id""",
                (user["principal"],),
            ).fetchall()
            verticals = (
                db.execute(
                    """SELECT code,name,modules FROM verticals WHERE enabled
                   AND EXISTS(SELECT FROM plans WHERE code='sandbox' AND enabled)
                   AND NOT EXISTS(SELECT FROM pending_imports)
                   AND (SELECT count(*) FROM tenants)<%s
                   AND NOT EXISTS(SELECT FROM tenants WHERE creator=%s AND
                     (state IN ('pending','trial') OR (state='suspended' AND plan='sandbox')))
                   ORDER BY name""",
                    (self.settings.max_companies, user["principal"]),
                ).fetchall()
                if self.settings.registrations and not self.store.draining()
                else []
            )
            return dict(
                email=user["email"],
                companies=companies,
                verticals=verticals,
                platform=(user["email"] == self.settings.admin),
                trusted=self.trusted(db, user, device),
            )

    def signup(self, token, form, *, prepared_id=None):
        if not self.settings.registrations or self.store.draining():
            forbidden()
        with self.session(token, "identity") as (db, user):
            actor = user["principal"]
            db.execute("SELECT pg_advisory_xact_lock(722106)")
            if (
                self.store.draining()
                or db.execute("SELECT 1 FROM pending_imports LIMIT 1").fetchone()
            ):
                forbidden()
            previous = db.execute(
                """SELECT id,name,vertical,state FROM tenants WHERE creator=%s
                       AND onboarding_key=%s""",
                (actor, form.operation),
            ).fetchone()
            if previous:
                if previous["name"] != form.name or previous["vertical"] != form.vertical:
                    stale()
                return {"id": previous["id"], "state": previous["state"]}
            if (
                db.execute(
                    """SELECT FROM tenants WHERE creator=%s
                    AND (state IN ('pending','trial') OR (state='suspended' AND plan='sandbox'))
                    LIMIT 1""",
                    (actor,),
                ).fetchone()
                is not None
            ):
                raise HTTPException(409, "Você já tem uma empresa em preparação ou demonstração.")
            if (
                db.execute("SELECT count(*) n FROM tenants").fetchone()["n"]
                >= self.settings.max_companies
            ):
                raise HTTPException(409, "Novos cadastros em espera. Fale com a Tribel.")
            if (
                db.execute(
                    """SELECT 1 FROM verticals,plans WHERE verticals.code=%s
                    AND verticals.enabled AND plans.code='sandbox' AND plans.enabled
                    FOR SHARE""",
                    (form.vertical,),
                ).fetchone()
                is None
            ):
                invalid("Escolha um segmento disponível.")
            key = prepared_id or uuid4().hex
            db.execute(
                """INSERT INTO tenants(id,name,creator,vertical,plan,state,onboarding_key)
                    VALUES (%s,%s,%s,%s,'sandbox','pending',%s)""",
                (key, form.name, actor, form.vertical, form.operation),
            )
            db.execute(
                """INSERT INTO memberships(tenant,principal,role,enabled)
                      VALUES (%s,%s,'owner',true)""",
                (key, actor),
            )
            event(db, actor, "signup", tenant=key, revision=1)
            return {"id": key, "state": "pending"}

    def select(self, token, form):
        with self.session(token, "identity", exchange=True) as (db, user):
            member, version = membership(db, user, form.company)
            event(db, member.actor, "company.open", tenant=member.tenant, revision=version)
            return issue(
                db,
                self.store,
                member.actor,
                scope="company",
                company=member.tenant,
                version=version,
                deadline=user["expires_at"],
            )

    def leave(self, token):
        with self.session(token, "company", exchange=True) as (db, user):
            membership(db, user, user["tenant"])
            return issue(db, self.store, user["principal"], deadline=user["expires_at"])

    def trusted(self, db, user, device):
        if (
            user["email"] != self.settings.admin
            or not device
            or not re.fullmatch(r"[A-Za-z0-9_-]{43}", device)
        ):
            return False
        return (
            db.execute(
                """SELECT 1 FROM sessions WHERE digest=%s AND principal=%s AND scope='tribel'
                AND admin_binding=%s AND expires_at>clock_timestamp() FOR SHARE""",
                (
                    self.store.digest("admin-device", device),
                    user["principal"],
                    "device:" + self.binding,
                ),
            ).fetchone()
            is not None
        )

    def forget(self, token):
        with self.session(token, "tribel") as (db, user):
            db.execute(
                """DELETE FROM sessions WHERE principal=%s AND scope='tribel'
                       AND admin_binding LIKE 'device:%%'""",
                (user["principal"],),
            )
            event(db, user["principal"], "platform.devices_revoked")
        return {"ok": True}

    def admin(self, token, form, ip, device=None):
        with self.store.control() as db:
            throttle(db, self.store, (("platform:" + ip, 8, 900),))
        with self.session(token, "identity", exchange=True) as (db, user):
            if user["email"] != self.settings.admin:
                forbidden()
            issued = None
            if form.key is None:
                if form.remember or not self.trusted(db, user, device):
                    forbidden()
            else:
                if not secrets.compare_digest(self.settings.admin_key.get_secret_value(), form.key):
                    forbidden()
                if form.remember:
                    # A device proof is never a bearer session. Both its lookup
                    # domain and its binding differ from those of session tokens.
                    issued = secrets.token_urlsafe(32)
                    db.execute(
                        """INSERT INTO sessions(digest,principal,scope,admin_binding,expires_at)
                        VALUES (%s,%s,'tribel',%s,clock_timestamp()+interval '30 days')""",
                        (
                            self.store.digest("admin-device", issued),
                            user["principal"],
                            "device:" + self.binding,
                        ),
                    )
                    event(db, user["principal"], "platform.device_registered")
            event(db, user["principal"], "platform.open")
            return issue(
                db,
                self.store,
                user["principal"],
                scope="tribel",
                admin=self.binding,
                deadline=user["expires_at"],
            ), issued

    def team(self, token):
        with self.access(token) as (db, m):
            m.require(owner=True)
            return db.execute(
                """SELECT p.email,m.role,m.enabled,m.revision
                 FROM memberships m JOIN principals p ON p.id=m.principal
                 WHERE m.tenant=%s ORDER BY p.email""",
                (m.tenant,),
            ).fetchall()

    def grant(self, token, form):
        with self.access(token) as (db, m):
            m.require(owner=True)
            if m.email == form.email or (
                form.role == "agenda" and "agenda" not in m.modules and form.enabled
            ):
                forbidden()
            # A person may already be an owner elsewhere. This changes only one membership.
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,723))", (m.tenant,))
            person = db.execute(
                "SELECT id FROM principals WHERE email=%s", (form.email,)
            ).fetchone()
            if not person:
                person = principal(db, form.email)
            key = person["id"]
            old = db.execute(
                """SELECT * FROM memberships WHERE tenant=%s AND principal=%s
                       FOR UPDATE""",
                (m.tenant, key),
            ).fetchone()
            if old and old["role"] == "owner":
                forbidden()
            if (old and old["revision"] != form.revision) or (
                not old and form.revision is not None
            ):
                stale()
            if not old and not form.enabled:
                invalid()
            if (
                not old
                and db.execute(
                    "SELECT count(*) n FROM memberships WHERE tenant=%s", (m.tenant,)
                ).fetchone()["n"]
                >= 100
            ):
                raise HTTPException(409, "Limite de vínculos atingido. Fale com a Tribel.")
            current = db.execute(
                """INSERT INTO memberships AS m(tenant,principal,role,enabled)
                VALUES (%s,%s,%s,%s) ON CONFLICT (tenant,principal) DO UPDATE SET
                role=excluded.role,enabled=excluded.enabled,revision=m.revision+1
                RETURNING revision,role,enabled""",
                (m.tenant, key, form.role, form.enabled),
            ).fetchone()
            # The version also revokes sessions created concurrently before this update.
            event(
                db,
                m.actor,
                "team." + ("grant." + form.role if form.enabled else "revoke"),
                tenant=m.tenant,
                target=key,
                revision=current["revision"],
            )
            return current
