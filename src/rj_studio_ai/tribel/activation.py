"""A channel needs a fresh owner request and a matching independent operator grant."""

import fcntl
import os
import time
from contextlib import ExitStack
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from rj_studio_ai.providers.ycloud import YCloudAPI
from rj_studio_ai.ycloud_policy import PRICE_REVIEW, REVIEW_AT

from . import authority, business, channels, heritage, inbox, ingress, lab, observe


class Blocked(RuntimeError):
    """A named operational fence. Do not include account contents in errors."""


def require(ok, code="channel.closed"):
    if not ok:
        raise Blocked(code)


def now_ms():
    return time.time_ns() // 1_000_000


def eligible_grant(grant, maximum):
    now = now_ms()
    require(
        REVIEW_AT
        <= now
        < grant.expires_ms
        <= min(PRICE_REVIEW["valid_until"], now + 31 * 86400000),
        "channel.period",
    )
    require(
        type(grant.cap) is int
        and 0 < grant.cap <= maximum
        and all(type(x) is int and 0 < x <= 1_000_000 for x in (grant.calls, grant.sends)),
        "channel.limit",
    )


def candidate(store, db, tenant, worker=None):
    member = ingress.context(db, tenant)
    require(member and member.state == "active")
    row = channels.current(db, tenant, editing=True)
    require(not store.draining(), "channel.closed")
    require(
        row
        and row["state"] == "requested"
        and row["verified_at"]
        and member.revision == row["tenant_revision"]
        and row["cap"] == member.cap
        and row["requested_at"] > datetime.now(UTC) - timedelta(hours=24)
    )
    boot = ingress.active_boot(db)
    require(boot and boot == row["worker"] and (worker is None or worker == boot))
    require(
        not db.execute(
            """SELECT 1 FROM model_costs
                 WHERE tenant=%s AND settled IS NULL LIMIT 1""",
            (tenant,),
        ).fetchone(),
        "model.pending",
    )
    with store.company(tenant) as company:
        require(not heritage.ambiguous(company, row["id"]), "channel.history")
        cfg = business.current(company)
        require(
            business.checked(cfg, member)
            and cfg["revision"] == row["config_revision"]
            and channels.policy(store, member, row, cfg, boot) == row["policy"]
        )
        require(
            not company.execute("""SELECT 1 FROM whatsapp_jobs
            WHERE state IN ('working','prepared','submitting','unknown')
            UNION ALL SELECT 1 FROM whatsapp_attempts
            WHERE settled_at IS NULL LIMIT 1""").fetchone(),
            "channel.pending",
        )
    return row


def covered(store, db, tenant):
    """Require recovery unless the witnessed pilot expressly accepted the risk."""
    from . import pilot_exception

    if pilot_exception.verify(store, db, tenant, releasing=False):
        return
    records = {
        r["component"]: r
        for r in observe.snapshot(db, store, attestation=True)
        if r["component"] in ("backup", "restore") and r["health"] == "ok"
    }
    require(len(records) == 2, "custody.unproven")
    timepoint = min(datetime.fromisoformat(row["metrics"]["started"]) for row in records.values())
    fingerprint = store.digest("custody.company", tenant)
    require(
        all(fingerprint in row["metrics"]["coverage"] for row in records.values())
        and db.execute(
            "SELECT 1 FROM tenants WHERE id=%s AND provisioned_at<=%s", (tenant, timepoint)
        ).fetchone(),
        "custody.missing_business",
    )


def request_packet(store, tenant, *, expires_ms, cap, sends, calls):
    """Safe to carry to a separate workstation. No private key on the web host."""
    with store.control() as db:
        row = candidate(store, db, tenant)
        grant = authority.Grant(
            tenant, row["id"], row["epoch"], row["policy"], expires_ms, cap, sends, calls
        )
        eligible_grant(grant, row["cap"])
        return dict(installation=store.instance, grant=asdict(grant))


def authorize(operator, packet, *, revision):
    require(type(operator) is authority.Operator and packet["installation"] == operator.instance)
    grant = authority.Grant(**packet["grant"])
    eligible_grant(grant, 10_000_000_000_000)
    state = operator.command(grant.tenant, "status")
    require(
        state["revision"] == revision and not state["pending"] and not state["active"],
        "authority.pending",
    )
    return operator.approve(grant, revision)


def from_line(row):
    return authority.Grant(
        row["tenant"],
        row["id"],
        row["epoch"],
        row["policy"],
        round(row["expires_at"].timestamp() * 1000),
        row["cap"],
        row["sends"],
        row["calls"],
    )


def pause(db, tenant, code, epoch=None):
    row = db.execute(
        """UPDATE channels SET state='paused',wake_at=NULL,
                 revision=revision+1 WHERE tenant=%s AND state IN ('requested','active')
                 AND (%s::text IS NULL OR epoch=%s) RETURNING *""",
        (tenant, epoch, epoch),
    ).fetchone()
    if row:
        channels.audit(db, "worker", row, code)
        observe.signal(db, code, tenant=tenant)
    return bool(row)


