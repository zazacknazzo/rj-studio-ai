"""Real PostgreSQL and local witness. No external sockets, mail or provider calls."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytest.importorskip("pyotp")
from test_agenda_online54 import HEADERS, ORIGIN, configuration, enrolled, start
from test_agenda_online54 import fresh as isolated_root
from test_agenda_online54 import mailbox as local_mail
from test_agenda_pg import get
from test_luna87_channel import book
from test_luna87_channel import offer as offered
from test_luna87_channel import pytestmark as channel_marks
from test_luna87_channel import salon as isolated
from test_luna87_channel import sessions as local_sessions
from test_luna_team54 import DESK, linked, read

from rj_studio_ai.livia_pg import linked_online

pytestmark = channel_marks
fresh = isolated_root
mailbox = local_mail
salon = isolated
sessions = local_sessions
offer = offered


def test_online_reception_operates_on_the_exact_signed_channel(
    salon, sessions, offer, fresh, mailbox, monkeypatch
):
    company = salon.state.store.pg.desk.company
    key = salon.state.store.pg.desk.company_key
    cfg = linked_online.LinkedConfig(
        **dict(configuration().model_dump(), company=company.profile.name),
        company_key=key,
        installation_id=salon.state.store.settings.installation_id,
    )
    root = fresh("staff")
    for invalid in [
        dict(company_key="e" * 32),
        dict(installation_id="f" * 32),
        dict(company="Other"),
    ]:
        with pytest.raises(ValueError):
            linked_online.staff(root, cfg.model_copy(update=invalid), company, initialize=True)
    assert not root.exists()
    application = linked_online.staff(root, cfg, company, initialize=True)
    assert [p.name for p in root.glob("db-*")] == ["db-control"]
    with TestClient(application, base_url=ORIGIN, headers=HEADERS) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/agenda").status_code == 401
        assert c.get("/api/state").status_code == 401
        assert c.post("/ops/activate", json={}).status_code in (404, 405)
        assert c.get("/api/real/diagnosis").status_code == 404
        assert c.get("/laboratorio.html").status_code == 404
        _, _, admin = start(c, mailbox)
        admin_state = c.get("/api/admin").json()
        assert admin_state["linked"]
        manager = admin_state["companies"][0]["manager"]
        data = dict(company=key, email=DESK, role="operator", active=True)
        assert (
            c.post("/api/admin/user", json=dict(data, email=manager, role="reader")).status_code
            == 403
        )
        assert c.post("/api/admin/user", json=data).json()["invited"]
        assert mailbox[DESK][1]
        _, _, token = enrolled(c, DESK, mailbox[DESK][0])
        state = read(c)
        ref = state["chats"][0]["id"]
        assert state["connectedCare"] and state["team"] and not state["capture"]
        assert "budget" not in state and "integrations" not in state
        assert c.get("/api/config").status_code == 403
        assert c.get("/api/agenda", headers={"Host": "another.example.test"}).status_code == 403
        assert not get(c)["visits"]
        assert book(salon, offer)["completed"] == "book"
        assert linked(c, ref) == linked(sessions[1], ref)
        chat = read(c)["chats"][0]
        action = dict(
            conversation=ref,
            cursor=chat["review"],
            operation=uuid4().hex,
            confirmed=True,
            action="take",
        )
        path = "/api/real/inbox/action"
        (root / "FREEZE").touch()
        assert read(c)["frozen"]
        assert not salon.state.store.pg.permitted()
        assert c.post(path, json=action).status_code == 423
        (root / "FREEZE").unlink()
        assert salon.state.store.pg.permitted()
        c.post(path, json=action).raise_for_status()
        assert read(sessions[1])["chats"][0]["manual"]
        with monkeypatch.context() as m:
            m.setattr(company, "external_channel", None)
            for url in ("/health", "/api/agenda", "/api/state"):
                assert c.get(url).status_code == 503
        c.headers["Authorization"] = "Bearer " + admin
        (who,) = c.get("/api/admin").json()["users"]
        c.post(
            "/api/admin/user", json=dict(data, revision=who["revision"], active=False)
        ).raise_for_status()
        c.headers["Authorization"] = "Bearer " + token
        assert c.get("/api/agenda").status_code == 401
    with TestClient(linked_online.staff(root, cfg, company), base_url=ORIGIN, headers=HEADERS) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/state").status_code == 401
    assert len(salon.sent) == 2


def test_combined_server_boots_paused_and_serves_only_the_signed_ingress(
    salon, sessions, offer, fresh, tmp_path, monkeypatch
):
    from types import SimpleNamespace

    from rj_studio_ai.livia_pg import gateway

    key = salon.state.store.pg.desk.company_key
    config = linked_online.LinkedConfig(
        **dict(configuration().model_dump(), company=salon.state.store.pg.profile.name),
        company_key=key,
        installation_id=salon.state.store.settings.installation_id,
    )
    operator = {"Authorization": salon.ops.headers["authorization"]}
    # Local shutdown cannot assume that the independent authority paused too.
    assert salon.state.store.witness.command("status")["active"]
    salon.state.journal.change("pause")
    for obj in (salon.state.store, salon.state.journal, salon.state.lease):
        obj.close()
    pump = salon.ui.state.pumps[key]
    pump.stop.set()
    pump.thread.join()
    pump.store.close()
    root = fresh("dedicated")
    profile, folder = tmp_path / "accounts", tmp_path / "channels"
    monkeypatch.setattr(gateway, "provision_db", lambda *_: pytest.fail("channel reprovisioned"))
    linked_online.runtime(profile, folder, root, config, initialize=True).state.close()
    assert (root / "db-control").is_file()
    app = linked_online.runtime(profile, folder, root, config)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as c:
        assert c.get("/health").status_code == 200
        assert c.get("/api/agenda").status_code == 401
        assert c.get("/api/real/diagnosis").status_code == 404
        assert c.post("/ops/activate", json={}).status_code in (404, 405)
        assert c.post("/ops/activate", headers=operator).status_code == 404
        private = TestClient(app, base_url="http://127.0.0.1:4186", client=("127.0.0.1", 50000))
        with TestClient(app, base_url="http://127.0.0.1:4186", client=("10.0.0.4", 50000)).stream(
            "GET", "/ready", headers=operator
        ) as denied:
            assert denied.status_code == 404

        class Local:
            def __init__(self, host, port, timeout):
                assert (host, port, timeout) == ("127.0.0.1", 4186, 6)

            def request(self, method, path, *, headers):
                assert (method, path, headers) == ("GET", "/ready", operator)
                self.response = private.get(path, headers=headers)

            def getresponse(self):
                return SimpleNamespace(status=self.response.status_code, read=self.response.read)

            def close(self):
                self.response.close()

        monkeypatch.setattr("http.client.HTTPConnection", Local)
        assert private.get("/ready").status_code == 401
        assert private.get("/ready", headers=operator).json()["paused"]
        assert (
            private.post("/ops/activate", headers=dict(operator, Origin=ORIGIN)).status_code == 404
        )
        with pytest.raises(SystemExit, match="pausado"):
            linked_online.check_channel(tmp_path, config)
        assert private.post("/ops/activate", headers=operator).status_code == 409
        assert private.post("/ops/pause", headers=operator).status_code == 200
        assert private.post("/ops/activate", headers=operator).status_code == 200
        assert not private.get("/ready", headers=operator).json()["paused"]
        linked_online.check_channel(tmp_path, config)
        assert private.post("/ops/pause", headers=operator).status_code == 200
        hook = "/webhooks/ycloud"
        assert c.post(hook, json={}, headers={"Host": "wrong.test"}).status_code == 403
        headers = {"Host": "hooks.agenda.example.test"}
        assert c.post(hook, json={}).status_code == 403
        assert c.get("/api/context", headers=headers).status_code == 403
        assert c.post(hook, json={}, headers=headers).status_code == 403
        (root / "FREEZE").touch()
        assert c.post(hook, json={}, headers=headers).status_code == 503
        assert private.post("/ops/activate", headers=operator).status_code == 409
        assert private.get("/ready", headers=operator).json()["paused"]
        private.close()
    assert len(salon.sent) == 1


def test_two_equal_managers_have_independent_logins_and_a_sealed_roster(
    salon, sessions, offer, fresh, mailbox
):
    from test_agenda_pg import post

    company = salon.state.store.pg.desk.company
    key = salon.state.store.pg.desk.company_key
    primary = salon.state.store.settings.v2_manager
    other = "co-manager@agenda.test"
    cfg = linked_online.LinkedConfig(
        **dict(configuration().model_dump(), company=company.profile.name),
        company_key=key,
        installation_id=salon.state.store.settings.installation_id,
        co_manager=other,
    )
    root = fresh("dual")
    for bad in (primary, cfg.admin, "admin@livia.local", "invalid"):
        with pytest.raises(ValueError):
            linked_online.staff(
                root, cfg.model_copy(update={"co_manager": bad}), company, initialize=True
            )
    assert not root.exists()
    app = linked_online.staff(root, cfg, company, initialize=True)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as c:
        _, _, admin = start(c, mailbox)
        users = {}
        roster = c.get("/api/admin").json()["companies"][0]["managers"]
        assert roster == [primary, other]
        for email in [*roster, "colleague@agenda.test"]:
            c.headers["Authorization"] = "Bearer " + admin
            data = dict(email=email, company=key, role="operator", active=True)
            if email in roster:
                assert c.post("/api/admin/user", json=dict(data, role="reader")).status_code == 403
            assert c.post("/api/admin/user", json=data).json()["invited"]
            _, _, users[email] = enrolled(c, email, mailbox[email][0])
            assert get(c)["manager"] == (email in roster)
        for email in roster:
            c.headers["Authorization"] = "Bearer " + users[email]
            assert get(c)["accounts"] == [{"email": "colleague@agenda.test", "role": "operator"}]
            assert c.get("/api/crm").status_code == 200
            assert c.get("/api/admin").status_code == 403
            for target in roster:
                post(c, "grant", 403, email=target, rights=[])
            post(
                c,
                "staff",
                name="Test " + str(roster.index(email)),
                days=[2],
                start=480,
                end=1140,
                skills=[dict(service="s25", minutes=45)],
            )
        c.headers["Authorization"] = "Bearer " + admin
        row = next(r for r in c.get("/api/admin").json()["users"] if r["email"] == other)
        c.post(
            "/api/admin/user",
            json=dict(
                email=other, role="operator", company=key, active=False, revision=row["revision"]
            ),
        ).raise_for_status()
        c.headers["Authorization"] = "Bearer " + users[other]
        assert c.get("/api/agenda").status_code == 401
        c.headers["Authorization"] = "Bearer " + users[primary]
        assert get(c)["manager"]
    with TestClient(linked_online.staff(root, cfg, company), base_url=ORIGIN, headers=HEADERS) as c:
        assert c.get("/health").status_code == 200
    with pytest.raises(ValueError, match="Identidade"):
        linked_online.staff(root, cfg.model_copy(update={"co_manager": None}), company)
