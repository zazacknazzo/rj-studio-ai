"""An additional BRL reservation ceiling, never a provider invoice or a refund.

All durable mutations live in the existing authenticated safety/authority chain.
The lifetime authorization remains an independent, stricter fence.
"""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from threading import Lock
from time import monotonic
from zoneinfo import ZoneInfo

import httpx

PROFILE = "openai-luna-20261221-brl50-v1"
LEGACY_PROFILE = "openai-sol-20261202-brl50-v1"
LIMIT_MICROBRL = 50_000_000
# Conversion ceiling, not a claim about today's spot rate: BRL10/USD + 20%.
USD_BRL = 10
FEES_BPS = 2000
MODEL = "gpt-6-luna"


def reservation_cost(inputs, outputs, *, profile=PROFILE):
    """Integer microUSD. Round up once, assuming all input writes to long cache."""
    if profile == LEGACY_PROFILE:
        return inputs * 5 + outputs * 10
    if profile != PROFILE:
        raise MonthlyBudgetError("monthly_budget_unknown_profile")
    return (inputs + outputs * 2 + 3) // 4


MAX_INPUT_TOKENS = 128_000
PRICE_VALIDITY_MS = 31 * 86400 * 1000
PRICE_CHECKED_AT = int(datetime(2026, 12, 2, tzinfo=UTC).timestamp() * 1000)
PRICE_VALID_UNTIL = PRICE_CHECKED_AT + PRICE_VALIDITY_MS


class MonthlyBudgetError(ValueError):
    pass


def period(at_ms):
    if type(at_ms) is not int or at_ms <= 0:
        raise MonthlyBudgetError("monthly_budget_invalid_time")
    return datetime.fromtimestamp(at_ms / 1000, ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m")


def microbrl(microusd):
    if type(microusd) is not int or microusd < 0:
        raise MonthlyBudgetError("monthly_budget_invalid_amount")
    return (microusd * USD_BRL * (10000 + FEES_BPS) + 9999) // 10000


def configuration(at_ms, *, profile=PROFILE):
    if profile not in (PROFILE, LEGACY_PROFILE):
        raise MonthlyBudgetError("monthly_budget_unknown_profile")
    period(at_ms)
    if not PRICE_CHECKED_AT <= at_ms < PRICE_VALID_UNTIL:
        raise MonthlyBudgetError("monthly_budget_prices_require_review")
    return {
        "version": 1,
        "profile": profile,
        "limit_microbrl": LIMIT_MICROBRL,
        "configured_at": at_ms,
        "valid_until": PRICE_VALID_UNTIL,
    }


def validate_configuration(value):
    if (
        not isinstance(value, dict)
        or type(value.get("configured_at")) is not int
        or value != configuration(value["configured_at"], profile=value.get("profile"))
    ):
        raise MonthlyBudgetError("monthly_budget_invalid_configuration")
    return dict(value)


class VerifiedBudgetClock:
    """Use a TLS-authenticated server date, then monotonic time for five minutes.

    A host clock jump cannot mint a new month. A restart discards the cache.
    No API credential, customer data or paid inference is sent to this endpoint.
    Missing/invalid time denies new reservations; it never clears old entries.
    """

    def __init__(self):
        self.sample = None
        self._lock = Lock()
        self._retry_after = 0

    def __call__(self):
        # Polling and status readers share one clock. A failed time authority
        # must deny reservations without spawning a new HTTPS request per poll.
        with self._lock:
            return self._current()

    def _current(self):
        now = monotonic()
        if self.sample is None or not 0 <= now - self.sample[1] < 300:
            if now < self._retry_after:
                raise MonthlyBudgetError("monthly_budget_clock_unverified")
            started = monotonic()
            try:
                with httpx.Client(trust_env=False, timeout=3, follow_redirects=False) as client:
                    response = client.head("https://api.openai.com/v1/models")
                stamp = parsedate_to_datetime(response.headers["date"])
                if stamp.tzinfo is None or response.status_code not in {200, 401, 403, 405}:
                    raise ValueError()
                at_ms = int(stamp.astimezone(UTC).timestamp() * 1000)
                period(at_ms)
                if monotonic() - started > 3:
                    raise ValueError()
            except (httpx.HTTPError, KeyError, ValueError, TypeError, OverflowError):
                self._retry_after = monotonic() + 5
                raise MonthlyBudgetError("monthly_budget_clock_unverified") from None
            self.sample = at_ms, monotonic()
            self._retry_after = 0
        return self.sample[0] + int((monotonic() - self.sample[1]) * 1000)
