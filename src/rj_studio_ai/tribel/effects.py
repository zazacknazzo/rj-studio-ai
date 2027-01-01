"""Reserve before I/O. Reconciliation may repeat a proof, never the effect."""

import time
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.luna_finance import _input_bound
from rj_studio_ai.waha_monthly_budget import period

from . import authority, costs, language, queue
from .activation import Blocked, now_ms, require


@dataclass
class Durations:
    """Elapsed times only. No text, destination, request ID or provider credentials."""

    authorize_us: int | None = None
    external_us: int | None = None
    settle_us: int | None = None

    @contextmanager
    def measure(self, field):
        start = time.monotonic_ns()
        try:
            yield
        finally:
            setattr(self, field, max(0, time.monotonic_ns() - start) // 1000)


def identity(run, s, task, phase):
    return run.store.digest(
        "effect.v7",
        canonical([task.tenant, s.line["phone_key"], task.participant, task.identity, phase]),
    )


def attempt(s, task, phase, claim, hold=None):
    s.db.execute(
        """INSERT INTO whatsapp_attempts(id,job,kind,phase,wire,participant,
        amount,period,hold) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            claim.identity,
            task.job,
            claim.kind,
            phase,
            claim.wire,
            task.participant,
            claim.cost,
            claim.month,
            hold.id if hold else None,
        ),
    )


def proof(run, tenant, claim, outcome, detail, amount, *, timing, witnessed=True, grant=None):
    receipt = run.store.digest("effect-receipt", canonical([claim.args(), outcome, detail, amount]))
    with run.store.company(tenant, write=True) as db:
        require(
            db.execute(
                """UPDATE whatsapp_attempts SET receipt=%s,evidence=%s,charged=%s,
                     authorize_us=%s,external_us=%s
                  WHERE id=%s AND participant=%s AND wire=%s AND receipt IS NULL RETURNING id""",
                (
                    receipt,
                    outcome,
                    amount,
                    timing.authorize_us,
                    timing.external_us,
                    claim.identity,
                    claim.participant,
                    claim.wire,
                ),
            ).fetchone(),
            "effect.receipt",
        )
    if amount is None:
        raise Blocked("effect.unknown")
    if witnessed is None:
        # A signed refusal is final. A lost response is not a refusal.
        return
    if witnessed:
        with timing.measure("settle_us"):
            run.runtime.settle(grant, claim, receipt, amount)
    with run.store.company(tenant, write=True) as db:
        db.execute(
            """UPDATE whatsapp_attempts SET settled_at=clock_timestamp(),settle_us=%s
                 WHERE id=%s AND receipt=%s""",
            (timing.settle_us, claim.identity, receipt),
        )


def model(run, task, provider, phase, wire):
    require(phase in {"understand", "answer", "review"}, "model.configuration")
    with queue.scope(run, task.tenant, task) as s:
        key = identity(run, s, task, phase)
        cfg = s.grant
        words = _input_bound(wire)
        require(words <= language.MAX_INPUT, "model.context")
        hold = costs.reserve(
            s.control,
            task.tenant,
            s.view.company.revision,
            s.line["id"],
            key,
            purpose=phase,
            inputs=words,
            outputs=wire["max_output_tokens"],
            ceiling=cfg.cap,
            global_limit=run.runtime.global_limit,
        )
        claim = authority.Claim(
            "model",
            key,
            task.participant,
            sha256(canonical(wire).encode()).hexdigest(),
            hold.maximum,
            hold.month.strftime("%Y-%m"),
        )
        attempt(s, task, phase, claim, hold)
    witnessed = None
    started = False
    metric = None
    content = None
    timing = Durations()
    before = time.monotonic()
    try:
        with timing.measure("authorize_us"):
            run.runtime.consume(cfg, claim)
        witnessed = True
        with queue.scope(run, task.tenant, task) as current:
            require(current.grant == cfg and claim.month == period(now_ms()))
        # Release every lease, transaction and advisory lock before inference.
        queue.current_time_grant(run, current, task)
        require(claim.month == period(now_ms()), "model.clock")
        started = True
        with timing.measure("external_us"):
            content, metric = provider.infer(wire, remaining_budget=35)
    except authority.Denied:
        witnessed = False
        raise
    except GenerationFailure as e:
        metric = e.metric
    finally:
        elapsed = max(0, round((time.monotonic() - before) * 1000))
        with run.store.control() as db:
            amount = costs.settle(db, hold, metric, elapsed, not_started=not started)
        outcome, _, inputs, outputs = costs.evaluate(hold, metric, not_started=not started)
        proof(
            run,
            task.tenant,
            claim,
            outcome,
            [inputs, outputs],
            amount,
            timing=timing,
            witnessed=witnessed,
            grant=cfg,
        )
    require(content is not None and outcome == "ok", "model.interrupted")
    return content