def recover_paused(store, reason):
    failed = 0
    with store.control() as db:
        rows = db.execute("""SELECT id,tenant FROM channels WHERE state='paused' AND
                     epoch IS NOT NULL""").fetchall()
    for r in rows:
        try:
            with store.company(r["tenant"], write=True) as db:
                inbox.hold_queue(db, r, reason, recover=True)
        except Exception:
            failed += 1
            with store.control() as db:
                observe.signal(db, "database.unavailable", tenant=r["tenant"])
    return failed


def retire_epochs(store, remote, limit):
    with store.control() as db:
        queue = db.execute(
            """UPDATE revocations SET last_attempt=clock_timestamp()
                 WHERE epoch IN (SELECT epoch FROM revocations WHERE handled_at IS NULL
                 ORDER BY last_attempt NULLS FIRST,queued_at LIMIT %s FOR UPDATE SKIP LOCKED)
                 RETURNING tenant,channel,epoch""",
            (limit,),
        ).fetchall()
    count = 0
    for r in queue:
        try:
            proof = remote.command(r["tenant"], "retire", epoch=r["epoch"])
            require(proof.get("retired") == r["epoch"])
        except (authority.Unavailable, Blocked):
            with store.control() as db:
                observe.signal(db, "authority.revocation", tenant=r["tenant"])
            continue
        with store.control() as db:
            line = channels.current(db, r["tenant"], editing=True)
            if (
                line
                and line["state"] == "paused"
                and line["epoch"] == r["epoch"]
                and not channels.retain(store, db, line)
            ):
                continue
            db.execute(
                """UPDATE revocations SET handled_at=clock_timestamp()
                      WHERE epoch=%s""",
                (r["epoch"],),
            )
            waiting = db.execute(
                """SELECT 1 FROM revocations WHERE tenant=%s
                      AND handled_at IS NULL""",
                (r["tenant"],),
            ).fetchone()
            observe.signal(db, "authority.revocation", tenant=r["tenant"], issue=bool(waiting))
        count += 1
    return count


