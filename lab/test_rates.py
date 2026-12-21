from types import SimpleNamespace

import pytest
import server
from rates import LUNA, PRICES, SOL, estimate_microusd

from rj_studio_ai.providers.openai import OpenAIReplyGenerator


def metric(model):
    return SimpleNamespace(
        model=model,
        provider="openai",
        configuration="effort=low;tier=default;max_output_tokens=1024",
        response_status="completed",
        error_code=None,
        input_tokens=3000,
        cached_input_tokens=1000,
        cache_write_tokens=1000,
        output_tokens=100,
        reasoning_tokens=20,
        total_tokens=3100,
    )


def test_model_pin_and_costs():
    assert server.Meter(None, None, "test").model == LUNA
    assert server.Meter(None, None, "test", model=SOL).model == SOL
    assert OpenAIReplyGenerator(api_key="test").model == SOL
    with pytest.raises(ValueError):
        OpenAIReplyGenerator(api_key="test", model=LUNA)
    with pytest.raises(ValueError):
        server.Meter(None, None, "test", model="unsupported")
    assert estimate_microusd(metric(LUNA), LUNA, 3000, 100) == 285
    assert estimate_microusd(metric(SOL), SOL, 3000, 100) == 5600
    assert PRICES[LUNA].reserve(3000, 100) == 9600
    assert PRICES[SOL].reserve(3000, 100) == 192000
    for invalid in [
        dict(model=SOL),
        dict(configuration="effort=low;tier=fast;"),
        dict(total_tokens=0),
        dict(cache_write_tokens=2001),
        dict(reasoning_tokens=101),
        dict(cached_input_tokens=None),
        dict(response_status=None),
    ]:
        m = metric(LUNA)
        vars(m).update(invalid)
        with pytest.raises(ValueError):
            estimate_microusd(m, LUNA, 3000, 100)


def test_upgrade_and_switch_without_reset(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    with server.connect() as db:
        db.execute("insert into chats values(?,'Teste','V4.2',NULL)", ("a" * 32,))
        db.execute(
            "insert into turns(id,chat,version,body,cost) values ('t',?,'V4.2','oi',77)",
            ("a" * 32,),
        )
        assert server.state(db, "a" * 32)["chats"][0]["model"] == LUNA
    other = server.api(server.Action(op="new", version="V4.2"))
    assert other["chats"][0]["model"] == LUNA
    with pytest.raises(ValueError):
        server.Action(op="model", model="invalid")
    cid = other["cid"]
    server.api(server.Action(op="model", cid=cid, model=SOL))
    with pytest.raises(server.HTTPException) as e:
        server.api(server.Action(op="send", cid=cid, model=LUNA, version="V4.2", body="oi"))
    assert e.value.status_code == 409
    s = server.api(server.Action(op="state", cid="a" * 32))
    assert [c["model"] for c in s["chats"]] == [SOL, LUNA]
    assert s["used"] == 77 and s["turns"][0]["body"] == "oi"
