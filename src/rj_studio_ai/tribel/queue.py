"""Short, fenced transactions. Never keep an Agenda lock during a language call."""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import assistant, channels, heritage, inbox, ingress, language
from .activation import Blocked, eligible_grant, from_line, require
from .desk import Desk, View, managers


@dataclass(frozen=True)
class Ticket:
    tenant: str
    thread: str
    job: str
    token: str
    epoch: str
    leader: int
    participant: str
    identity: str
    source: str


@dataclass(frozen=True, repr=False)
class Prepared:
    """Ephemeral proof. An automated preparation must never be replayed on recovery."""

    ticket: Ticket
    entry: int
    digest: str
    availability: assistant.Choice | None
    facts: str
    context: str


@dataclass
class Scope:
    control: object
    view: View
    line: dict
    grant: object
    thread: dict | None = None
    job: dict | None = None

    @property
    def db(self):
        return self.view.db


def current_job(db, key):
    with db.cursor(row_factory=dict_row) as c:
        return c.execute("SELECT * FROM whatsapp_jobs WHERE id=%s", (key,)).fetchone()


def ticket(scope, record):
    db = scope.db
    t = inbox.thread(db, record["thread"])
    identity = db.execute(
        "SELECT identity FROM whatsapp_entries WHERE id=%s AND thread=%s",
        (record["leader"], t["id"]),
    ).fetchone()[0]
    return Ticket(
        scope.line["tenant"],
        t["id"],
        record["id"],
        record["token"],
        record["epoch"],
        record["leader"],
        t["participant"],
        identity,
        record["source"],
    )


def validate(s, task, phase):
    job = current_job(s.db, task.job)
    require(job and job["state"] == phase and ticket(s, job) == task, "job.revoked")
    t = inbox.thread(s.db, task.thread)
    require(job["channel"] == t["channel"] == s.line["id"] and task.epoch == s.line["epoch"])
    require(t["mode"] == ("human" if task.source == "team" else "auto"), "job.revoked")
    require(
        not s.db.execute(
            "SELECT 1 FROM whatsapp_stops WHERE participant=%s", (t["participant"],)
        ).fetchone(),
        "job.stopped",
    )
    require(t["revision"] == job["revision"], "job.changed")
    if task.source == "team":
        grant = s.control.execute(
            """SELECT m.revision FROM memberships m
              JOIN principals p ON m.principal=p.id WHERE m.tenant=%s AND m.principal=%s
              AND m.enabled AND p.enabled AND p.verified_at IS NOT NULL
              AND m.role IN ('manager','owner') FOR SHARE OF m,p""",
            (task.tenant, job["initiated_by"]),
        ).fetchone()
        require(grant and grant["revision"] == job["initiator_revision"], "job.revoked")
    s.thread, s.job = t, job
    within_window(s, task)


def within_window(s, task):
    t = s.thread
    now = datetime.now(UTC)
    require(
        t["last_inbound"]
        and s.line["activated_at"] <= t["last_inbound"] <= now
        and (now - t["last_inbound"])
        < (timedelta(hours=23, minutes=59) if task.source == "team" else timedelta(minutes=5)),
        "job.late",
    )


def current_time_grant(run, s, task):
    # The peer, policy and membership were fenced at entry. Time can
    # advance while rebuilding the final evidence, even under the lock.
    eligible_grant(s.grant, min(s.view.company.cap, run.runtime.global_limit))
    within_window(s, task)


@contextmanager
def scope(run, tenant, task=None, phase="working"):
    store = run.store
    require(run._lock and not run._lock.closed)
    with store.control() as db:
        m = ingress.context(db, tenant)
        require(m and m.state == "active")
        team = managers(db, m.tenant)
        line = channels.current(db, tenant, editing=True)
        require(
            line
            and line["state"] == "active"
            and line["worker"] == run.boot
            and ingress.active_boot(db) == run.boot
        )
        grant = from_line(line)
        eligible_grant(grant, min(m.cap, run.runtime.global_limit))
        with store.company(tenant, write=True) as company:
            require(ingress.eligible(store, line, m, company, run.boot))
            member = dict(
                company=m.tenant,
                email=m.email,
                role="operator",
                operators=list(team),
                manager_versions=team,
            )
            desk = Desk(
                company,
                m.tenant,
                m.name,
                team,
                modules=m.entitlements,
                restrictions=heritage.contact_restrictions(store, m.tenant),
                automated=True,
            )
            s = Scope(db, View(replace(m, actor="assistente"), desk, member), line, grant)
            if task:
                validate(s, task, phase)
                if task.source == "assistant":
                    # Its own confirmed booking can promote a provisional card.
                    # Edits in any other transaction still invalidate this job.
                    company.execute(
                        "SELECT set_config('tribel.effect_thread',%s,true)", (task.thread,)
                    )
            require(store.available())
            yield s


