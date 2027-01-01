"""Human responses require the same verified live grant and evidence as automated replies."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, Request

from rj_studio_ai.livia_pg.identity import Form, Key

from . import channels, inbox, ingress
from .contracts import Revision, forbidden, stale, text
from .desk import Desk, View, managers
from .heritage import contact_restrictions


class Reply(Form):
    operation: Key
    thread: Key
    revision: Revision
    body: text(3500)


@contextmanager
def access(directory, token, *, write, editing=False):
    store = directory.store
    with directory.access(token) as (control, m):
        m.require("inbox")
        team = managers(control, m.tenant)
        if m.email not in team:
            forbidden()
        row = channels.current(control, m.tenant, editing=editing)
        boot = ingress.active_boot(control)
        with store.company(m.tenant, write=write) as db:
            view = View(
                m,
                Desk(
                    db,
                    m.tenant,
                    m.name,
                    team,
                    modules=m.entitlements,
                    restrictions=contact_restrictions(store, m.tenant),
                ),
                {},
            )

            def blocked(t):
                if t["mode"] != "human":
                    return "mode"
                if (
                    not row
                    or t["channel"] != row["id"]
                    or not ingress.eligible(store, row, m, db, boot)
                ):
                    return "channel"
                now = datetime.now(UTC)
                if (
                    not t["last_inbound"]
                    or not row["activated_at"] <= t["last_inbound"] <= now
                    or now - t["last_inbound"] >= timedelta(hours=23, minutes=59)
                ):
                    return "window"
                if db.execute(
                    """SELECT 1 FROM whatsapp_jobs WHERE thread=%s
                     AND state IN ('working','prepared','submitting','unknown')
                     UNION ALL SELECT 1 FROM whatsapp_conflicts WHERE thread=%s
                        AND resolution IS NULL
                     UNION ALL SELECT 1 FROM whatsapp_stops WHERE participant=%s""",
                    (t["id"], t["id"], t["participant"]),
                ).fetchone():
                    return "pending"
                return None

            yield view, blocked, (control, row, team)


def prepare(directory, token, form):
    store = directory.store
    with access(directory, token, write=True, editing=True) as (view, blocked, context):
        control, row, team = context
        m, db = view.company, view.db

        def enqueue():
            t = inbox.thread(db, form.thread)
            if not t or t["revision"] != form.revision:
                stale()
            reason = blocked(t)
            if reason:
                detail = {
                    "mode": "Assuma o atendimento primeiro.",
                    "channel": "Canal pausado ou sem autorização de envio.",
                    "window": "Aguarde uma nova mensagem do contato.",
                    "pending": "Confira a entrega anterior ou o pedido de interrupção.",
                }
                raise HTTPException(409, detail[reason])
            job = uuid4().hex
            entry = db.execute(
                """INSERT INTO whatsapp_entries(thread,channel,actor,identity,
               happened_at,body,epoch,state) VALUES(%s,%s,'team',%s,clock_timestamp(),
               %s,%s,'prepared') RETURNING id""",
                (
                    form.thread,
                    row["id"],
                    store.digest("team:" + m.actor, form.operation),
                    form.body,
                    row["epoch"],
                ),
            ).fetchone()[0]
            revision = db.execute(
                """UPDATE whatsapp_threads SET revision=revision+1,
                   updated_at=now() WHERE id=%s RETURNING revision""",
                (form.thread,),
            ).fetchone()[0]
            db.execute(
                """INSERT INTO whatsapp_jobs(id,thread,revision,channel,epoch,leader,state,
                token,prepared,source,initiated_by,initiator_revision)
                VALUES (%s,%s,%s,%s,%s,%s,'prepared',%s,%s,'team',%s,%s)""",
                (
                    job,
                    t["id"],
                    revision,
                    row["id"],
                    row["epoch"],
                    entry,
                    uuid4().hex,
                    entry,
                    m.actor,
                    team[m.email],
                ),
            )
            db.execute("UPDATE whatsapp_entries SET job=%s WHERE id=%s", (job, entry))
            control.execute(
                "UPDATE channels SET wake_at=clock_timestamp() WHERE id=%s", (row["id"],)
            )
            return dict(id=job, queued=True)

        return view.once("inbox.reply", form, enqueue)


def install(app, directory, token):
    @app.post("/api/inbox/reply")
    def reply(req: Request, form: Reply):
        return prepare(directory, token(req), form)
