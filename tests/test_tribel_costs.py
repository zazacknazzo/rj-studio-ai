"""No inference. Metered fixture usage and a provider interruption."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from psycopg.types.json import Jsonb
from tribel_lab import isolated, live_plan, profile, staff, visit, web_fixture  # noqa: F401

from rj_studio_ai.generation import GenerationMetric
from rj_studio_ai.tribel import archive, costs, observe
from rj_studio_ai.waha_monthly_budget import MODEL

pytestmark = isolated
METRIC = GenerationMetric(
    provider="openai",
    model=MODEL,
    configuration="effort=low;tier=default;test",
    latency_ms=123,
    input_tokens=100,
    output_tokens=10,
    total_tokens=110,
    estimated_cost_microusd=None,
    outcome="success",
    error_code=None,
    cached_input_tokens=0,
    cache_write_tokens=0,
    response_status="completed",
)


def active(web, key):
    with web.store.control() as db:
        db.execute(
            """INSERT INTO channels(id,tenant,position,state,route,phone_key,suffix,
        credentials,verified_at,epoch,worker,policy,config_revision,tenant_revision,cap,
        activated_at,expires_at)
        VALUES (%s,%s,1,'active',%s,%s,'0000','',now(),'epoch','worker','policy',1,3,
             50000,now(),now()+interval '1 hour')""",
            (key, key, key, key),
        )


def claim(web, key, **kwargs):
    with web.store.control() as db:
        return costs.reserve(
            db,
            key,
            3,
            kwargs.pop("channel", key),
            web.store.digest("run", kwargs.pop("id", uuid4().hex)),
            **(
                dict(purpose="answer", inputs=1000, outputs=500, ceiling=50000, global_limit=50000)
                | kwargs
            ),
        )


def test_no_free_retry_and_real_operation_identity(web):
    admin, key, user = live_plan(web)
    active(web, key)
    hold = claim(web, key, id="once")
    assert hold.maximum == 6000
    with web.store.control() as db:
        assert costs.settle(db, hold, METRIC, 215) == 180
    with web.store.control() as db:
        assert costs.settle(db, hold, METRIC, 216) == 180
    with pytest.raises(costs.Closed), web.store.control() as db:
        costs.settle(db, hold, None, 0)
    with pytest.raises(costs.Closed):
        claim(web, key, id="once")
    with pytest.raises(costs.Closed), web.store.control() as db:
        costs.settle(db, replace(hold, tenant=uuid4().hex), METRIC, 200)
    other = claim(web, key)
    with web.store.control() as db:
        assert costs.settle(db, other, None, 5000) is None
    with pytest.raises(costs.Closed, match="unknown"):
        claim(web, key)
    usage = web.request("subscription", user)["usage"][0]
    assert usage["committed_microbrl"] == 6180 and usage["settled_microbrl"] == 180
    assert usage["p95_ms"] == 215 and usage["calls"] == 2 and usage["waiting"] == 1
    assert web.request("tribel", admin)["usage"] == [usage]
    with web.store.control() as db:
        costs.reconcile(db, other.id, key, 900, "fixture")
    assert claim(web, key)
    assert costs.evaluate(hold, replace(METRIC, total_tokens=109))[0] == "unknown"


def test_no_monthly_overrun_when_ten_requests_compete(web):
    _, tenant, user = live_plan(web, cap_microbrl=12000)
    active(web, tenant)

    def request(_):
        try:
            return claim(web, tenant)
        except costs.Closed as e:
            assert str(e) == "model.budget"
            return None

    with ThreadPoolExecutor(10) as pool:
        assert sum(h is not None for h in pool.map(request, range(10))) == 2
    usage = web.request("subscription", user)["usage"][0]
    assert usage["waiting"] == 2 and usage["committed_microbrl"] == 12000


def test_platform_limit_spans_companies_and_uses_no_trial_money(web):
    from tribel_lab import subscribe

    admin, a, _ = live_plan(web)
    b, other = web.signup("outra@solar.test", "Outra")
    with pytest.raises(costs.Closed, match="not_authorized"):
        claim(web, b)
    subscribe(web, admin, b)
    active(web, a)
    active(web, b)
    with pytest.raises(costs.Closed, match="not_authorized"):
        claim(web, a, channel=b)
    claim(web, a)
    with pytest.raises(costs.Closed, match="budget"):
        claim(web, b, global_limit=11999)
    assert web.request("subscription", other)["usage"] == []
    claim(web, b, global_limit=12000)
    assert len(web.request("tribel", admin)["usage"]) == 2


def test_observer_has_no_customer_content_and_never_invents_health(web):
    admin, key, user = live_plan(web)
    profile(web, user)
    pro = staff(web, user)
    web.request("agenda", user, visit(user, web, pro))
    assert web.request("reports", user)["contacts"] == 1
    assert not observe.monitor(web.store)
    panel = web.request("tribel", admin)
    assert panel["statistics"][0]["contacts"] == 1
    assert "Pessoa de exemplo" not in str(panel)
    warning = next(i for i in panel["incidents"] if i["code"] == "backup.unproven")
    web.request("tribel/acknowledge", admin, {"id": warning["id"], "operation": uuid4().hex})
    with web.store.control() as db:
        witness = dict(external=True, repository="fake", schema="lab")
        observe.heartbeat(db, "backup", "ok", witness)
        observe.heartbeat(db, "restore", "ok", witness)
        observe.heartbeat(db, "worker", "ok", {})
    assert not observe.monitor(web.store)
    report = web.request("tribel", admin)
    assert {s["component"] for s in report["health"] if s["health"] == "degraded"} >= {
        "backup",
        "restore",
    }
    with web.store.control() as db:
        from tribel_lab import custody_reports

        custody_reports(web.store, db, signed=False)
    assert not observe.monitor(web.store)
    with web.store.control() as db:
        custody_reports(web.store, db)
    assert observe.monitor(web.store)
    panel = web.request("tribel", admin)
    assert all("auth" not in item["metrics"] for item in panel["health"])
    with web.store.control() as db:
        witness = db.execute("SELECT metrics FROM heartbeat WHERE component='restore'").fetchone()[
            "metrics"
        ]
        witness["repository"] = "c" * 64
        witness.pop("auth")
        material, _ = archive.custody(web.store.root / "key")
        witness = archive.attested(material, "restore", witness)
    with web.store.control() as db:
        db.execute("UPDATE heartbeat SET metrics=%s WHERE component='restore'", (Jsonb(witness),))
    assert not observe.monitor(web.store)
    report = web.request("tribel", admin)
    assert any(s["component"] == "restore" and s["health"] == "degraded" for s in report["health"])
    with web.store.control() as db:
        observe.heartbeat(db, "restore", "ok", witness)
        db.execute(
            "UPDATE heartbeat SET observed_at=now()-interval '8 days' WHERE component='restore'"
        )
    assert not observe.monitor(web.store)
    with web.store.control() as db:
        db.execute("UPDATE heartbeat SET observed_at=now()-interval '20 minutes'")
    assert not observe.monitor(web.store)
    folder, _ = web.store.location(key)
    marker = folder / "initialized"
    marker.rename(folder / "archived")
    try:
        assert not observe.scan_business(web.store, key)
        assert any(
            i["code"] == "database.unavailable" for i in web.request("tribel", admin)["incidents"]
        )
    finally:
        (folder / "archived").rename(marker)
    assert observe.scan_business(web.store, key)


def test_expiration_does_not_reprice_a_previous_receipt(web, monkeypatch):
    _, tenant, _ = live_plan(web)
    active(web, tenant)
    hold = claim(web, tenant)
    monkeypatch.setitem(costs.PRICE_REVIEW, "valid_until", 0)
    with pytest.raises(costs.Closed, match="review"):
        claim(web, tenant)
    with web.store.control() as db:
        assert costs.settle(db, hold, METRIC, 125) == 180
    with pytest.raises(costs.Closed), web.store.control() as db:
        costs.settle(db, replace(hold, tariff="unknown"), METRIC, 125)
    with web.store.control() as db:
        db.execute("UPDATE channels SET state='retired'")
    with pytest.raises(costs.Closed, match="not_authorized"):
        claim(web, tenant)


def test_all_open_incidents_remain_visible_even_when_more_than_two_hundred(web):
    token = web.admin()
    with web.store.control() as db:
        db.execute("""INSERT INTO incidents(id,code,level) SELECT lpad(n::text,32,'0'),
               'lab.'||n,'critical' FROM generate_series(1,313) n""")
        db.execute("UPDATE incidents SET resolved_at=now() WHERE code='lab.1'")
    panel = web.request("tribel", token)
    assert len([x for x in panel["incidents"] if x["resolved_at"] is None]) == 312
    assert len([x for x in panel["incidents"] if x["resolved_at"]]) == 1


def test_external_activation_requires_signed_proof_covering_this_business(web):
    from tribel_lab import custody_reports

    from rj_studio_ai.tribel import activation

    key, _ = web.signup()
    with web.store.control() as db:
        custody_reports(web.store, db, signed=False)
        with pytest.raises(activation.Blocked, match="custody"):
            activation.covered(web.store, db, key)
        custody_reports(web.store, db)
        activation.covered(web.store, db, key)
        db.execute("""UPDATE heartbeat SET metrics=jsonb_set(metrics,'{companies}','2'::jsonb)
                 WHERE component='restore'""")
        with pytest.raises(activation.Blocked, match="custody"):
            activation.covered(web.store, db, key)
        custody_reports(web.store, db)
    later, _ = web.signup("depois@solar.test", "Teste posterior")
    with web.store.control() as db, pytest.raises(activation.Blocked, match="missing_business"):
        activation.covered(web.store, db, later)
    with web.store.control() as db:
        # A newer capture is not evidence that the second company was restored.
        prior = db.execute("SELECT * FROM heartbeat WHERE component='restore'").fetchone()
        custody_reports(web.store, db)
        db.execute(
            """UPDATE heartbeat SET metrics=%s,observed_at=%s
            WHERE component='restore'""",
            (Jsonb(prior["metrics"]), prior["observed_at"]),
        )
        activation.covered(web.store, db, key)
        with pytest.raises(activation.Blocked, match="missing_business"):
            activation.covered(web.store, db, later)
        custody_reports(web.store, db)
        activation.covered(web.store, db, later)


def test_expiry_is_observed_inside_an_open_transaction(web):
    from datetime import UTC, datetime, timedelta

    from tribel_lab import custody_reports

    from rj_studio_ai.tribel import activation, archive

    key, _ = web.signup()
    with web.store.control() as db:
        custody_reports(web.store, db)
        metrics = db.execute("SELECT metrics FROM heartbeat WHERE component='backup'").fetchone()[
            "metrics"
        ]
        metrics.pop("auth")
        at = datetime.now(UTC) - timedelta(minutes=15) + timedelta(milliseconds=450)
        metrics["started"] = at.isoformat()
        proof = archive.attested(archive.custody(web.store.root / "key")[0], "backup", metrics)
        db.execute(
            "UPDATE heartbeat SET observed_at=%s, metrics=%s WHERE component='backup'",
            (at, Jsonb(proof)),
        )
        # Position the synthetic registration before this capture.
        db.execute(
            "UPDATE tenants SET provisioned_at=%s WHERE id=%s", (at - timedelta(minutes=1), key)
        )
        activation.covered(web.store, db, key)
        db.execute("SELECT pg_sleep(0.50)")
        with pytest.raises(activation.Blocked, match="custody"):
            activation.covered(web.store, db, key)
