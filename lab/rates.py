"""Lab estimates only. Standard tier, short context, default 30-minute cache.

Checked 2026-12-21 UTC against https://developers.openai.com/api/docs/pricing
and the model pages. Historical budget debits are never rewritten.
"""

from dataclasses import dataclass
from typing import Literal

from rj_studio_ai.providers.openai_contract import Usage
from rj_studio_ai.waha_monthly_budget import microbrl

LUNA = "gpt-6-luna"
SOL = "gpt-6.1-sol"
Model = Literal["gpt-6-luna", "gpt-6.1-sol"]


@dataclass(frozen=True)
class Price:
    # Thousandths of USD per million tokens, i.e. nanoUSD per token.
    normal: int
    read: int
    write: int
    output: int

    def reserve(self, input_bound, output_bound):
        # Keep the higher 12-hour cache write ceiling for uncertain outcomes.
        return microbrl((input_bound * self.write * 2 + output_bound * self.output + 999) // 1000)

    def estimate(self, usage: Usage):
        regular = usage.input_tokens - usage.cached_tokens - usage.cache_write_tokens
        nano = (
            regular * self.normal
            + usage.cached_tokens * self.read
            + usage.cache_write_tokens * self.write
            + usage.output_tokens * self.output
        )
        return (nano + 999) // 1000


PRICES = {
    LUNA: Price(100, 10, 125, 500),
    SOL: Price(2000, 100, 2500, 10000),
}


def estimate_microusd(metric, model, input_bound, output_bound):
    if (
        model not in PRICES
        or metric.model != model
        or metric.provider != "openai"
        or not isinstance(metric.configuration, str)
        or ";tier=default;" not in metric.configuration
        or metric.response_status not in {"completed", "incomplete"}
        or metric.error_code not in {None, "invalid_structured_decision", "provider_incomplete"}
    ):
        raise ValueError("usage_unconfirmed")
    usage = Usage(
        input_tokens=metric.input_tokens,
        output_tokens=metric.output_tokens,
        cached_tokens=metric.cached_input_tokens,
        cache_write_tokens=metric.cache_write_tokens,
        reasoning_tokens=metric.reasoning_tokens,
    )
    if (
        type(metric.total_tokens) is not int
        or usage.input_tokens + usage.output_tokens != metric.total_tokens
        or usage.input_tokens > min(input_bound, 128000)
        or usage.output_tokens > output_bound
    ):
        raise ValueError("usage_unconfirmed")
    return PRICES[model].estimate(usage)