def finish_drain(store, remote):
    """Finish only retirements and holding. Never create a worker lease or send."""
    from .storage import private

    require(type(remote) is authority.Runtime and remote.instance == store.instance)
    store.verify("control")
    with (
        store.serving(),
        os.fdopen(os.open(store.root / "db-control", os.O_NOFOLLOW | os.O_RDONLY), "rb") as lock,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(os.path.samestat(os.fstat(lock.fileno()), (store.root / "db-control").stat()))
        require(store.draining() and private(store.root / "DRAIN") == b"pausing\n")
        with store.control() as db:
            require(
                not db.execute(
                    "SELECT 1 FROM channels WHERE state IN ('active','requested') LIMIT 1"
                ).fetchone()
            )
            # Remove a heartbeat that might have survived an unclean process exit.
            db.execute("DELETE FROM dispatch_boot")
            observe.heartbeat(db, "worker", "stopped", {})
        failed = recover_paused(store, "channel.closed")
        completed = retire_epochs(store, remote, 100)
        with store.control() as db:
            left = db.execute(
                "SELECT count(*) AS n FROM revocations WHERE handled_at IS NULL"
            ).fetchone()["n"]
        return dict(retired=completed, retirements=left, unavailable=failed)


class Run:
    """Single dispatcher per installation. Restarts fence all old epochs."""

    def __init__(self, store, runtime, *, client=None):
        require(type(runtime) is authority.Runtime and runtime.instance == store.instance)
        self.lab = runtime.url.endswith(".test/v7")
        require(self.lab == (client is not None), "authority.environment")
        self.client = lab.accounts(client)
        self.store = store
        self.runtime = runtime
        self.boot = uuid4().hex
        self._service = ExitStack()
        self._lock = None

    def __enter__(self):
        require(self._lock is None)
        # Lock an immutable per-installation inode so the worker can use a
        # read-only mount. The global maintenance lease uses "initialized".
        self.store.verify("control")
        self._lock = os.fdopen(
            os.open(self.store.root / "db-control", os.O_NOFOLLOW | os.O_RDONLY), "rb"
        )
        try:
            self._service.enter_context(self.store.serving())
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Drain any request using the previous lease before scanning
            # channels. During recovery no new owner request can acquire it.
            with self.store.control() as db:
                db.execute("DELETE FROM dispatch_boot")
                observe.heartbeat(db, "worker", "degraded", {"recovering": True})
            with self.store.control() as db:
                for r in db.execute(
                    "SELECT tenant FROM channels WHERE state IN ('requested','active')"
                ):
                    pause(db, r["tenant"], "worker.restarted")
            self.recover()
            with self.store.control() as db:
                db.execute(
                    "INSERT INTO dispatch_boot(id,seen_at) VALUES (%s,clock_timestamp())",
                    (self.boot,),
                )
                observe.heartbeat(db, "worker", "ok", {})
            return self
        except BaseException:
            self.close()
            raise

    def recover(self):
        return recover_paused(self.store, "worker.restarted")

    def beat(self, metrics=None):
        require(self._lock and not self._lock.closed)
        with self.store.control() as db:
            require(
                db.execute(
                    """UPDATE dispatch_boot SET seen_at=clock_timestamp()
                WHERE id=%s AND seen_at>now()-interval '60 seconds' RETURNING 1""",
                    (self.boot,),
                ).fetchone(),
                "worker.stale",
            )
            observe.heartbeat(db, "worker", "ok", metrics or {})

    def close(self):
        try:
            self._finish()
        finally:
            self._service.close()

    def _finish(self):
        if self._lock:
            try:
                if self.store.available():
                    with self.store.control() as db:
                        if db.execute(
                            "DELETE FROM dispatch_boot WHERE id=%s RETURNING 1", (self.boot,)
                        ).fetchone():
                            db.execute(
                                """UPDATE channels SET state='paused',revision=revision+1,
                                 wake_at=NULL WHERE worker=%s
                                 AND state IN ('requested','active')""",
                                (self.boot,),
                            )
                            observe.heartbeat(db, "worker", "stopped", {})
            finally:
                self._lock.close()
                self._lock = None

    def __exit__(self, *_):
        self.close()

    def flush_revocations(self, limit=4):
        return retire_epochs(self.store, self.runtime, limit)

    def mirror_stops(self, key):
        with self.store.company(key) as db:
            stops = db.execute("""SELECT participant FROM whatsapp_stops
                          WHERE NOT witnessed ORDER BY stopped_at LIMIT 100""").fetchall()
        for (participant,) in stops:
            self.runtime.command(key, "stop", participant=participant)
            with self.store.company(key, write=True) as db:
                db.execute(
                    """UPDATE whatsapp_stops SET witnessed=true
                           WHERE participant=%s""",
                    (participant,),
                )
        return len(stops)

    def activate(self, key):
        require(self._lock and not self._lock.closed)
        with self.store.control() as db:
            row = candidate(self.store, db, key, self.boot)
            if not self.lab:
                covered(self.store, db, key)
        state = self.runtime.command(key, "status")
        if not state["active"] or state["epoch"] != row["epoch"]:
            return False
        require(
            not state["pending"]
            and state["channel"] == row["id"]
            and state["policy"] == row["policy"],
            "channel.policy",
        )
        grant = authority.Grant(
            key,
            row["id"],
            row["epoch"],
            row["policy"],
            state["until"],
            state["cap"],
            state["sends"],
            state["calls"],
        )
        eligible_grant(grant, min(row["cap"], self.runtime.global_limit))
        keys = channels.secret(self.store, row)
        try:
            YCloudAPI(keys.api.get_secret_value(), client=self.client).account(
                keys.number, keys.waba
            )
        except Exception:
            raise Blocked("channel.verification") from None
        self.mirror_stops(key)
        fresh = self.runtime.command(key, "status")
        require(
            fresh["active"]
            and not fresh["pending"]
            and all(
                fresh.get(k) == state[k]
                for k in (
                    "revision",
                    "epoch",
                    "channel",
                    "policy",
                    "until",
                    "cap",
                    "sends",
                    "calls",
                )
            ),
            "channel.policy",
        )
        with self.store.control() as db:
            other = candidate(self.store, db, key, self.boot)
            if not self.lab:
                covered(self.store, db, key)
            require(row["id"] == other["id"] and row["revision"] == other["revision"])
            with self.store.company(key, write=True) as company:
                if company.execute("""SELECT 1 FROM whatsapp_stops
                         WHERE NOT witnessed LIMIT 1""").fetchone():
                    # Each pass is bounded. Keep the channel closed and recheck
                    # account, consent and authority before the next batch.
                    db.execute(
                        """UPDATE channels SET wake_at=clock_timestamp()
                           WHERE id=%s AND state='requested' AND epoch=%s""",
                        (row["id"], row["epoch"]),
                    )
                    return False
                inbox.hold_queue(company, row, "channel.replacement")
            eligible_grant(grant, min(row["cap"], self.runtime.global_limit))
            if not self.lab:
                covered(self.store, db, key)
            active = db.execute(
                """UPDATE channels SET state='active',expires_at=%s,
                 activated_at=clock_timestamp(),revision=revision+1,wake_at=NULL,
                 last_verified=clock_timestamp(),last_scan=clock_timestamp(),
                 calls=%s,sends=%s,cap=%s,authority_revision=%s WHERE id=%s RETURNING *""",
                (
                    datetime.fromtimestamp(grant.expires_ms / 1000, UTC),
                    grant.calls,
                    grant.sends,
                    grant.cap,
                    state["revision"],
                    row["id"],
                ),
            ).fetchone()
            channels.audit(db, "worker", active, "active")
            for issue in (
                "authority.unavailable",
                "channel.verification",
                "worker.restarted",
                "channel.period",
                "channel.closed",
                "custody.unproven",
                "custody.missing_business",
                "channel.policy",
                "channel.history",
                "worker.failure",
            ):
                observe.signal(db, issue, tenant=key, issue=False)
        return True
