"""Reserve in microBRL before a provider call. An unproven amount stays committed."""

import re
from dataclasses import dataclass
from datetime import date
from uuid import uuid4

from fastapi import HTTPException

from rj_studio_ai.waha_monthly_budget import MODEL, microbrl, reservation_cost
from rj_studio_ai.ycloud_policy import PRICE_REVIEW, REVIEW_AT
from rj_studio_ai.ycloud_usage import USAGE_PROFILE, confirmed_usage, usage_cost

from .storage import event


class Closed(RuntimeError):
    """No authority to spend. Never retry a possibly started operation."""


@dataclass(frozen=True)
class Hold:
    id: str
    tenant: str
    operation: str
    month: date
    maximum: int
    input_ceiling: int
    output_ceiling: int
    tariff: str
    channel: str


def reserve(
    db, tenant, revision, channel, operation, *, purpose, inputs, outputs, ceiling, global_limit
):
    """Internal only. Caller must also obtain the independent authority's grant."""
    if (
        purpose not in {"understand", "review", "answer", "suggest"}
        or not re.fullmatch(r"[a-f0-9]{64}", operation)
        or not re.fullmatch(r"[a-f0-9]{32}", channel)
        or type(inputs) is not int
        or not 1 <= inputs <= 128000
        or type(outputs) is not int
        or not 1 <= outputs <= 8192
        or type(ceiling) is not int
        or type(global_limit) is not int
    ):
        raise Closed("model.configuration")
    company = db.execute(
        """SELECT least(p.cap_microbrl,(SELECT cap FROM origin_imports WHERE tenant=t.id))
               AS cap_microbrl FROM tenants t JOIN plans p ON t.plan=p.code
        JOIN verticals v ON v.code=t.vertical JOIN channels c ON c.tenant=t.id
        WHERE c.id=%s AND c.state='active' AND c.tenant_revision=t.effective_revision
        AND c.verified_at IS NOT NULL AND c.activated_at<=clock_timestamp()
        AND c.expires_at>clock_timestamp() AND t.id=%s AND t.effective_revision=%s
        AND t.state='active' AND p.enabled AND v.enabled AND 'inbox'=ANY(p.modules)
        AND 'inbox'=ANY(v.modules) FOR SHARE OF t,p,v,c""",
        (channel, tenant, revision),
    ).fetchone()
    if not company:
        raise Closed("model.not_authorized")
    # Protect remaining balances even across processes. Do not hold over network I/O.
    db.execute("SELECT pg_advisory_xact_lock(722108)")
    bounds = db.execute("""SELECT date_trunc('month',clock_timestamp() AT TIME ZONE
                       'America/Sao_Paulo')::date AS month,
              floor(extract(epoch FROM clock_timestamp())*1000)::bigint AS stamp,
              greatest((SELECT max(month) FROM model_reservations),
                       (SELECT max(period) FROM origin_imports)) AS last""").fetchone()
    if not REVIEW_AT <= bounds["stamp"] < PRICE_REVIEW["valid_until"]:
        raise Closed("model.review")
    month = bounds["month"]
    if bounds["last"] and bounds["last"] > month:
        raise Closed("model.clock")
    if db.execute(
        "SELECT 1 FROM model_reservations WHERE tenant=%s AND operation=%s", (tenant, operation)
    ).fetchone():
        raise Closed("model.used")
    if db.execute(
        """SELECT 1 FROM model_costs WHERE tenant=%s AND settled IS NULL AND
             (outcome='unknown' OR created_at<now()-interval '2 minutes') LIMIT 1""",
        (tenant,),
    ).fetchone():
        raise Closed("model.unknown")
    totals = db.execute(
        """SELECT coalesce(sum(committed),0) AS total,
             coalesce(sum(committed) FILTER(WHERE tenant=%s),0) AS business
             FROM (SELECT tenant,month,committed FROM model_costs
                   UNION ALL SELECT tenant,period,used FROM origin_imports) balance
             WHERE month=%s""",
        (tenant, month),
    ).fetchone()
    maximum = microbrl(reservation_cost(inputs, outputs))
    if (
        totals["business"] + maximum > min(company["cap_microbrl"], ceiling)
        or totals["total"] + maximum > global_limit
    ):
        raise Closed("model.budget")
    hold = Hold(
        uuid4().hex, tenant, operation, month, maximum, inputs, outputs, USAGE_PROFILE, channel
    )
    db.execute(
        """INSERT INTO model_reservations(id,tenant,operation,channel,purpose,model,
                    tariff,month,input_ceiling,output_ceiling,max_microbrl)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            hold.id,
            tenant,
            operation,
            channel,
            purpose,
            MODEL,
            USAGE_PROFILE,
            month,
            inputs,
            outputs,
            maximum,
        ),
    )
    return hold


def evaluate(hold, metric, *, not_started=False):
    if not_started and metric is None:
        return ("not_started", 0, None, None)
    try:
        if hold.tariff != USAGE_PROFILE:
            raise ValueError()
        usage = confirmed_usage(metric)
        amount = usage_cost(
            usage,
            profile=hold.tariff,
            input_bound=hold.input_ceiling,
            output_bound=hold.output_ceiling,
        )
        if amount > hold.maximum:
            raise ValueError()
        outcome = "ok" if metric.outcome == "success" and not metric.error_code else "failed"
        return outcome, amount, usage["input_tokens"], usage["output_tokens"]
    except (ValueError, TypeError, AttributeError):
        return ("unknown", None, None, None)


def settle(db, hold, metric, elapsed, *, not_started=False):
    # The reservation itself is immutable. Use a scoped advisory lock to
    # serialize duplicate receipts without granting UPDATE on the ledger.
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,724))", (hold.id,))
    row = db.execute(
        """SELECT tenant,operation,month,max_microbrl,input_ceiling,output_ceiling,tariff,channel
             FROM model_reservations WHERE id=%s""",
        (hold.id,),
    ).fetchone()
    if (
        not row
        or Hold(
            hold.id,
            row["tenant"],
            row["operation"],
            row["month"],
            row["max_microbrl"],
            row["input_ceiling"],
            row["output_ceiling"],
            row["tariff"],
            row["channel"],
        )
        != hold
    ):
        raise Closed("model.mismatch")
    outcome, amount, inputs, outputs = evaluate(hold, metric, not_started=not_started)
    existing = db.execute(
        """SELECT outcome,cost_microbrl,tokens_in,tokens_out FROM model_results
                         WHERE id=%s""",
        (hold.id,),
    ).fetchone()
    if existing:
        if (
            existing["outcome"],
            existing["cost_microbrl"],
            existing["tokens_in"],
            existing["tokens_out"],
        ) != (outcome, amount, inputs, outputs):
            raise Closed("model.conflict")
        return amount
    db.execute(
        """INSERT INTO model_results(id,outcome,cost_microbrl,elapsed_ms,tokens_in,tokens_out)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
        (hold.id, outcome, amount, max(0, min(int(elapsed), 2147483647)), inputs, outputs),
    )
    if amount is None:
        event(db, "worker", "model.unknown", tenant=hold.tenant, target=hold.id)
    return amount


