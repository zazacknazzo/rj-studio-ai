"""Manual CLI. Exercise the command and application lifetime without a listening port."""

import os
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
import test_agenda_team53 as team
from test_agenda_pg import MANAGER, appointment, get, login, post

from rj_studio_ai.livia_pg import __main__ as entry
from rj_studio_ai.livia_pg import app

fresh = team.fresh
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


@pytest.fixture
def launch(monkeypatch):
    addresses = []
    sock = SimpleNamespace(setsockopt=lambda *args: None, bind=addresses.append)
    fake = SimpleNamespace(socket=lambda: nullcontext(sock), SOL_SOCKET=1, SO_REUSEADDR=2)
    monkeypatch.setattr(entry, "socket", fake)
    monkeypatch.setattr(entry.os, "umask", lambda value: None)
    monkeypatch.setenv("LIVIA_GATEWAY", "restricted")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    def start(args):
        launched = []

        def server(config):
            assert not config.access_log and not config.proxy_headers

            def run(*, sockets):
                assert sockets == [sock]
                launched.append(config.app)

            return SimpleNamespace(run=run)

        monkeypatch.setattr(entry.uvicorn, "Server", server)
        entry.main(args)
        return launched[0], addresses[-1]

    return start


def test_manual_entry_is_empty_and_reopens_the_same_company(fresh, launch, monkeypatch):
    root = fresh("team")
    monkeypatch.setattr(entry, "ROOT", root.parent)

    def forbidden(*a, **kw):
        pytest.fail("manual startup constructed a model, sender or worker")

    for component in ("Pump", "Simulator", "CompanyCapture"):
        monkeypatch.setattr(app, component, forbidden)

    def open_staff():
        workspace, address = launch(["--team"])
        assert address == ("127.0.0.1", 4186)
        origin = "http://127.0.0.1:4186"
        return TestClient(workspace, base_url=origin, headers={"Origin": origin})

    def manual(c):
        assert c.get("/api/context").json() == dict(
            mode="team", team=True, capture=False, inbox=None, recovery="disabled"
        )
        assert not (root.parent / "pilot").exists()
        assert not (root.parent / "channels").exists()
        assert (root / "team-v1").is_file()

    with open_staff() as c:
        manual(c)
        assert not c.app.state.pumps
        login(c, *(root / "admin.txt").read_text().splitlines())
        assert not c.get("/api/admin").json()["companies"]
        _, key, users = team.register(c, root)
        hair, _, day = team.setup(c, users)
        assert not get(c)["visits"]
        post(c, "visit", day=day, **appointment(hair, 600))
        (visit,) = get(c)["visits"]
    with open_staff() as c:
        manual(c)
        login(c, MANAGER, users[MANAGER])
        state = c.get("/api/state").json()
        assert state["team"] and state["manager"] and state["canBook"]
        assert not state["capture"] and not state["canStart"]
        store = c.app.state.pumps[key].store
        assert store.manual_only and not store.running and not store.used
        assert not store.local_capture and not store.agenda_demo
        assert get(c)["visits"] == [visit]
        assert c.get("/api/agenda", headers={"Origin": app.ORIGIN}).status_code == 403


def test_without_option_the_configured_pilot_remains_the_default(tmp_path, launch, monkeypatch):
    monkeypatch.setattr(entry, "ROOT", tmp_path)
    monkeypatch.setenv("LIVIA_COMPOSE", "0")
    monkeypatch.setattr(entry, "create_app", lambda root, **kw: (root, kw))
    configured, address = launch([])
    assert address == ("127.0.0.1", 4185)
    assert configured == (tmp_path / "pilot", {"channels": tmp_path / "channels"})
