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
            and result["status"] in {"accepted", "sent", "delivered", "read", "failed"}
        )
        return result["status"]
    except Exception:
        raise ValueError("A entrega indicada não confere com o registro local.") from None


def receipt_identity(store, db, form):
    # Old checks are usable only under the exact proof that was validated.
    # An external ID verified against WABA, sender, peer, command and body
    # cannot later be denied or replaced via a new evidence reference.
    key = store.digest("delivery:" + form.tenant + ":" + form.id, form.external or "")
    for identity, proof in db.execute(
        "SELECT DISTINCT delivery_key,proof FROM whatsapp_checks WHERE attempt=%s", (form.id,)
    ):
        require(
            form.outcome == "accepted"
            and (identity == key if identity is not None else proof == form.proof),
            "delivery.conflict",
        )
    return key


def write_local(store, form, state, *, trial=False):
    """Check both databases before signing. Replay the verified command after remote commit."""
    with store.control() as db, db.transaction(force_rollback=trial):
        row = channels.current(db, form.tenant, editing=True)
        require(row and row["state"] == "paused")
        with (
            store.company(form.tenant, write=True) as company,
            company.transaction(force_rollback=trial),
        ):
            # The file fence held by dispatch and recovery excludes any live submission.
            inbox.hold_queue(company, row, "effect.unknown", recover=True)
            item = local(company, form)
            require(
                row["id"] == item["channel"]
                and item["status"] not in {"working", "prepared", "submitting"}
            )
            prior = company.execute(
                "SELECT proof FROM whatsapp_resolutions WHERE attempt=%s", (form.id,)
            ).fetchone()
            require(not prior or prior[0] == form.proof)
            require(prior or item["settled_at"] is None)
            require(state["claim"] or form.outcome == "not_started")
            if form.kind == "model":
                financial(db, form, item, state)
            elif not prior:
                receipt_identity(store, company, form)
                delivery(company, form, item)
                if form.outcome == "accepted":
                    # The provider's current status may be older than a status
                    # established by an earlier verified lookup. Keep the first
                    # observation of each distinct state for this exact decision.
                    historic = company.execute(
                        """SELECT status,min(at) FROM whatsapp_checks
                       WHERE attempt=%s GROUP BY status ORDER BY min(at)""",
                        (form.id,),
                    ).fetchall()
                    require(historic)
                    for status, observed in historic:
                        if status == "accepted":
                            continue
                        company.execute(
                            """INSERT INTO whatsapp_receipts(channel,event_key,
                          delivery,peer,state,at,seen_at) VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                            (
                                row["id"],
                                "recovery:" + form.id + ":" + status,
                                form.external,
                                item["peer"],
                                status,
                                observed,
                                observed,
                            ),
                        )
                    inbox.reconcile_receipts(company, row["id"], item["peer"], form.external)
            if not prior:
                company.execute(
                    """INSERT INTO whatsapp_resolutions(attempt,outcome,proof,charged)
                           VALUES(%s,%s,%s,%s)""",
                    (form.id, form.outcome, form.proof, form.cost),
                )
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,726))", (form.id,))
            if not db.execute(
                """SELECT 1 FROM admin_events WHERE event='authority.resolved'
                         AND tenant=%s AND object_id=%s""",
                (form.tenant, form.id),
            ).fetchone():
                event(db, "authority", "authority.resolved", tenant=form.tenant, target=form.id)


def validate(store, runtime, form, state, client):
    if form.outcome == "accepted":
        with store.company(form.tenant) as company:
            receipt_identity(store, company, form)
        status = verify_delivery(store, runtime, form, client)
        with store.company(form.tenant, write=True) as company:
            identity = receipt_identity(store, company, form)
            company.execute(
                """INSERT INTO whatsapp_checks(attempt,proof,status,delivery_key)
                              VALUES(%s,%s,%s,%s)""",
                (form.id, form.proof, status, identity),
            )
    write_local(store, form, state, trial=True)


def inspect(store, runtime, form):
    require(
        type(runtime) is authority.Runtime
        and form.installation == runtime.instance == store.instance
    )
    return runtime.command(form.tenant, "inspect", **form.target)


def stage(store, runtime, form, *, client=None):
    """Validate locally first. Correcting a staged report invalidates the old signature."""
    with store.effect_fence(form.tenant):
        state = inspect(store, runtime, form)
        require(not state["decision"])
        validate(store, runtime, form, state, client)
        return runtime.command(
            form.tenant, "stage", **form.target, cost=form.cost, proof=form.proof
        )


def apply(store, runtime, form, *, client=None):
    """A terminal effect stays findable until both databases have committed."""
    with store.effect_fence(form.tenant):
        state = inspect(store, runtime, form)
        expected = dict(proof=form.proof, amount=form.cost)
        if state["decision"]:
            require(state["decision"] == expected)
        else:
            require(state["review"] == dict(expected, wire=form.wire, signed=1))
            validate(store, runtime, form, state, client)
            require(
                runtime.command(
                    form.tenant, "commit", **form.target, cost=form.cost, proof=form.proof
                )
                == expected
            )
        write_local(store, form, state)
        with store.company(form.tenant, write=True) as company:
            require(
                company.execute(
                    """UPDATE whatsapp_attempts SET
                settled_at=coalesce(settled_at,clock_timestamp()) WHERE id=%s AND EXISTS
                (SELECT FROM whatsapp_resolutions WHERE attempt=%s AND proof=%s)
                RETURNING id""",
                    (form.id, form.id, form.proof),
                ).fetchone()
            )
            unresolved = company.execute("""SELECT 1 FROM whatsapp_attempts
                      WHERE settled_at IS NULL LIMIT 1""").fetchone()
        if not unresolved:
            with store.control() as db:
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
    if form.outcome == "not_started":
        require(balance["outcome"] == "pending")
        db.execute(
            """INSERT INTO model_results(id,outcome,elapsed_ms,cost_microbrl)
                      VALUES(%s,'not_started',0,0)""",
            (item["hold"],),
        )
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
        """UPDATE whatsapp_jobs SET state=%s,finished_at=clock_timestamp(),
             reconciled_delivery=true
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
