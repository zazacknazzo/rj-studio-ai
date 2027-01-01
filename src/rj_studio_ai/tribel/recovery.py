"""An independent, evidence-based review can retire a fence. No execution path here."""

from typing import Annotated, Literal

from psycopg.rows import dict_row
from pydantic import Field, model_validator

from rj_studio_ai.livia_pg.identity import Form, Key
from rj_studio_ai.providers.ycloud import YCloudAPI

from . import assistant, authority, channels, costs, inbox, lab, observe
from .activation import require
from .storage import event

Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class Resolution(Form):
    installation: Digest
    tenant: Key
    id: Digest
    kind: Literal["send", "model"]
    wire: Digest
    evidence: Digest
    outcome: Literal["consumed", "not_started", "accepted", "rejected"]
    cost: int = Field(ge=0, le=10_000_000_000_000)
    external: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,200}$", repr=False)

    @model_validator(mode="after")
    def check(self):
        if (
            (self.outcome == "accepted") != bool(self.external)
            or (self.outcome != "consumed" and self.cost != 0)
            or (self.kind == "send" and self.outcome == "consumed")
            or (self.kind == "model" and self.outcome not in {"consumed", "not_started"})
        ):
            raise ValueError("Confira a classificação da referência.")
        return self

    @property
    def target(self):
        return dict(id=self.id, kind=self.kind, wire=self.wire)

    @property
    def proof(self):
        return assistant.tag(self.model_dump())


def sign(operator, form):
    require(type(operator) is authority.Operator and form.installation == operator.instance)
    inspected = operator.command(form.tenant, "inspect", **form.target)
    row = inspected["claim"]
    require(row or form.outcome == "not_started")
    if not inspected["decision"]:
        return operator.command(
            form.tenant, "resolve", **form.target, cost=form.cost, proof=form.proof
        )
    require(inspected["decision"] == dict(proof=form.proof, amount=form.cost))
    return inspected["decision"]


def pending(store, runtime, key):
    require(type(runtime) is authority.Runtime and runtime.instance == store.instance)
    state = runtime.command(key, "status")
    remote = (state["pending"] or {}).get("id")
    with store.company(key) as company, company.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute(
            """SELECT id,kind,wire,charged,evidence,at FROM whatsapp_attempts
           WHERE settled_at IS NULL OR id=%s ORDER BY at""",
            (remote,),
        ).fetchall()
        return dict(
            installation=store.instance, tenant=key, remote=state["pending"], attempts=found
        )


def local(db, form):
    with db.cursor(row_factory=dict_row) as c:
        row = c.execute(
            """SELECT a.*,j.thread,j.channel,j.prepared,j.state AS status,
                e.external_id,e.body,t.peer FROM whatsapp_attempts a JOIN whatsapp_jobs j
                ON j.id=a.job JOIN whatsapp_threads t ON t.id=j.thread
                LEFT JOIN whatsapp_entries e ON e.id=j.prepared WHERE a.id=%s AND
                a.wire=%s AND a.kind=%s""",
            (form.id, form.wire, form.kind),
        ).fetchone()
        require(row and row["amount"] >= form.cost)
        return row


def verify_delivery(store, runtime, form, client):
    require(runtime.url.endswith(".test/v7") == (client is not None))
    with store.company(form.tenant) as company:
        row = local(company, form)
    with store.control() as db:
        line = channels.current(db, form.tenant)
        require(line and line["id"] == row["channel"] and line["state"] == "paused")
        keys = channels.secret(store, line)
    try:
        result = YCloudAPI(keys.api.get_secret_value(), client=lab.accounts(client)).message(
            form.external
        )
        require(
            result["from"] == keys.number
            and result["to"] == row["peer"]
            and result["wabaId"] == keys.waba
            and result["externalId"] == form.id
            and result["id"] == form.external
            and result["text"]["body"] == row["body"]
            and result["status"] in {"accepted", "sent", "delivered", "read"}
        )
    except Exception:
        raise ValueError("A entrega indicada não confere com o registro local.") from None


