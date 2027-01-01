"""Signed ingress, human intervention and delivery evidence live inside one company."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Path, Request
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import Field

from rj_studio_ai.domain import DeliveryStatusReceived, HumanMessageObserved
from rj_studio_ai.livia_pg.identity import Form, Key
from rj_studio_ai.providers.waha import is_waha_opt_out
from rj_studio_ai.providers.ycloud import UnsupportedInbound

from . import assistant, heritage, metrics, refusals
from .contracts import Revision, stale, text
from .desk import open_view


class ReviewContact(Form):
    operation: Key
    thread: Key
    revision: Revision
    reviewed: bool = Field(default=False)


class Takeover(ReviewContact):
    resume: bool


class Resolve(Form):
    operation: Key
    id: Key
    thread: Key
    revision: Revision
    resolution: text(300, 12)


def hold_queue(db, line, reason, *, recover=False):
    """Unfinished effects must be reconciled, never sent from recovery."""
    key = line["id"]
    pending = db.execute(
        """SELECT DISTINCT thread FROM whatsapp_jobs WHERE channel=%s
                AND (state IN ('prepared','working') OR (%s AND state='submitting'))""",
        (key, recover),
    ).fetchall()
    if recover:
        db.execute(
            """UPDATE whatsapp_entries SET state='unknown' WHERE channel=%s
                    AND state='submitting'""",
            (key,),
        )
        db.execute(
            """UPDATE whatsapp_jobs SET state='unknown',reason='delivery.unknown',
                     updated_at=clock_timestamp() WHERE channel=%s AND state='submitting'""",
            (key,),
        )
    for (tid,) in pending:
        intervene(db, tid, reason)
    db.execute(
        """UPDATE whatsapp_entries e SET state='held' WHERE channel=%s
               AND state IN ('queued','working','prepared')
               AND NOT EXISTS(SELECT 1 FROM whatsapp_jobs j
                    WHERE j.id=e.job AND j.state='submitting')""",
        (key,),
    )
    db.execute(
        """UPDATE whatsapp_threads SET pending=NULL WHERE channel=%s
               AND pending IS NOT NULL""",
        (key,),
    )


def conflict(db, tid, entry, evidence):
    if db.execute(
        """INSERT INTO whatsapp_conflicts(id,thread,entry,evidence)
                 VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
        (uuid4().hex, tid, entry, evidence),
    ).fetchone():
        intervene(db, tid, "delivery.conflict")


def thread(db, identity):
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute("SELECT * FROM whatsapp_threads WHERE id=%s", (identity,)).fetchone()


def locate(store, db, line, peer, at):
    prior = db.execute(
        "SELECT id FROM whatsapp_threads WHERE channel=%s AND peer=%s", (line["id"], peer)
    ).fetchone()
    if prior:
        return thread(db, prior[0])
    imported = heritage.existing_thread(store, db, line, peer)
    if imported:
        return thread(db, imported[0])
    participant = store.digest("participant:" + line["tenant"], peer)
    provider = "ycloud-v7-" + line["id"]
    clock = at.isoformat()
    convo = db.execute(
        """INSERT INTO conversations(provider,customer_address,created_at,updated_at)
               VALUES (%s,%s,%s,%s) RETURNING id""",
        (provider, peer, clock, clock),
    ).fetchone()[0]
    # The common schema allocates the identity in an AFTER INSERT trigger.
    opaque = db.execute(
        "SELECT opaque_id FROM conversation_operation_ids WHERE conversation_id=%s", (convo,)
    ).fetchone()[0]
    db.execute(
        """INSERT INTO whatsapp_threads(id,channel,peer,participant,mode)
        VALUES(%s,%s,%s,%s,CASE WHEN EXISTS(SELECT FROM whatsapp_stops WHERE participant=%s)
                          THEN 'stopped' ELSE 'auto' END)""",
        (opaque, line["id"], peer, participant, participant),
    )
    new_contact(db, opaque, peer)
    return thread(db, opaque)


def new_contact(db, identity, peer):
    return db.execute(
        """INSERT INTO crm_contacts(id,conversation,phone,name)
             VALUES(%s,%s,%s,'') RETURNING id""",
        (uuid4().hex, identity, peer),
    ).fetchone()[0]


