"""Strict confirmed-usage estimate; no network, customer text or invoice claims."""

from rj_studio_ai.waha_monthly_budget import MODEL, microbrl

USAGE_PROFILE = "openai-luna-20261221-confirmed-v1"
LEGACY_USAGE = "openai-sol-20261202-confirmed-v1"
FIELDS = (
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "cached_input_tokens",
    "cache_write_tokens",
    "reasoning_tokens",
)


def confirmed_usage(metric):
    if (
        metric is None
        or metric.provider != "openai"
        or metric.model != MODEL
        or not isinstance(metric.configuration, str)
        or ";tier=default;" not in metric.configuration
        or metric.response_status not in {"completed", "incomplete"}
        or metric.error_code not in {None, "invalid_structured_decision", "provider_incomplete"}
    ):
        raise ValueError("usage_unconfirmed")
    usage = {key: getattr(metric, key) for key in FIELDS}
    # Reasoning is included in output; providers may omit its optional breakdown.
    if usage["reasoning_tokens"] is None:
        usage["reasoning_tokens"] = 0
    usage_cost(usage)
    return usage


def usage_cost(usage, *, profile=USAGE_PROFILE, input_bound=128000, output_bound=8192):
    if (
        not isinstance(usage, dict)
        or set(usage) != set(FIELDS)
        or any(type(value) is not int or not 0 <= value < 2**53 for value in usage.values())
        or not 0 <= usage["input_tokens"] <= input_bound
        or not 0 <= usage["output_tokens"] <= output_bound
        or usage["total_tokens"] != usage["input_tokens"] + usage["output_tokens"]
        or usage["cached_input_tokens"] + usage["cache_write_tokens"] > usage["input_tokens"]
        or usage["reasoning_tokens"] > usage["output_tokens"]
    ):
        raise ValueError("usage_unconfirmed")
    uncached = usage["input_tokens"] - usage["cached_input_tokens"] - usage["cache_write_tokens"]
    if profile == USAGE_PROFILE:
        nano = (
            uncached * 100
            + usage["cached_input_tokens"] * 10
            + usage["cache_write_tokens"] * 125
            + usage["output_tokens"] * 500
        )
        return microbrl((nano + 999) // 1000)
    if profile != LEGACY_USAGE:
        raise ValueError("usage_unconfirmed")
    # Legacy. Tenths of microUSD: input $2/M, cached $.10/M, write conservative $5/M,
    # output $10/M. Round up once, then apply the existing approved FX buffer.
    cost = (
        uncached * 20
        + usage["cached_input_tokens"]
        + usage["cache_write_tokens"] * 50
        + usage["output_tokens"] * 100
        + 9
    ) // 10
    return microbrl(cost)
