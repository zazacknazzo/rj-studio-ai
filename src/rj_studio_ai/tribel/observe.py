"""Synthetic-safe aggregate health. Never copy operational content to the directory."""

import os
from datetime import datetime
from shutil import disk_usage
from uuid import uuid4

from fastapi import Request
from psycopg.errors import LockNotAvailable
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from rj_studio_ai.ycloud_policy import PRICE_REVIEW

from . import auth, billing, costs, metrics
from .desk import open_view


def signal(db, code, *, tenant=None, issue=True, level="critical"):
    if not issue:
        db.execute(
            """UPDATE incidents SET resolved_at=clock_timestamp()
            WHERE tenant IS NOT DISTINCT FROM %s AND code=%s AND resolved_at IS NULL""",
            (tenant, code),
        )
        return
    db.execute(
        """INSERT INTO incidents(id,tenant,code,level,last_seen)
        VALUES (%s,%s,%s,%s,clock_timestamp())
        ON CONFLICT (coalesce(tenant,''),code) WHERE resolved_at IS NULL
        DO UPDATE SET last_seen=greatest(incidents.last_seen,clock_timestamp()),
                      occurrences=incidents.occurrences+1,
                      level=excluded.level""",
        (uuid4().hex, tenant, code, level),
    )


def totals(db):
    """Monthly scheduled visits by local day, stock measures for CRM and workload."""
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute("""WITH moment AS (
            SELECT date_trunc('month',now() AT TIME ZONE zone)::date AS month,
                   (now() AT TIME ZONE zone)::date AS today FROM agenda_control
          ), bookings AS (
            SELECT id, body->>'customer' AS customer, body->>'day' AS day
            FROM agenda_records, moment
            WHERE kind='visits' AND body->>'status' NOT IN ('missed','cancelled')
              AND (body->>'day')::date>=month
              AND (body->>'day')::date<month+interval '1 month'
          ), leads AS (
            SELECT body->>'visit' AS visit FROM crm_leads WHERE
              NOT coalesce((body->>'superseded')::boolean,false)
              AND NOT coalesce((body->>'withdrawn')::boolean,false)
          )
          SELECT transaction_timestamp() AS observed_at, month, today,
            coalesce((SELECT jsonb_object_agg(day, n) FROM
                 (SELECT day, count(*) AS n FROM bookings GROUP BY day) days),
                 '{}'::jsonb) AS visits_by_day,
            (SELECT count(*) FROM agenda_records WHERE kind='customers')
             +(SELECT count(*) FROM crm_contacts) AS contacts,
            (SELECT count(*) FROM conversations) AS conversations,
            (SELECT count(*) FROM bookings) AS visits,
            (SELECT count(*) FROM leads) AS opportunities,
            (SELECT count(*) FROM leads JOIN bookings ON bookings.id=leads.visit) AS conversions,
            (SELECT count(*) FROM cases WHERE closed_at IS NULL) AS requests,
            (SELECT count(*) FROM care_tasks WHERE body->>'status'='open') AS open_tasks,
            pg_database_size(current_database()) AS storage_bytes
            FROM moment""").fetchone()


def scan_business(store, key):
    try:
        with store.control() as db:
            # Serialize only observers of this business. Acquire before
            # opening the repeatable-read snapshot and hold until publication.
            db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,728))", (key,))
            return _scan(store, key, db)
    except LockNotAvailable:
        return False


def _scan(store, key, db):
    try:
        with store.company(key) as source:
            data = totals(source)
            service = metrics.service(source)
            data["service"] = Jsonb(service)
            clear = source.execute("""SELECT NOT EXISTS(
                SELECT FROM whatsapp_attempts WHERE settled_at IS NULL)
                """).fetchone()[0]
    except Exception:
        signal(db, "database.unavailable", tenant=key)
        return False
    updated = db.execute(
        """INSERT INTO statistics AS s(tenant,observed_at,month,contacts,conversations,
                   visits,opportunities,conversions,requests,open_tasks,storage_bytes,service)
          VALUES (%(id)s,%(observed_at)s,%(month)s,%(contacts)s,%(conversations)s,%(visits)s,
              %(opportunities)s,%(conversions)s,%(requests)s,%(open_tasks)s,%(storage_bytes)s,%(service)s)
          ON CONFLICT(tenant) DO UPDATE SET observed_at=excluded.observed_at,month=excluded.month,
            contacts=excluded.contacts,conversations=excluded.conversations,visits=excluded.visits,
            opportunities=excluded.opportunities,conversions=excluded.conversions,
            requests=excluded.requests,open_tasks=excluded.open_tasks,
            storage_bytes=excluded.storage_bytes,service=excluded.service
            WHERE s.observed_at<=excluded.observed_at""",
        data | {"id": key},
    )
    # A slower, older scan cannot close a more recent queue incident.
    if not updated.rowcount:
        return True
    # Operations outside this scan can signal either incident while
    # the snapshot is open. Only resolve evidence visible before it.
    db.execute(
        """UPDATE incidents SET resolved_at=clock_timestamp()
             WHERE tenant=%s AND resolved_at IS NULL AND last_seen<=%s
               AND (code='database.unavailable' OR (%s AND code='effect.unknown'))""",
        (key, data["observed_at"], clear),
    )
    for code, issue in (
        ("delivery.conflict", service["conflicts"] > 0),
        ("delivery.uncertain", service["uncertain"] > 0),
        ("effect.pending", service["unsettled"] > 0),
        ("queue.delayed", service["late"] > 0),
    ):
        signal(db, code, tenant=key, issue=issue)
    signal(
        db,
        "queue.pressure",
        tenant=key,
        level="warning",
        issue=service["pressure"] and not service["late"],
    )
    signal(
        db,
        "service.slow",
        tenant=key,
        level="warning",
        # P95 is the first duration covering at least 95% of the sample.
        # The rounded millisecond display cannot establish that 8s was missed.
        issue=service["sample"] >= 20
        and 100 * service["under_eight_seconds"] < 95 * service["sample"],
    )
    return True