def intervene(db, identity, reason, *, stop=False, except_job=None):
    if stop:
        stop_participant(db, thread(db, identity)["participant"])
        return
    _hold(db, identity, reason, stop=False, except_job=except_job)


def _hold(db, identity, reason, *, stop, except_job=None):
    mode = db.execute(
        """UPDATE whatsapp_threads SET revision=revision+1,updated_at=now(),
         mode=CASE WHEN %s OR mode='stopped' THEN 'stopped' ELSE 'human' END,
         reason=CASE WHEN mode='stopped' THEN 'stop' ELSE %s END,
         pending=NULL,stopped_at=CASE WHEN %s THEN coalesce(stopped_at,now()) ELSE stopped_at END
         WHERE id=%s RETURNING mode""",
        (stop, reason, stop, identity),
    ).fetchone()[0]
    db.execute(
        """UPDATE whatsapp_entries SET state='held' WHERE thread=%s
         AND state IN ('queued','working','prepared') AND job IS DISTINCT FROM %s""",
        (identity, except_job or ""),
    )
    db.execute(
        """UPDATE whatsapp_jobs SET state='cancelled',reason=%s,finished_at=now()
         WHERE thread=%s AND state IN ('working','prepared') AND id IS DISTINCT FROM %s""",
        (reason, identity, except_job),
    )
    if mode == "stopped":
        db.execute(
            """UPDATE whatsapp_reviews SET closed_at=now(),closed_by='contact.stop'
              WHERE thread=%s AND closed_at IS NULL""",
            (identity,),
        )
        return
    db.execute(
        """INSERT INTO whatsapp_reviews(id,thread,reason) VALUES(%s,%s,%s)
            ON CONFLICT(thread) WHERE closed_at IS NULL DO UPDATE SET reason=excluded.reason""",
        (uuid4().hex, identity, reason),
    )


def reconcile_receipts(db, channel, peer, external_id):
    sources = heritage.series(db, channel)
    rows = db.execute(
        """SELECT e.id,e.thread,e.state FROM whatsapp_entries e
        JOIN whatsapp_threads t ON t.id=e.thread
        WHERE e.channel=ANY(%s) AND e.external_id=%s AND t.peer=%s
                AND e.actor IN ('team','assistant')""",
        (sources, external_id, peer),
    ).fetchall()
    if len(rows) != 1:
        for entry, thread_id, _ in rows:
            conflict(db, thread_id, entry, "delivery.ambiguous")
        return
    row = rows[0]
    statuses = {
        s
        for (s,) in db.execute(
            """SELECT state FROM whatsapp_receipts
             WHERE channel=ANY(%s) AND delivery=%s AND peer=%s""",
            (sources, external_id, peer),
        )
    }
    if not statuses:
        return
    # An old provider receipt can arrive after retirement. It must not erase
    # stronger evidence in the historical row or confirm a later offer.
    if row[2] in {"sent", "delivered", "read", "failed"}:
        statuses.add(row[2])
    if statuses.intersection({"delivered", "read"}):
        db.execute(
            """UPDATE whatsapp_entries SET delivery_evidence_at=least(delivery_evidence_at,(
          SELECT min(seen_at) FROM whatsapp_receipts
          WHERE channel=ANY(%s) AND delivery=%s AND peer=%s AND state IN ('delivered','read')))
          WHERE id=%s""",
            (sources, external_id, peer, row[0]),
        )
    if "failed" in statuses and statuses.intersection({"delivered", "read"}):
        conflict(db, row[1], row[0], "read.failed" if "read" in statuses else "delivered.failed")
    elif "failed" in statuses and row[2] != "failed":
        intervene(db, row[1], "delivery.failed")
    target = next((s for s in ("read", "delivered", "failed", "sent") if s in statuses), None)
    if target and row[2] != target:
        db.execute(
            "UPDATE whatsapp_entries SET state=%s,outcome_at=now() WHERE id=%s", (target, row[0])
        )


