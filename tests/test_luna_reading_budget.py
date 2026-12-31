from types import SimpleNamespace

import pytest

from rj_studio_ai.luna_finance import _input_bound, channel_request
from rj_studio_ai.waha_monthly_budget import reservation_cost

READING = dict(max_output_tokens=1024, text=dict(format=dict(name="reading52")))


@pytest.mark.parametrize("spare,limit", [(0, 1024), (7, 1027), (2048, 2048), (4000, 2048)])
def test_only_opted_in_internal_reading_can_use_spare_capacity(spare, limit):
    settings = SimpleNamespace(
        openai_max_output_tokens=1024,
        v2_reply="free",
        v2_schedule="internal",
        llm_input_token_budget=_input_bound(READING) + spare,
    )
    assert channel_request(settings, "generation", READING) is READING
    settings.v2_plan_output_tokens = 2048
    request = channel_request(settings, "generation", READING)
    assert request["max_output_tokens"] == limit and READING["max_output_tokens"] == 1024
    assert reservation_cost(_input_bound(request), limit) <= reservation_cost(
        settings.llm_input_token_budget, 1024
    )
    assert channel_request(settings, "correction", READING) is READING
    other = dict(READING, text=dict(format=dict(name="answer52")))
    assert channel_request(settings, "generation", other) is other
    settings.v2_schedule = "external"
    assert channel_request(settings, "generation", READING) is READING
    settings.v2_schedule, settings.v2_reply = "internal", "legacy"
    assert channel_request(settings, "generation", READING) is READING
