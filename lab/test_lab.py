import json

import httpx
import pytest
import server

from rj_studio_ai.livia_local.pipeline import ResponsesDouble


def test_budget_and_core(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "PRICE_VALID_UNTIL", 10**15)
    monkeypatch.setattr(server, "PRICE_CHECKED_AT", 0)
    (tmp_path / "pub.json").write_text(
        json.dumps(
            dict(
                version=1,
                at="2026-12-01",
                document=dict(personality=dict(response_mode="llm"), items=[]),
            )
        )
    )
    db = server.connect()
    cid = server.state(db, "")["cid"]
    called = []

    def exchange(request):
        wire = json.loads(request.content)
        assert wire["store"] is False
        assert wire["model"] == "gpt-6-luna"
        assert wire["reasoning"] == {"effort": "low"}
        called.append(wire)
        data = (
            ResponsesDouble()
            .exchange(
                httpx.Request(
                    "POST",
                    "https://example.invalid",
                    json=dict(input=[dict(content="oi")], instructions="", model=wire["model"]),
                )
            )
            .json()
        )
        proposal = dict(
            intents=["other"],
            reply_text="Oi! Tudo bem?",
            uncertainty="low",
            handoff=False,
            handoff_reason=None,
            next_action="answer_only",
        )
        data["output"][0]["content"][0]["text"] = json.dumps(proposal, ensure_ascii=False)
        return httpx.Response(200, json=data)

    def run():
        server.send(
            db,
            cid,
            "Baseline",
            "oi",
            "fake",
            client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
        )

    with pytest.raises(server.HTTPException):
        run()
    (tmp_path / "ceiling").write_text("1")
    with pytest.raises(server.HTTPException):
        run()
    assert not called and not server.state(db, cid)["turns"]
    (tmp_path / "ceiling").write_text("5000000")
    run()
    (t,) = server.state(db, cid)["turns"]
    assert t["answer"] == "Oi! Tudo bem?" and t["cost"] == 240 and len(called) == 1, t
    server.api(server.Action(op="rate", cid=cid, tid=t["id"], vote=-1, body="Oi!"))
    fork = server.api(server.Action(op="retry", cid=cid, tid=t["id"], version="V1"))
    assert not fork["turns"] and server.state(db, cid)["turns"][0]["ideal"] == "Oi!"
    assert server.budget(db)["used"] == 240
    run()
    second = server.state(db, cid)["turns"][-1]
    assert second["trace"]["history"] == 2
    fork = server.api(server.Action(op="retry", cid=cid, tid=second["id"], version="V1"))
    assert len(fork["turns"]) == 1
    original = cid
    cid = fork["cid"]
    server.send(
        db,
        cid,
        "V1",
        "Quero falar com uma pessoa",
        "fake",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    )
    last = server.state(db, cid)["turns"][-1]
    assert last["trace"]["history"] == 2
    assert last["issue"] and last["answer"] != "Oi! Tudo bem?"
    assert not server.state(db, original)["turns"][-1]["issue"]
    assert "objeção" in str(called[-1]["input"])
    assert "objeção" not in str(called[0]["input"])


def test_discovery_only_changes_experimental_strategy(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    doc = dict(personality=dict(response_mode="llm", strategy="Original"), items=[])
    (tmp_path / "pub.json").write_text(json.dumps(dict(version=1, at="2026-12-01", document=doc)))
    baseline, commercial, discovery = [
        server.Copy(v).snapshot()["document"] for v in ("Baseline", "V1", "V2")
    ]
    assert baseline["personality"]["strategy"] == "Original"
    assert commercial["personality"]["strategy"] == server.STYLE
    strategy = discovery["personality"].pop("strategy")
    commercial["personality"].pop("strategy")
    assert discovery == commercial
    assert "opcional" in strategy and "sem prometer análise" in strategy
    assert "Se pedir preço" in strategy and "Se pedir para marcar" in strategy


def test_conversational_tone_preserves_contract_and_earlier_versions(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    doc = dict(
        personality=dict(response_mode="llm", price_style="conversational"),
        items=[dict(category="service", topic="Teste", statement="Serviço de teste.")],
    )
    (tmp_path / "pub.json").write_text(json.dumps(dict(version=1, at="2026-12-01", document=doc)))
    versions = ["V2", "V3", "V3.1"]
    docs = [server.Copy(server.Action(version=v).version).snapshot() for v in versions]
    styles = [d["document"]["personality"].pop("strategy") for d in docs]
    assert docs[0] == docs[1] == docs[2]
    assert len(set(styles)) == 3
    assert "não ria junto" in styles[-1]
    assert "não ria junto" not in styles[-2]


def test_compare_only_identical_replay_from_the_same_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    db = server.connect()
    parent = server.create(db, "Teste", "V3.1")
    child = server.create(db, "Teste", "V4.2", "source")
    db.executemany(
        "insert into turns(id,chat,version,body,answer) values(?,?,?,?,?)",
        [
            ("source", parent, "V3.1", "oi", "Olá!"),
            ("prior", child, "Contexto", "antes", "ok"),
            ("repeated", child, "V4.2", "oi", "Oi!"),
            ("later", child, "V4.2", "oi", "E aí?"),
        ],
    )
    before, first, after = server.state(db, child)["turns"]
    assert first["original"] == {"version": "V3.1", "answer": "Olá!", "model": None}
    assert "original" not in before and "original" not in after
    db.execute("update turns set body='outra mensagem' where id='repeated'")
    assert all("original" not in t for t in server.state(db, child)["turns"])
    assert not server.budget(db)["used"]
    db.close()