def quarantine(db, seen):
    for (identity,) in db.execute(
        "SELECT DISTINCT thread FROM whatsapp_entries WHERE id = ANY(%s)", (sorted(seen),)
    ):
        intervene(db, identity, "identity_conflict")


def earlier_receipt(store, db, line, message):
    """An update may carry the original send time from a retired route."""
    if db.execute(
        """SELECT 1 FROM whatsapp_entries e JOIN whatsapp_threads t ON t.id=e.thread
        WHERE e.channel=ANY(%s) AND e.external_id=%s AND t.peer=%s
        AND e.actor IN ('team','assistant') LIMIT 1""",
        (heritage.series(db, line["id"]), message.provider_message_id, message.customer_address),
    ).fetchone():
        receive(store, db, line, message, live=False)


def stop_participant(db, participant):
    # A refusal applies to the participant in this business, including a
    # retired number. A duplicate event may still have a stale thread to fix.
    inserted = db.execute(
        """INSERT INTO whatsapp_stops(participant) VALUES (%s)
             ON CONFLICT DO NOTHING RETURNING 1""",
        (participant,),
    ).fetchone()
    changed = bool(inserted)
    for (identity,) in db.execute(
        "SELECT id FROM whatsapp_threads WHERE participant=%s AND mode<>'stopped'", (participant,)
    ):
        _hold(db, identity, "stop", stop=True)
        changed = True
    return changed


def restricted(store, db, line, message):
    if isinstance(message, DeliveryStatusReceived):
        return receive(store, db, line, message, live=False)
    if isinstance(message, HumanMessageObserved) or not is_waha_opt_out(message.body):
        return False
    participant = store.digest("participant:" + line["tenant"], message.customer_address)
    return stop_participant(db, participant)


