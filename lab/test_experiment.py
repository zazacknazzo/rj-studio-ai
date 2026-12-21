"""Only synthetic messages and HTTP doubles. No private paths."""

import json
import sqlite3
from contextlib import closing

import httpx
import pytest
import server

from rj_studio_ai.livia_local.pipeline import ResponsesDouble


class Double(ResponsesDouble):
    def __init__(self):
        self.calls = []
        self.reply = "Como você quer que fique?"

    def exchange(self, request):
        wire = json.loads(request.content)
        self.calls.append(wire)
        data = (
            super()
            .exchange(
                httpx.Request(
                    "POST",
                    "https://example.invalid",
                    json=dict(instructions="", input=[dict(content="oi")], model=wire["model"]),
                )
            )
            .json()
        )
        fields = wire["text"]["format"]["schema"]["properties"]
        extra = {}
        if "precos" in fields:
            extra["precos"] = getattr(self, "offers", [])
        if "referencias" in fields:
            extra["referencias"] = getattr(self, "offers", [])
        if "mudancas" in fields:
            extra["mudancas"] = getattr(self, "changes", [])
        if getattr(self, "native", None):
            extra.update(
                {
                    key: self.native[key]
                    for key in (
                        "intents",
                        "next_action",
                        "uncertainty",
                        "handoff",
                        "handoff_reason",
                    )
                }
            )
        data["output"][0]["content"][0]["text"] = json.dumps(
            dict(
                intents=["other"],
                next_action="answer_only",
                reply_text=self.reply,
                uncertainty="low",
                handoff=False,
                handoff_reason=None,
            )
            | extra
        )
        return httpx.Response(200, json=data)


def setup(root):
    root.mkdir(exist_ok=True)
    (root / "pub.json").write_text(
        json.dumps(
            dict(
                version=1,
                at="2026-12-01",
                document=dict(
                    personality=dict(response_mode="llm", price_style="conversational"), items=[]
                ),
            )
        )
    )
    (root / "key").write_text("synthetic")
    (root / "ceiling").write_text("1000000")


@pytest.fixture
def lab(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "PRICE_CHECKED_AT", 0)
    monkeypatch.setattr(server, "PRICE_VALID_UNTIL", 10**15)
    setup(tmp_path)
    double = Double()
    send = server.send
    monkeypatch.setattr(
        server, "send", lambda *a, **kw: send(*a, client_factory=double.client, **kw)
    )
    return double


def call(op="state", **kw):
    return server.api(server.Action(op=op, **kw))


def test_full_cycle(lab):
    cid = call()["cid"]
    a = call("send", cid=cid, body="Quero mechas")["turns"][0]
    tid = a["id"]
    call("feedback", cid=cid, tid=tid, vote=-1, edit="Edição privada", reason="Motivo")
    assert call("approve", cid=cid, tid=tid, approved=True)["reviews"][0]["feedback"]["approved"]
    assert not call("feedback", cid=cid, tid=tid, edit="Outra")["reviews"][0]["feedback"][
        "approved"
    ]
    t = call("send", cid=cid, tid=tid, body="mais claro")["turns"][-1]
    assert "Edição privada" not in str(lab.calls) and "Outra" not in str(lab.calls)
    child = call("retry", cid=cid, tid=t["id"], version="V4.2")
    deep = call("retry", cid=child["cid"], tid=child["turns"][0]["id"])
    assert not deep["turns"]
    assert call("send", cid=deep["cid"], body="corte")["turns"][0]["trace"]["history"] == 0
    assert len(call(cid=cid)["turns"]) == 2
    assert not call("erase", cid=cid, tid=tid)["reviews"]
    assert len(lab.calls) == 3
    assert call("send", cid=cid, tid=t["id"], body="olá\nPARE!")["stopped"]
    with pytest.raises(server.HTTPException):
        call("retry", cid=cid, tid=tid)
    assert len(lab.calls) == 3


def test_blind_paired(lab):
    cid = call()["cid"]
    tid = call("send", cid=cid, body="mechas")["turns"][0]["id"]
    pair = call("pair", cid=cid, tid=tid, body="quanto?")["pairs"][0]
    assert pair["versions"] is None and len(pair["history"]) == 1
    assert lab.calls[1]["input"][1:] == lab.calls[2]["input"][1:]
    assert len(lab.calls) == 3 and len(call()["chats"]) == 1
    with pytest.raises(server.HTTPException):
        call("pair", cid=cid, tid=tid, body="quanto?")
    assert len(lab.calls) == 3
    assert call("pairs")["pairs"][0] == pair
    vote = dict(pid=pair["pid"], scores=[[4] * 6, [5] * 6], winner="empate")
    assert set(call("judge", **vote)["pairs"][0]["versions"]) == {"V5.1", "V5.2"}
    with pytest.raises(server.HTTPException):
        call("judge", **vote)
    assert call("pairs", reviewer="fundadora")["pairs"][0]["versions"] is None
    assert call("judge", reviewer="fundadora", **vote)["pairs"][0]["winner"] == "empate"


def test_same_ledger(lab, monkeypatch, tmp_path):
    with closing(server.connect()) as legacy:
        legacy.execute("insert into turns(id,cost) values('original',123)")
    v5 = tmp_path / "v5"
    v5.mkdir()
    (v5 / "shared").symlink_to(tmp_path)
    monkeypatch.setattr(server, "ROOT", v5)
    cid = call()["cid"]
    assert call("send", cid=cid, body="teste")["used"] == 363
    with closing(sqlite3.connect(tmp_path / "lab.sqlite")) as legacy:
        rows = legacy.execute("select cost,chat,body from turns order by rowid").fetchall()
        assert rows == [(123, None, None), (240, None, None)]
    (tmp_path / "ceiling").write_text("400")
    with pytest.raises(server.HTTPException):
        call("send", cid=call("new")["cid"], body="teste")
    assert len(lab.calls) == 1


def test_pair_preflight(lab, tmp_path):
    cid = call()["cid"]
    (tmp_path / "key").unlink()
    with pytest.raises(server.HTTPException):
        call("pair", cid=cid, body="oi")
    setup(tmp_path)
    (tmp_path / "ceiling").write_text("31000")
    with pytest.raises(server.HTTPException):
        call("pair", cid=cid, body="oi")
    assert not lab.calls
    setup(tmp_path)
    call("pair", cid=cid, body="oi")
    assert len(lab.calls) == 2
