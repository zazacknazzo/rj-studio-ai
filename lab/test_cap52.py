from contextlib import closing

import pytest
import server
from test_experiment import call, lab  # noqa: F401


def test_cumulative_across_databases(lab, tmp_path, monkeypatch):  # noqa: F811
    with closing(server.connect()) as shared:
        shared.execute(
            "insert into turns(id,version,cost) values('first','lab36',?)",
            (server.MISSION_CAP - 1000,),
        )
    (tmp_path / "ceiling").write_text("9000000")
    for name in ("batch", "app"):
        root = tmp_path / name
        root.mkdir()
        (root / "shared").symlink_to(tmp_path)
        monkeypatch.setattr(server, "ROOT", root)
        s = call("new")
        assert s["available"] == 1000
        with pytest.raises(server.HTTPException):
            call("send", cid=s["cid"], body="Olá")
        assert not lab.calls


def test_concurrent_final_reservation_timeout_and_reopen(tmp_path, monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace

    import httpx
    from test_experiment import setup

    from rj_studio_ai.generation import GenerationFailure

    setup(tmp_path)
    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "PRICE_CHECKED_AT", 0)
    monkeypatch.setattr(server, "PRICE_VALID_UNTIL", 10**15)
    (tmp_path / "ceiling").write_text("9000000")
    wire = {"input": [{"content": [{"text": "test"}]}]}
    bound = len(server.json.dumps(wire, ensure_ascii=False).encode()) + 1024
    reserve = server.PRICES[server.LUNA].reserve(bound, 1024)
    with closing(server.connect()) as db:
        db.execute(
            "insert into turns(id,version,cost) values('prev','lab36',?)",
            (server.MISSION_CAP - reserve,),
        )
    client = tmp_path / "child"
    client.mkdir()
    (client / "shared").symlink_to(tmp_path)
    monkeypatch.setattr(server, "ROOT", client)
    with closing(server.connect()) as db:
        db.executemany("insert into turns(id) values(?)", [("one",), ("two",)])
    hits = []
    gate = threading.Barrier(2)

    def failure(req):
        hits.append(True)
        raise httpx.ReadTimeout("synthetic")

    def attempt(tid):
        with closing(server.connect()) as db:
            meter = server.Meter(
                db,
                tid,
                "synthetic",
                client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(failure)),
            )
            ctx = SimpleNamespace(
                history=(),
                knowledge=(),
                recent_knowledge=(),
                history_may_be_incomplete=False,
                personality_instructions="",
            )
            gate.wait(timeout=10)
            try:
                meter._submit(wire, ctx, 10, SimpleNamespace(body="oi"))
            except server.HTTPException as exc:
                return exc.status_code
            except GenerationFailure:
                return "attempt"

    with ThreadPoolExecutor(2) as pool:
        assert set(pool.map(attempt, ["one", "two"])) == {"attempt", 409}
    assert len(hits) == 1
    with closing(server.connect()) as db:
        assert server.budget(db)["available"] == 0
        assert db.execute("select sum(calls) from turns").fetchone()[0] == 1
