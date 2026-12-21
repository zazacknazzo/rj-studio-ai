import json

from rj_profile import LIBRARY, choose, profile

from rj_studio_ai.knowledge_versions import Personality


def test_synthetic_examples():
    assert len({e["scene"] for e in LIBRARY}) == 52
    assert all(e["origin"] == "sintético" and "R$" not in str(e) for e in LIBRARY)
    assert not choose("Não achei caro")
    assert not choose("Não quero marcar")
    assert not choose("Quanto custa uma escova?")
    assert not choose("ola")
    assert choose("voltei e decidi que vou de coque")
    for item in LIBRARY:
        result = choose(item["scene"])
        assert len(result) <= 1 and len(json.dumps(result, ensure_ascii=False).encode()) <= 240


def test_no_commercial_data():
    voice = Personality(response_mode="llm", price_style="conversational")
    after = profile(voice)
    assert after.response_mode == voice.response_mode and not after.examples
    assert after.price_style == voice.price_style