def reconcile(db, hold_id, tenant, microbrl, actor):
    """Operator-only after matching independent evidence, no repeated provider call."""
    record = db.execute(
        """SELECT max_microbrl,settled,outcome FROM model_costs
                WHERE id=%s AND tenant=%s""",
        (hold_id, tenant),
    ).fetchone()
    if (
        not record
        or record["outcome"] != "unknown"
        or record["settled"] is not None
        or type(microbrl) is not int
        or not 0 <= microbrl <= record["max_microbrl"]
    ):
        raise HTTPException(409, "Confira o recibo pendente.")
    db.execute(
        """INSERT INTO model_adjustments(id,cost_microbrl,actor) VALUES (%s,%s,%s)""",
        (hold_id, microbrl, actor),
    )
    event(db, actor, "model.reconciled", tenant=tenant, target=hold_id)


def stats(db, tenant=None):
    return db.execute(
        """SELECT tenant,month,model,tariff,count(*) AS reservations,
             count(*) FILTER(WHERE outcome NOT IN ('pending','not_started')) AS calls,
             count(*) FILTER(WHERE outcome='not_started') AS not_started,
             count(*) FILTER(WHERE outcome='ok') AS successes,
             count(*) FILTER(WHERE outcome='failed') AS failures,
             count(*) FILTER(WHERE settled IS NULL) AS waiting,
             sum(max_microbrl) AS reserved_microbrl,
             coalesce(sum(settled),0) AS settled_microbrl,
             sum(committed) AS committed_microbrl,
             sum(tokens_in) AS inputs,sum(tokens_out) AS outputs,
             percentile_disc(0.95) WITHIN GROUP(ORDER BY elapsed_ms)
                  FILTER(WHERE outcome='ok') AS p95_ms
         FROM model_costs WHERE (%s::text IS NULL OR tenant=%s) AND
              month=date_trunc('month',now() AT TIME ZONE 'America/Sao_Paulo')::date
         GROUP BY tenant,month,model,tariff
         UNION ALL
         SELECT tenant, period,'Saldo anterior','Canal anterior',0,0,0,0,0,0,
                  used,estimated,used,NULL,NULL,NULL FROM origin_imports
         WHERE used>0 AND (%s::text IS NULL OR tenant=%s)
           AND period=date_trunc('month',now() AT TIME ZONE 'America/Sao_Paulo')::date
         ORDER BY tenant,model""",
        (tenant, tenant, tenant, tenant),
    ).fetchall()