def heartbeat(db, component, state, metrics):
    db.execute(
        """INSERT INTO heartbeat(component,health,metrics) VALUES(%s,%s,%s)
                 ON CONFLICT(component) DO UPDATE SET observed_at=now(),
                    health=excluded.health,metrics=excluded.metrics""",
        (component, state, Jsonb(metrics)),
    )


def coverage_gaps(db, store, records):
    expected = {
        store.digest("custody.company", item["id"]): item["provisioned_at"]
        for item in db.execute("SELECT id,provisioned_at FROM tenants WHERE state<>'pending'")
    }
    for name in ("backup", "restore"):
        record = records.get(name, {})
        missing = 0
        if record.get("health") == "ok":
            proofs = set(record["metrics"]["coverage"])
            start = datetime.fromisoformat(record["metrics"]["started"])
            missing = sum(
                1 for key, at in expected.items() if not at or at > start or key not in proofs
            )
        yield name, missing


def snapshot(db, store=None, *, attestation=False):
    from .archive import verified_health

    rows = db.execute("""SELECT component,observed_at,metrics,
        CASE WHEN observed_at<clock_timestamp()-CASE WHEN component='backup' THEN interval '15 min'
             WHEN component IN ('worker','provisioner') THEN interval '60 s'
             WHEN component IN ('web','hooks','observer','alerts') THEN interval '150 s'
             WHEN component='restore' THEN interval '7 days'
             ELSE interval '5 min' END THEN 'stale' ELSE health END AS health
        FROM heartbeat ORDER BY component""").fetchall()
    status = {s["component"]: s for s in rows}
    for component in ("backup", "restore"):
        row = status.get(component)
        if not row:
            continue
        if row["health"] == "ok" and not verified_health(store, row):
            row["health"] = "degraded"
        if not isinstance(row["metrics"], dict):
            row["metrics"] = {}
    restore, backup = status.get("restore"), status.get("backup")
    if (
        restore
        and restore["health"] == "ok"
        and (
            not backup
            or backup["health"] != "ok"
            or restore["metrics"].get("repository") != backup["metrics"].get("repository")
        )
    ):
        restore["health"] = "degraded"
    if not attestation:
        if store:
            for name, missing in coverage_gaps(db, store, status):
                if missing:
                    status[name]["health"] = "degraded"
                    status[name]["metrics"]["missing_companies"] = missing
        for reported in (backup, restore):
            if reported:
                for hidden in ("auth", "instance", "coverage"):
                    reported["metrics"].pop(hidden, None)
    return rows