def receive(store, db, line, message, *, live):
    """Return whether a dispatch scan is necessary, never send from a webhook."""
    status = isinstance(message, DeliveryStatusReceived)
    echo = isinstance(message, HumanMessageObserved)
    actor = "status" if status else "human" if echo else "peer"
    meta = message.metadata
    at = meta.message_occurred_at
    key = line["id"]
    peer = message.customer_address
    event = meta.event_id
    provider_id = message.provider_message_id
    sources = heritage.series(db, key)
    if (
        len(sources) > 1
        and db.execute(
            """SELECT 1 FROM whatsapp_events
              WHERE channel=ANY(%s) AND event_key=%s LIMIT 1""",
            (sources, event),
        ).fetchone()
    ):
        if not echo and not status and is_waha_opt_out(message.body):
            return restricted(store, db, line, message)
        return False
    if not db.execute(
        """INSERT INTO whatsapp_events(channel,event_key,kind,provider_key,at)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING 1""",
        (key, event, actor, provider_id, at),
    ).fetchone():
        if not status and not echo and is_waha_opt_out(message.body):
            return restricted(store, db, line, message)
        return False
    if status:
        db.execute(
            """INSERT INTO whatsapp_receipts(channel,event_key,delivery,peer,state,at)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            (key, event, provider_id, peer, message.status.value, at),
        )
        reconcile_receipts(db, key, peer, provider_id)
        return False
    aliases = [(ref.namespace, ref.message_id) for ref in meta.message_aliases]
    if not echo and heritage.duplicate(store, db, line, event, provider_id, aliases):
        return restricted(store, db, line, message)
    seen = {
        row[0]
        for ns, alias in aliases
        for row in db.execute(
            """SELECT entry FROM whatsapp_aliases WHERE channel=ANY(%s) AND origin=%s
                  AND namespace=%s AND alias=%s""",
            (sources, actor, ns, alias),
        )
    }
    exact = db.execute(
        """SELECT id FROM whatsapp_entries WHERE channel=ANY(%s) AND actor=%s
                AND identity=%s""",
        (sources, actor, provider_id),
    ).fetchall()
    seen.update(row[0] for row in exact)
    if seen:
        if len(seen) != 1:
            quarantine(db, seen)
            return restricted(store, db, line, message)
        existing = next(iter(seen))
        match = db.execute(
            """SELECT t.peer,e.body FROM whatsapp_entries e
                JOIN whatsapp_threads t ON t.id=e.thread WHERE e.id=%s""",
            (existing,),
        ).fetchone()
        if match[0] != peer or match[1] != (message.body or "[Mensagem no aplicativo]"):
            quarantine(db, seen)
            if not echo and is_waha_opt_out(message.body):
                return restricted(store, db, line, message)
            return False
        for ns, alias in aliases:
            db.execute(
                """INSERT INTO whatsapp_aliases VALUES (%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING""",
                (key, actor, ns, alias, existing),
            )
        return restricted(store, db, line, message)
    if echo:
        outbound = db.execute(
            """SELECT e.id,t.id,t.peer FROM whatsapp_entries e
             JOIN whatsapp_threads t ON t.id=e.thread WHERE e.channel=ANY(%s)
               AND e.external_id=%s""",
            (sources, provider_id),
        ).fetchone()
        if outbound:
            if outbound[2] == peer:
                return False
            conflict(db, outbound[1], outbound[0], "echo.peer")
    item = locate(store, db, line, peer, at)
    tid = item["id"]
    possible = db.execute(
        """SELECT t.id FROM whatsapp_threads t
        LEFT JOIN whatsapp_accounts a ON a.channel=t.channel
        WHERE t.participant=%s AND t.id<>%s AND (a.binding IS NULL OR t.channel=ANY(%s))""",
        (item["participant"], tid, sources),
    ).fetchall()
    if possible:
        for (other,) in possible:
            intervene(db, other, "identity_conflict")
        intervene(db, tid, "identity_conflict")
        item = thread(db, tid)
    optout = not echo and is_waha_opt_out(message.body)
    unsupported = isinstance(message, UnsupportedInbound)
    now = datetime.now(UTC)
    current = not item["latest_at"] or at >= item["latest_at"]
    ready = bool(
        live
        and not echo
        and not optout
        and not unsupported
        and current
        and item["mode"] == "auto"
        and at >= line["activated_at"]
        and timedelta(0) <= now - at <= timedelta(minutes=5)
    )
    state = "observed" if echo else "queued" if ready else "held"
    saved = db.execute(
        """INSERT INTO whatsapp_entries(thread,channel,actor,identity,happened_at,
           body,epoch,state,recorded_at,context_after)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,clock_timestamp(),%s) RETURNING id""",
        (
            tid,
            key,
            actor,
            provider_id,
            at,
            message.body or "[Mensagem no aplicativo]",
            line["epoch"] if ready else None,
            state,
            item["history_after"],
        ),
    ).fetchone()[0]
    if not (echo or optout or unsupported) and item["last_inbound"]:
        optout = refusals.completed(db, item)
    for ns, alias in aliases:
        db.execute(
            "INSERT INTO whatsapp_aliases VALUES (%s,%s,%s,%s,%s)", (key, actor, ns, alias, saved)
        )
    db.execute(
        """UPDATE whatsapp_threads SET updated_at=now(),
        last_inbound=CASE WHEN %s THEN last_inbound ELSE greatest(last_inbound,%s) END,
        latest_at=greatest(latest_at,%s),revision=revision+1 WHERE id=%s""",
        (echo, at, at, tid),
    )
    if optout:
        stop_participant(db, item["participant"])
    elif echo or unsupported:
        intervene(db, tid, "operator" if echo else "media")
    elif not current or (live and not ready and item["mode"] == "auto"):
        intervene(db, tid, "out_of_order" if not current else "late")
    elif not ready:
        db.execute("UPDATE whatsapp_threads SET pending=NULL WHERE id=%s", (tid,))
    return ready or optout


def identity_review(v, row):
    """Use the same company-local identity test as the automated receptionist."""
    try:
        assistant.person(v, row)
    except HTTPException as exc:
        if exc.status_code == 409 and exc.detail == "identity":
            return True
        raise
    return False


def can_create_contact(v, row):
    # Only an imported, unassigned thread is eligible for this repair. A
    # verified route can change after import. Use the immutable origin entry
    # to identify the original thread, never an approximate phone match.
    if "crm" not in v.company.modules or row["mode"] != "human" or row["pending"]:
        return False
    return v.db.execute(
        """SELECT EXISTS(SELECT FROM origin_proof o
            JOIN whatsapp_entries e ON e.channel=o.channel
            WHERE e.thread=%(id)s AND left(e.identity,8)='history-')
          AND NOT EXISTS(SELECT FROM whatsapp_stops WHERE participant=%(participant)s)
          AND NOT EXISTS(SELECT FROM crm_contacts WHERE conversation=%(id)s)
          AND NOT EXISTS(SELECT FROM agenda_records
              WHERE kind='customers' AND body->>'conversation'=%(id)s)
          AND NOT EXISTS(SELECT FROM whatsapp_conflicts
              WHERE thread=%(id)s AND resolution IS NULL)
          AND NOT EXISTS(SELECT FROM whatsapp_jobs WHERE thread=%(id)s
              AND state IN ('working','prepared','submitting','unknown'))""",
        row,
    ).fetchone()[0]


def recover_contact(v, form):
    v.company.require("crm", write=True)

    def apply():
        row = thread(v.db, form.thread)
        if (
            not row
            or not form.reviewed
            or row["revision"] != form.revision
            or not can_create_contact(v, row)
        ):
            stale()
        customer = new_contact(v.db, row["id"], row["peer"])
        return dict(id=row["id"], customer=customer)

    return v.once("inbox.contact", form, apply)


def takeover(v, form):
    def apply():
        row = thread(v.db, form.thread)
        if not row or row["revision"] != form.revision:
            stale()
        if (
            row["mode"] == "stopped"
            or v.db.execute(
                "SELECT 1 FROM whatsapp_stops WHERE participant=%s", (row["participant"],)
            ).fetchone()
        ):
            raise HTTPException(409, "Respeite o pedido de interrupção.")
        if form.resume:
            if (
                not form.reviewed
                or row["mode"] != "human"
                or v.db.execute(
                    """SELECT 1 FROM whatsapp_conflicts WHERE thread=%s
                    AND resolution IS NULL""",
                    (row["id"],),
                ).fetchone()
                or v.db.execute(
                    """SELECT 1
                  FROM whatsapp_jobs WHERE thread=%s
                    AND state IN ('working','prepared','submitting','unknown')""",
                    (row["id"],),
                ).fetchone()
            ):
                raise HTTPException(409, "Concilie e revise a conversa antes de devolver à Lívia.")
            if identity_review(v, row):
                raise HTTPException(
                    409, "Confira a identidade e o telefone na ficha antes de retomar."
                )
            v.db.execute(
                """UPDATE whatsapp_threads SET mode='auto',reason=NULL,pending=NULL,
                     history_after=coalesce((SELECT max(id) FROM whatsapp_entries
                            WHERE thread=%s),0),
                     revision=revision+1,updated_at=now() WHERE id=%s""",
                (row["id"], row["id"]),
            )
            v.db.execute(
                """UPDATE whatsapp_reviews SET closed_at=now(),closed_by=%s
                       WHERE thread=%s AND closed_at IS NULL""",
                (v.company.actor, row["id"]),
            )
        else:
            intervene(v.db, row["id"], "operator")
        return {"id": row["id"], "revision": row["revision"] + 1}

    return v.once("inbox.resume" if form.resume else "inbox.take", form, apply)


class Cursor(Form):
    id: Key
    at: int = Field(ge=0, le=8_000_000_000_000_000)


class Search(Form):
    term: text(90, 0) = ""
    mode: Literal["all", "auto", "human", "stopped", "waiting"] = "all"
    before: Cursor | None = None
    limit: int = Field(ge=1, le=100, default=40)


def search(db, form):
    # Keep the previous timestamp when a contact changes between two pages.
    # Values at the same instant have a deterministic per-company tiebreaker.
    cut = (
        datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=form.before.at)
        if form.before
        else None
    )
    waiting = form.mode == "waiting"
    query = sql.SQL("""WITH q AS (
                 SELECT thread,min(seen_at) AS oldest FROM whatsapp_entries
                 WHERE state='queued' GROUP BY thread
             ) SELECT t.id,t.mode,t.reason,t.revision,t.updated_at,
             (extract(epoch FROM {point})*1000000)::bigint AS micros,
             CASE WHEN q.oldest IS NOT NULL THEN greatest(0,
                 floor(extract(epoch FROM now()-q.oldest)*1000)::bigint) END AS wait_ms,
             coalesce(nullif(a.body->>'name',''),nullif(p.name,''),t.peer) AS name,
             coalesce(a.id,p.id) AS customer,e.preview,e.actor,e.state
             FROM whatsapp_threads t LEFT JOIN crm_contacts p ON p.conversation=t.id
             LEFT JOIN q ON q.thread=t.id
             LEFT JOIN agenda_records a ON a.kind='customers' AND a.body->>'conversation'=t.id
             LEFT JOIN LATERAL (SELECT left(body,150) AS preview, actor,state
                 FROM whatsapp_entries WHERE thread=t.id ORDER BY id DESC LIMIT 1) e ON true
             WHERE (%s='all' OR t.mode=%s OR (%s AND q.oldest IS NOT NULL))
             AND (%s::timestamptz IS NULL OR ({point},t.id){compare}(%s::timestamptz,%s))
             AND (%s='' OR position(lower(%s) IN
                    lower(concat_ws(' ',a.body->>'name',p.name,t.peer)))>0)
             ORDER BY {point} {order},t.id {order} LIMIT %s""").format(
        point=sql.SQL("q.oldest" if waiting else "t.updated_at"),
        compare=sql.SQL(">" if waiting else "<"),
        order=sql.SQL("ASC" if waiting else "DESC"),
    )
    with db.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            query,
            (
                form.mode,
                form.mode,
                waiting,
                cut,
                cut,
                form.before.id if form.before else "",
                form.term,
                form.term,
                form.limit + 1,
            ),
        ).fetchall()
    items = rows[: form.limit]
    more = dict(at=items[-1]["micros"], id=items[-1]["id"]) if len(rows) > form.limit else None
    for row in items:
        del row["micros"]
    return dict(items=items, more=more, queue=metrics.backlog(db))


def activity(c, identity, reason):
    row = c.execute(
        """SELECT t.revision,
        EXISTS(SELECT FROM whatsapp_jobs j WHERE j.thread=t.id
            AND j.state IN ('working','prepared','submitting','unknown')) AS busy,
        (SELECT string_agg(e.id::text||':'||e.state,',' ORDER BY e.id)
           FROM (SELECT id,state FROM whatsapp_entries WHERE thread=t.id
                  ORDER BY id DESC LIMIT 100) e
        ) AS recent FROM whatsapp_threads t WHERE t.id=%s""",
        (identity,),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Conversa não encontrada.")
    # Refreshing the marker never downloads the transcript or writes an audit event.
    return dict(
        stamp=sha256(
            str((row["revision"], row["busy"], row["recent"], reason)).encode()
        ).hexdigest(),
        busy=row["busy"],
        canReply=reason is None,
        replyBlock=reason,
    )


def history(v, c, identity, before=None):
    rows = c.execute(
        """SELECT id,actor,body,happened_at,state FROM whatsapp_entries
           WHERE thread=%s AND id<%s ORDER BY id DESC LIMIT 101""",
        (identity, before or 9223372036854775807),
    ).fetchall()
    v.record("inbox.read", identity)
    return dict(
        messages=list(reversed(rows[:100])), earlier=rows[99]["id"] if len(rows) > 100 else None
    )


def install(app, directory, token):
    from . import team

    @app.get("/api/inbox")
    def listing(req: Request):
        with open_view(directory, token(req), "inbox") as v, v.db.cursor(row_factory=dict_row) as c:
            return c.execute("""SELECT t.id,t.mode,t.reason,t.revision,t.updated_at,
                coalesce(nullif(a.body->>'name',''),nullif(p.name,''),t.peer) AS name,
                (SELECT left(e.body,150) FROM whatsapp_entries e WHERE e.thread=t.id
                       ORDER BY e.id DESC LIMIT 1) AS preview
                FROM whatsapp_threads t LEFT JOIN crm_contacts p ON p.conversation=t.id
                LEFT JOIN agenda_records a ON a.kind='customers' AND a.body->>'conversation'=t.id
                ORDER BY t.updated_at DESC LIMIT 200""").fetchall()

    @app.post("/api/inbox/search")
    def find(req: Request, form: Search):
        with open_view(directory, token(req), "inbox") as v:
            return search(v.db, form)

    @app.get("/api/inbox/{identity}/pulse")
    def pulse(req: Request, identity: Key):
        with (
            team.access(directory, token(req), write=False) as (v, blocked, _),
            v.db.cursor(row_factory=dict_row) as c,
        ):
            t = thread(v.db, identity)
            if not t:
                raise HTTPException(404, "Conversa não encontrada.")
            return {"stamp": activity(c, identity, blocked(t))["stamp"]}

    @app.get("/api/inbox/{identity}/earlier/{before}")
    def earlier(req: Request, identity: Key, before: int = Path(ge=1, le=9223372036854775807)):
        with (
            open_view(directory, token(req), "inbox", write=True) as v,
            v.db.cursor(row_factory=dict_row) as c,
        ):
            if not thread(v.db, identity):
                raise HTTPException(404, "Conversa não encontrada.")
            return history(v, c, identity, before)

    @app.get("/api/inbox/{identity}")
    def messages(req: Request, identity: Key):
        with (
            team.access(directory, token(req), write=True) as (v, blocked, _),
            v.db.cursor(row_factory=dict_row) as c,
        ):
            data = thread(v.db, identity)
            if not data:
                raise HTTPException(404, "Conversa não encontrada.")
            person = (
                c.execute(
                    """SELECT id AS customer,body->>'name' AS name,false AS provisional
                  FROM agenda_records WHERE kind='customers' AND body->>'conversation'=%s
                  UNION ALL SELECT id,name,true FROM crm_contacts WHERE conversation=%s
                  LIMIT 1""",
                    (identity, identity),
                ).fetchone()
                or {}
            )
            return dict(
                id=identity,
                mode=data["mode"],
                reason=data["reason"],
                peer=data["peer"],
                revision=data["revision"],
                name=person.get("name") or data["peer"],
                customer=person.get("customer") if "crm" in v.company.modules else None,
                canCreateContact=not person and can_create_contact(v, data),
                identityReview=data["mode"] == "human" and identity_review(v, data),
                provisional=bool(person.get("provisional")),
                **activity(c, identity, blocked(data)),
                **history(v, c, identity),
                conflicts=c.execute(
                    """SELECT k.id,k.entry,k.evidence,e.happened_at,e.state,
                        left(e.body,240) AS excerpt,
                        CASE WHEN %s THEN e.external_id END AS provider_reference
                    FROM whatsapp_conflicts k JOIN whatsapp_entries e
                      ON e.id=k.entry AND e.thread=k.thread
                    WHERE k.thread=%s AND k.resolution IS NULL
                    ORDER BY k.first_seen,k.id""",
                    (v.company.role == "owner", identity),
                ).fetchall(),
            )

    @app.post("/api/inbox/reconcile")
    def resolve(req: Request, form: Resolve):
        with open_view(directory, token(req), "inbox", owner=True, write=True) as v:

            def apply():
                row = thread(v.db, form.thread)
                if not row or row["revision"] != form.revision:
                    stale()
                if not v.db.execute(
                    """UPDATE whatsapp_conflicts SET resolution=%s,
                  resolved_at=now(),resolved_by=%s WHERE thread=%s AND id=%s
                  AND resolution IS NULL RETURNING id""",
                    (form.resolution, v.company.actor, form.thread, form.id),
                ).fetchone():
                    stale()
                v.db.execute(
                    "UPDATE whatsapp_threads SET revision=revision+1 WHERE id=%s", (form.thread,)
                )
                return dict(id=form.id)

            return v.once("inbox.reconcile", form, apply)

    @app.post("/api/inbox/contact")
    def provisional(req: Request, form: ReviewContact):
        with open_view(directory, token(req), "inbox", write=True) as v:
            return recover_contact(v, form)

    @app.post("/api/inbox/control")
    def control(req: Request, form: Takeover):
        with open_view(directory, token(req), "inbox", write=True) as v:
            return takeover(v, form)
