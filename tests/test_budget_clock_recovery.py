from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from rj_studio_ai.waha_monthly_budget import MonthlyBudgetError, VerifiedBudgetClock


def test_clock_outage_is_fail_closed_and_bounded_then_recovers(monkeypatch):
    tick = [100.0]
    calls = []
    monkeypatch.setattr("rj_studio_ai.waha_monthly_budget.monotonic", lambda: tick[0])

    def head(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise httpx.ConnectError("synthetic outage")
        return httpx.Response(401, headers={"date": "Sun, 06 Dec 2026 12:00:00 GMT"})

    monkeypatch.setattr(httpx.Client, "head", head)
    clock = VerifiedBudgetClock()
    for _ in range(10):
        with pytest.raises(MonthlyBudgetError, match="clock_unverified"):
            clock()
    assert len(calls) == 1
    tick[0] += 5
    first = clock()
    assert len(calls) == 2
    tick[0] += 2
    assert clock() == first + 2000
    assert len(calls) == 2
    # A stale sample cannot authorize spending while the server is unavailable.
    tick[0] += 300
    monkeypatch.setattr(httpx.Client, "head", lambda *a, **k: httpx.Response(503))
    with pytest.raises(MonthlyBudgetError, match="clock_unverified"):
        clock()


def test_parallel_pollers_share_one_authenticated_sample(monkeypatch):
    calls = []

    def head(*args, **kwargs):
        calls.append(True)
        return httpx.Response(401, headers={"date": "Sun, 06 Dec 2026 12:00:00 GMT"})

    monkeypatch.setattr(httpx.Client, "head", head)
    clock = VerifiedBudgetClock()
    with ThreadPoolExecutor(max_workers=4) as pool:
        values = list(pool.map(lambda _: clock(), range(8)))
    assert len(calls) == 1
    assert max(values) - min(values) < 3000