def choose(run, tenant, *, epoch=None):
    with scope(run, tenant) as s:
        if epoch and s.line["epoch"] != epoch:
            return None
        db = s.db
        stuck = db.execute(
            """SELECT id,state,source FROM whatsapp_jobs WHERE channel=%s
                    AND state IN ('working','prepared','submitting','unknown')
                    ORDER BY started_at LIMIT 1""",
            (s.line["id"],),
        ).fetchone()
        if stuck:
            if stuck[1] == "prepared" and stuck[2] == "team":
                return ticket(s, current_job(db, stuck[0]))
            return None
        ref = db.execute(
            """SELECT e.thread,max(e.id) FROM whatsapp_entries e
                   JOIN whatsapp_threads t ON e.thread=t.id WHERE e.channel=%s
                   AND actor='peer' AND state='queued' AND e.epoch=%s AND t.mode='auto'
                   GROUP BY e.thread
                   HAVING max(e.recorded_at)<=clock_timestamp()-interval '2 seconds'
                   ORDER BY min(e.recorded_at),min(e.id) LIMIT 1""",
            (s.line["id"], s.line["epoch"]),
        ).fetchone()
        if not ref:
            return None
        thread, leader = ref
        t = inbox.thread(db, thread)
        job = uuid4().hex
        db.execute(
            """INSERT INTO whatsapp_jobs(id,thread,revision,channel,epoch,leader,state,token)
              VALUES(%s,%s,%s,%s,%s,%s,'working',%s)""",
            (job, thread, t["revision"], s.line["id"], s.line["epoch"], leader, uuid4().hex),
        )
        db.execute(
            """UPDATE whatsapp_entries SET state='working',job=%s
               WHERE thread=%s AND actor='peer' AND state='queued' AND epoch=%s""",
            (job, thread, s.line["epoch"]),
        )
        return ticket(s, current_job(db, job))


def scene(s):
    incoming = s.db.execute(
        """SELECT id,body,happened_at,seen_at FROM whatsapp_entries
                WHERE job=%s AND actor='peer' ORDER BY id""",
        (s.job["id"],),
    ).fetchall()
    require(0 < len(incoming) <= 15, "job.context")
    texts = [m[1] for m in incoming]
    require(sum(len(t) for t in texts) <= 8000, "job.context")
    previous = s.db.execute(
        """SELECT actor,body,happened_at,state,id,delivery_evidence_at FROM whatsapp_entries
           WHERE thread=%s AND id<%s AND epoch=%s AND id>%s
           AND state IN ('answered','observed','accepted','sent','delivered','read')
           ORDER BY id DESC LIMIT 16""",
        (s.thread["id"], incoming[0][0], s.job["epoch"], s.thread["history_after"]),
    ).fetchall()
    if language.referral(texts, s.view.company.safeguards):
        raise Blocked("job.sensitive")
    history = [
        dict(author=r[0], message=r[1], at=r[2].isoformat(), status=r[3])
        for r in reversed(previous)
    ]
    confirm = assistant.decision(texts, s.thread["pending"]) is not None
    if confirm:
        require(
            previous
            and previous[0][0] == "assistant"
            and previous[0][3] in ("delivered", "read")
            and previous[0][5]
            and previous[0][2] <= previous[0][5] < min(incoming[0][2], incoming[0][3]),
            "job.unconfirmed",
        )
    return language.snapshot(s.view, s.thread, texts, history), confirm


def preview(s, choice, texts):
    if choice is None:
        with s.db.transaction(force_rollback=True):
            return assistant.accept(s.view, s.thread, s.line["epoch"], texts)
    return assistant.plan(s.view, s.thread, choice, s.line["epoch"])


def finish_review(db, task, reason):
    db.execute(
        """UPDATE whatsapp_jobs SET state='review',reason=%s,
         finished_at=clock_timestamp() WHERE id=%s""",
        (reason, task.job),
    )
    db.execute(
        """UPDATE whatsapp_entries SET state='held' WHERE job=%s
                 AND state IN ('working','prepared')""",
        (task.job,),
    )
    inbox.intervene(db, task.thread, reason)


def fingerprint(snap):
    data = snap.content.copy()
    data["local"] = data["local"][:10]
    data["previous"] = [(r["author"], r["message"]) for r in data["previous"]]
    # References are private, but reassigning a public alias to another
    # visit or person is a change even if the rendered text is identical.
    return assistant.tag(
        [data, snap.visits, snap.visit_versions, snap.workers, snap.projects, snap.services]
    )


def delivery_context(s):
    # After any confirmed operation and consumption of the pending proposal.
    # The conversation revision already covers intervening messages.
    return fingerprint(language.snapshot(s.view, dict(s.thread, pending=None), [], []))