def apply(store, runtime, form, *, client=None):
    """Import signed evidence. Repeat to repair an interrupted control commit."""
    require(
        type(runtime) is authority.Runtime
        and form.installation == runtime.instance == store.instance
    )
    state = runtime.command(form.tenant, "inspect", **form.target)
    require(state["decision"] == dict(proof=form.proof, amount=form.cost))
    if form.outcome == "accepted":
        verify_delivery(store, runtime, form, client)
    with store.control() as db:
        row = channels.current(db, form.tenant, editing=True)
        require(row and row["state"] == "paused")
        with store.company(form.tenant, write=True) as company:
            item = local(company, form)
            require(
                row["id"] == item["channel"]
                and item["status"] not in {"working", "prepared", "submitting"}
            )
            prior = company.execute(
                "SELECT proof FROM whatsapp_resolutions WHERE attempt=%s", (form.id,)
            ).fetchone()
            require(not prior or prior[0] == form.proof)
            if form.kind == "model":
                financial(db, form, item, state)
            elif not prior:
                delivery(company, form, item)
            if not prior:
                company.execute(
                    """INSERT INTO whatsapp_resolutions(attempt,outcome,proof,charged)
                           VALUES(%s,%s,%s,%s)""",
                    (form.id, form.outcome, form.proof, form.cost),
                )
                company.execute(
                    """UPDATE whatsapp_attempts SET settled_at=clock_timestamp()
                                WHERE id=%s""",
                    (form.id,),
                )
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,726))", (form.id,))
            if not db.execute(
                """SELECT 1 FROM admin_events WHERE event='authority.resolved'
                         AND tenant=%s AND object_id=%s""",
                (form.tenant, form.id),
            ).fetchone():
                event(db, "authority", "authority.resolved", tenant=form.tenant, target=form.id)
            unresolved = company.execute("""SELECT 1 FROM whatsapp_attempts
                          WHERE settled_at IS NULL LIMIT 1""").fetchone()
        if not unresolved:
            observe.signal(db, "effect.unknown", tenant=form.tenant, issue=False)
        return dict(id=form.id, paused=True)


def financial(db, form, item, state):
    balance = db.execute(
        """SELECT c.* FROM model_costs c JOIN model_reservations r USING(id)
              WHERE c.id=%s AND c.tenant=%s AND c.channel=%s AND r.operation=%s""",
        (item["hold"], form.tenant, item["channel"], form.id),
    ).fetchone()
    if not balance:
        require(form.outcome == "not_started" and not state["claim"])
        return
    if balance["settled"] is not None:
        require(balance["settled"] == form.cost)
        if not balance["adjusted"]:
            require((form.outcome == "not_started") == (balance["outcome"] == "not_started"))
        return
    if balance["outcome"] == "pending":
        db.execute(
            """INSERT INTO model_results(id,outcome,elapsed_ms)
                   VALUES(%s,'unknown',0)""",
            (item["hold"],),
        )
    costs.reconcile(db, item["hold"], form.tenant, form.cost, "authority")


def delivery(db, form, item):
    success = form.outcome == "accepted"
    if item["status"] in ("sent", "rejected", "cancelled"):
        expected = {"sent": "accepted", "rejected": "rejected", "cancelled": "not_started"}
        require(expected[item["status"]] == form.outcome and item["external_id"] == form.external)
        return
    require(item["status"] == "unknown")
    db.execute(
        """UPDATE whatsapp_entries SET external_id=%s,state=%s,
          outcome_at=clock_timestamp() WHERE id=%s""",
        (
            form.external,
            "held" if form.outcome == "not_started" else form.outcome,
            item["prepared"],
        ),
    )
    db.execute(
        """UPDATE whatsapp_jobs SET state=%s,finished_at=clock_timestamp()
              WHERE id=%s""",
        (
            {"accepted": "sent", "not_started": "cancelled"}.get(form.outcome, form.outcome),
            item["job"],
        ),
    )
    db.execute(
        """UPDATE whatsapp_entries SET state=%s WHERE actor='peer'
                AND job=%s AND state IN ('working','held')""",
        ("answered" if success else "held", item["job"]),
    )
    if success:
        inbox.reconcile_receipts(db, item["channel"], item["peer"], form.external)
    inbox.intervene(db, item["thread"], "delivery.reviewed")