def monitor(store):
    auth.prune(store)
    renewed = billing.roll(store)
    with store.control() as db:
        tenants = db.execute("""SELECT t.id,t.state,t.failures,
                least(p.cap_microbrl,(SELECT cap FROM origin_imports WHERE tenant=t.id))
                AS cap_microbrl
                     FROM tenants t JOIN plans p ON p.code=t.plan ORDER BY t.id""").fetchall()
        balances = {}
        for r in costs.stats(db):
            balances[r["tenant"]] = balances.get(r["tenant"], 0) + r["committed_microbrl"]
        expiry = db.execute(
            """SELECT to_timestamp(%s/1000.0)<=now()+interval '7 days'
                  AS soon,to_timestamp(%s/1000.0)<=now() AS expired""",
            (PRICE_REVIEW["valid_until"],) * 2,
        ).fetchone()
        signal(
            db,
            "tariff.review",
            issue=expiry["soon"],
            level="critical" if expiry["expired"] else "warning",
        )
        for line in db.execute("""SELECT t.id AS tenant,
                coalesce(min(c.expires_at) < now()+interval '72 hours',false) AS soon,
                coalesce(min(c.expires_at) <= now(),false) AS expired
               FROM tenants t LEFT JOIN channels c ON c.tenant=t.id AND c.state='active'
               GROUP BY t.id""").fetchall():
            signal(
                db,
                "channel.expiry",
                tenant=line["tenant"],
                issue=line["soon"],
                level="critical" if line["expired"] else "warning",
            )
        unknown = {
            r["tenant"]
            for r in db.execute("""SELECT DISTINCT tenant FROM model_costs
          WHERE settled IS NULL AND (outcome='unknown' OR created_at<now()-interval '2 min')""")
        }
        for row in tenants:
            key = row["id"]
            signal(db, "model.unknown", tenant=key, issue=key in unknown)
            signal(
                db,
                "provision.failed",
                tenant=key,
                issue=row["state"] == "pending" and row["failures"] > 0,
            )
            spent = balances.get(key, 0)
            signal(
                db,
                "model.near_limit",
                tenant=key,
                level="warning",
                issue=(
                    row["state"] == "active"
                    and row["cap_microbrl"] > 0
                    and spent * 10 >= row["cap_microbrl"] * 9
                ),
            )
        active = [t["id"] for t in tenants if t["state"] in ("active", "trial")]
    done = sum(scan_business(store, k) for k in active)
    with store.control() as db:
        # A timed-out writer may have rolled back every incident from a
        # business. Publish the gap in this independent transaction, before
        # deriving aggregate health and the anonymous notification report.
        signal(db, "observer.incomplete", issue=done != len(active))
        used = disk_usage(store.root)
        free = used.free * 100 // used.total
        db_load = db.execute("""SELECT count(*) AS sessions,
             current_setting('max_connections')::int -
             current_setting('superuser_reserved_connections')::int -
             current_setting('reserved_connections')::int AS maximum FROM pg_stat_activity
              WHERE backend_type='client backend'
                  OR (backend_type IS NULL AND usesysid IS NOT NULL)""").fetchone()
        signal(db, "storage.low", issue=free <= 20)
        signal(db, "database.capacity", issue=db_load["sessions"] * 10 >= db_load["maximum"] * 8)
        signals = {s["component"]: s for s in snapshot(db, store, attestation=True)}
        backup = signals.get("backup", {})
        restored = signals.get("restore", {})
        signal(
            db,
            "backup.unproven",
            issue=backup.get("health") != "ok",
        )
        signal(
            db,
            "restore.unproven",
            issue=restored.get("health") != "ok",
        )
        for name, missing in coverage_gaps(db, store, signals):
            signal(db, name + ".incomplete", issue=bool(missing))
        signal(
            db,
            "worker.offline",
            issue=any(t["state"] == "active" for t in tenants)
            and signals.get("worker", {}).get("health") != "ok",
        )
        open_count = db.execute("""SELECT count(*) n FROM incidents WHERE level='critical'
                                 AND resolved_at IS NULL""").fetchone()["n"]
        heartbeat(
            db,
            "observer",
            "degraded" if open_count else "ok",
            dict(
                checked=done,
                expected=len(active),
                free_percent=free,
                free_bytes=used.free,
                load_1m=round(os.getloadavg()[0], 2),
                processors=os.cpu_count(),
                tariff_until=PRICE_REVIEW["valid_until"],
                **db_load,
                critical=open_count,
                renewed=renewed,
            ),
        )
    return open_count == 0


def install(app, directory, token):
    @app.get("/api/reports")
    def report(req: Request):
        with open_view(directory, token(req), "reports") as view:
            row = totals(view.db)
            modules = view.company.modules
            if "intake" in modules and "projects" not in modules:
                row["requests"] = view.db.execute("""SELECT count(*) FROM cases WHERE
                             closed_at IS NULL AND kind='intake'""").fetchone()[0]
            if "tasks" in modules:
                row["open_tasks"] = view.db.execute(
                    """SELECT count(*) FROM care_tasks t
                     WHERE body->>'status'='open'
                     AND CASE split_part(t.source,':',1)
                        WHEN 'lead' THEN %s
                        WHEN 'case' THEN %s AND EXISTS(SELECT FROM cases c WHERE
                             c.id=split_part(t.source,':',2) AND (c.kind='intake' OR %s))
                        ELSE (split_part(t.source,':',1) NOT IN ('chat','in','out') OR %s)
                     END""",
                    (
                        "pipeline" in modules,
                        "intake" in modules,
                        "projects" in modules,
                        "inbox" in modules,
                    ),
                ).fetchone()[0]
            if "agenda" not in view.company.modules:
                row.pop("visits_by_day")
                row.pop("today")
                row.pop("visits")
                row.pop("conversions")
            if "pipeline" not in view.company.modules:
                row.pop("opportunities")
                row.pop("conversions", None)
            if "tasks" not in view.company.modules:
                row.pop("open_tasks")
            if "inbox" not in view.company.modules:
                row.pop("conversations")
            else:
                row["service"] = metrics.service(view.db)
            if "intake" not in view.company.modules:
                row.pop("requests")
            return row