def evidence(s, effect):
    if effect["kind"] == "brief":
        value = s.db.execute(
            "SELECT revision,closed_at IS NOT NULL FROM cases WHERE id=%s", (effect["id"],)
        ).fetchone()
    else:
        value = s.db.execute(
            """SELECT body FROM agenda_records WHERE kind='visits'
                AND id=%s""",
            (effect["id"],),
        ).fetchone()
    require(value, "job.evidence")
    return assistant.tag(value)


def prepare(run, task, frame, choice, tested, body):
    with scope(run, task.tenant, task) as s:
        latest, confirm = scene(s)
        require(
            fingerprint(latest) == fingerprint(frame) and confirm == (choice is None),
            "job.outdated",
        )
        current_time_grant(run, s, task)
        if confirm:
            turn = assistant.accept(s.view, s.thread, task.epoch, latest.content["messages"])
        else:
            turn = assistant.plan(s.view, s.thread, choice, task.epoch)
        require(language.proof(turn) == language.proof(tested), "job.outdated")
        require(turn.route in ("draft", "send"), "job.review")
        effect = turn.effect
        if effect:
            effect = dict(effect, proof=evidence(s, effect))
        proposal = turn.proposal
        if proposal:
            require(
                dict(proposal, deadline=tested.proposal["deadline"]) == tested.proposal,
                "job.outdated",
            )
            proposal = tested.proposal
        draft = turn.route == "draft"
        require(not draft or not effect, "job.draft")
        entry = s.db.execute(
            """INSERT INTO whatsapp_entries(thread,channel,actor,identity,
             happened_at,body,epoch,job,state) VALUES(%s,%s,'assistant',%s,
             clock_timestamp(),%s,%s,%s,%s) RETURNING id""",
            (
                task.thread,
                s.line["id"],
                task.job,
                body,
                task.epoch,
                task.job,
                "draft" if draft else "prepared",
            ),
        ).fetchone()[0]
        s.db.execute("UPDATE whatsapp_threads SET pending=NULL WHERE id=%s", (task.thread,))
        if draft:
            finish_review(s.db, task, turn.reason or "draft")
            return None
        # Classify the verified operation. Never store a copy of the request or
        # infer a category from the outgoing words or the number of model calls.
        if confirm:
            category = "decision"
        elif choice.action in {"say", "clarify", "fact", "price"}:
            category = "information"
        else:
            category = "request"
        s.db.execute(
            """UPDATE whatsapp_jobs SET prepared=%s,state='prepared',
                updated_at=clock_timestamp(),effect=%s,proposal=%s,response_class=%s WHERE id=%s""",
            (
                entry,
                Jsonb(effect) if effect else None,
                Jsonb(proposal) if proposal else None,
                category,
                task.job,
            ),
        )
        # Alternatives and negative results are neither pending offers nor
        # committed effects. Keep the exact query until the last outbound check.
        availability = None
        if not proposal and not effect and choice and choice.action in {"slots", "book", "move"}:
            availability = choice.model_copy(deep=True)
        ready = Prepared(
            task,
            entry,
            assistant.tag(body),
            availability,
            assistant.tag(language.proof(turn)),
            delivery_context(s),
        )
        # The visit and the customer are in this same transaction. Expiry
        # during the write must roll back both, even if proof was valid earlier.
        if effect:
            require(assistant.proposal_valid(s.view, s.thread["pending"]), "job.outdated")
        current_time_grant(run, s, task)
        return ready


def abort(run, task, reason):
    """Only uncommitted work can give way to a newer input from this customer."""
    with run.store.company(task.tenant, write=True) as db:
        row = current_job(db, task.job)
        if not row or row["token"] != task.token or row["state"] not in ("working", "prepared"):
            return
        t = inbox.thread(db, task.thread)
        if (
            task.source == "assistant"
            and reason == "job.changed"
            and not row["effect"]
            and t["mode"] == "auto"
            and db.execute(
                """SELECT 1 FROM whatsapp_entries
                WHERE thread=%s AND state='queued' AND actor='peer' AND epoch=%s
                    AND id>%s""",
                (task.thread, task.epoch, task.leader),
            ).fetchone()
        ):
            db.execute(
                """UPDATE whatsapp_entries SET state='queued',job=NULL
                        WHERE job=%s AND actor='peer' AND state='working'""",
                (task.job,),
            )
            db.execute(
                """UPDATE whatsapp_entries SET state='held'
                        WHERE job=%s AND state='prepared'""",
                (task.job,),
            )
            db.execute(
                """UPDATE whatsapp_jobs SET state='cancelled',reason='newer',
                    finished_at=clock_timestamp() WHERE id=%s""",
                (task.job,),
            )
        else:
            finish_review(db, task, reason)
