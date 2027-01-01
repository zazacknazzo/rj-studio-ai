"""One-use transfer from a durable prepared job to the existing YCloud adapter."""

from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from types import SimpleNamespace

from psycopg.types.json import Jsonb

from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.providers.base import OutboundPermanentError
from rj_studio_ai.providers.ycloud import YCloudAPI, YCloudSender, encode_message
from rj_studio_ai.waha_monthly_budget import period

from . import assistant, authority, channels, effects, inbox, language, queue
from .activation import Blocked, now_ms, require


def message(run, s, task, prepared):
    item = s.db.execute(
        """SELECT body FROM whatsapp_entries WHERE id=%s AND job=%s
                AND channel=%s AND thread=%s AND actor=%s AND state=%s""",
        (s.job["prepared"], task.job, s.line["id"], task.thread, task.source, s.job["state"]),
    ).fetchone()
    require(item and item[0], "delivery.inconsistent")
    if task.source == "assistant":
        require(
            prepared
            and prepared.ticket == task
            and prepared.entry == s.job["prepared"]
            and prepared.digest == assistant.tag(item[0]),
            "delivery.inconsistent",
        )
        if s.job["state"] == "submitting":
            require(queue.delivery_context(s) == prepared.context, "delivery.changed")
        else:
            assistant.person(s.view, s.thread)
        if prepared.availability:
            latest = assistant.plan(s.view, s.thread, prepared.availability, task.epoch)
            require(assistant.tag(language.proof(latest)) == prepared.facts, "delivery.changed")
        if s.job["effect"]:
            require(
                s.job["effect"]["proof"] == queue.evidence(s, s.job["effect"]), "delivery.changed"
            )
        if s.job["proposal"]:
            p = s.job["proposal"]
            refreshed = assistant.plan(
                s.view, s.thread, assistant.Choice.model_validate(p["choice"]), task.epoch
            ).proposal
            require(
                p["deadline"] > now_ms() // 1000
                and refreshed
                and dict(refreshed, deadline=p["deadline"]) == p,
                "delivery.changed",
            )
    keys = channels.secret(run.store, s.line)
    key = effects.identity(run, s, task, "send")
    return OutboundMessage(keys.number, s.thread["peer"], item[0], submission_key=key)


class Submission:
    """A real durable job is mandatory. Preparing alone cannot grant transport access."""

    def __init__(self, run, task, prepared):
        self.run = run
        self.task = task
        self.prepared = prepared
        self.timing = effects.Durations()
        self.accepted_at = None
        self.used = self.started = False
        self.witnessed = None
        self.claim = None
        with queue.scope(run, task.tenant, task, "prepared") as s:
            keys = channels.secret(run.store, s.line)
            self.api = YCloudAPI(keys.api.get_secret_value(), client=run.client)
            self.settings = SimpleNamespace(general_inbound=True, ycloud_waba_id=keys.waba)
            self.expected = message(run, s, task, self.prepared)
            self.grant = s.grant

    @contextmanager
    def submission(self, outbound, wire):
        run, task = self.run, self.task
        require(
            not self.used and outbound == self.expected and wire == encode_message(outbound),
            "delivery.mismatch",
        )
        self.used = True
        with queue.scope(run, task.tenant, task, "prepared") as s:
            require(s.grant == self.grant and message(run, s, task, self.prepared) == outbound)
            claim = authority.Claim(
                "send",
                outbound.submission_key,
                task.participant,
                sha256(wire).hexdigest(),
                0,
                period(now_ms()),
            )
            effects.attempt(s, task, "send", claim)
            s.db.execute(
                """UPDATE whatsapp_entries SET state='submitting',happened_at=clock_timestamp()
                     WHERE id=%s""",
                (s.job["prepared"],),
            )
            s.db.execute(
                """UPDATE whatsapp_jobs SET state='submitting',
                       updated_at=clock_timestamp() WHERE id=%s""",
                (task.job,),
            )
        self.claim = claim
        try:
            with self.timing.measure("authorize_us"):
                run.runtime.consume(self.grant, claim)
        except authority.Denied:
            self.witnessed = False
            raise
        self.witnessed = True
        # Last, short critical section only for sending. A queued takeover,
        # policy edit or opt-out during the independent check must fence this POST.
        with queue.scope(run, task.tenant, task, "submitting") as s:
            require(
                s.grant == self.grant
                and message(run, s, task, self.prepared) == outbound
                and run.store.available(),
                "delivery.changed",
            )
            queue.current_time_grant(run, s, task)
            require(period(now_ms()) == claim.month, "delivery.changed")
            with self.timing.measure("external_us"):
                self.started = True
                yield

    def record(self, result, external):
        task = self.task
        with self.run.store.company(task.tenant, write=True) as db:
            job = queue.current_job(db, task.job)
            require(
                job and job["token"] == task.token and job["state"] == "submitting",
                "delivery.reconcile",
            )
            row = inbox.thread(db, task.thread)
            success = result == "accepted"
            db.execute(
                """UPDATE whatsapp_entries SET state=%s,external_id=%s,
                      outcome_at=clock_timestamp() WHERE id=%s""",
                ("held" if result == "not_started" else result, external, job["prepared"]),
            )
            db.execute(
                """UPDATE whatsapp_jobs SET state=%s,reason=%s,accepted_at=%s,
                     finished_at=clock_timestamp()
                     WHERE id=%s""",
                (
                    {"accepted": "sent", "not_started": "cancelled"}.get(result, result),
                    None if success else "delivery." + result,
                    self.accepted_at if success else None,
                    task.job,
                ),
            )
            db.execute(
                """UPDATE whatsapp_entries SET state=%s
                  WHERE job=%s AND state='working' AND actor='peer'""",
                ("answered" if success else "held", task.job),
            )
            if success:
                if row["revision"] == job["revision"] and row["mode"] == "auto":
                    proposal = job["proposal"]
                    db.execute(
                        """UPDATE whatsapp_threads SET pending=%s,
                      updated_at=clock_timestamp(),revision=revision+1 WHERE id=%s""",
                        (Jsonb(proposal) if proposal else None, task.thread),
                    )
                inbox.reconcile_receipts(db, job["channel"], row["peer"], external)
            else:
                inbox.intervene(db, task.thread, "delivery." + result)
        effects.proof(
            self.run,
            task.tenant,
            self.claim,
            result,
            external,
            None if result == "unknown" else 0,
            timing=self.timing,
            witnessed=self.witnessed,
            grant=self.grant,
        )


def submit(run, task, prepared=None):
    tx = Submission(run, task, prepared)
    result = "unknown"
    external = None
    try:
        sender = YCloudSender(tx.api, store=tx)
        accepted = sender.send(tx.expected, timeout_seconds=4)
        tx.accepted_at = datetime.now(UTC)
        external = accepted.provider_message_id
        result = "accepted"
    except OutboundPermanentError:
        result = "rejected"
    finally:
        if tx.claim:
            tx.record(result if tx.started else "not_started", external)
    if result != "accepted":
        raise Blocked("delivery." + result)
    return result
