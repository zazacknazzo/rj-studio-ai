"""Staff-owned workspace. Disposable PostgreSQL, local TLS, local SMTP, no inference."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
import psycopg
from test_agenda_pg import CLIENT, MANAGER, PRO, appointment, get, item, login, post

from rj_studio_ai.livia_pg import agenda, app, cluster

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
DESK = "recepcao@agenda.test"


@pytest.fixture
def fresh(tmp_path):
    paths = []

    def folder(name):
        root = tmp_path / name
        paths.append(root)
        return root

    yield folder
    with cluster.owner() as db:
        for root in paths:
            for token in root.glob("db-*"):
                ident = psycopg.sql.Identifier(cluster.credentials(root, token.name[3:])[0])
                db.execute(psycopg.sql.SQL("DROP DATABASE IF EXISTS {}").format(ident))
                db.execute(psycopg.sql.SQL("DROP ROLE IF EXISTS {}").format(ident))


def panel(root, capture=False):
    return TestClient(
        app.create_app(root, team=True, capture=capture),
        base_url=app.ORIGIN,
        headers={"Origin": app.ORIGIN},
    )


def register(c, root):
    admin = login(c, *(root / "admin.txt").read_text().splitlines())
    c.post(
        "/api/admin/company",
        json=dict(
            name="Figueira",
            limit=10,
            paused=False,
            summary=False,
        ),
    ).raise_for_status()
    (company,) = c.get("/api/admin").json()["companies"]
    assert company["manager"] is None
    key = company["key"]
    users = {email: secrets.token_urlsafe(24) for email in (MANAGER, DESK, PRO)}
    for email, secret in users.items():
        c.post(
            "/api/admin/user",
            json=dict(email=email, password=secret, role="operator", company=key, active=True),
        ).raise_for_status()
    setup = dict(company=key, email=MANAGER)
    c.post("/api/admin/manager", json=setup).raise_for_status()
    assert c.post("/api/admin/manager", json=dict(setup, email=DESK)).status_code == 409
    assert c.get("/api/admin").json()["companies"][0]["manager"] == MANAGER
    return admin, key, users


def grant(c, who, staff, version=None):
    return post(
        c,
        "grant",
        email=who,
        reception=who == DESK,
        version=version,
        rights=[dict(staff=k, read=True, write=True, block=True, fit=False) for k in staff],
    )


def setup(c, credentials):
    login(c, MANAGER, credentials[MANAGER])
    c.post(
        "/api/config", json=dict(action="publish", revision=1, document=dict(services=[]))
    ).raise_for_status()
    hours = dict(start=480, end=1140, days=list(range(1, 8)), breaks=[dict(start=720, end=780)])
    cut = dict(id="cut", name="Corte", minutes=45, cents=9500)
    nail = dict(id="nail", name="Unhas", minutes=30, cents=4000)
    hair = post(
        c,
        "staff",
        name="Ada",
        **hours,
        skills=[dict(service="cut", minutes=45)],
        newServices=[cut, nail],
    )["result"]["id"]
    nails = post(c, "staff", name="Lia", **hours, skills=[dict(service="nail", minutes=30)])[
        "result"
    ]["id"]
    granted = grant(c, DESK, [hair, nails])
    grant(c, PRO, [nails])
    assert len(granted["accounts"]) == 2
    return hair, nails, (date.fromisoformat(granted["today"]) + timedelta(days=3)).isoformat()


def race(*requests):
    start = Barrier(len(requests))

    def run(fn):
        start.wait(timeout=5)
        return fn()

    with ThreadPoolExecutor(len(requests)) as pool:
        assert sorted(pool.map(run, requests)) == [200, 409]


def test_team_access_competition_restart_and_capture(fresh, monkeypatch):
    root = fresh("manual")
    with monkeypatch.context() as guard:

        def forbidden(*args, **kwargs):
            pytest.fail("manual mode created an AI adapter")

        guard.setattr(app, "Simulator", forbidden)
        guard.setattr(app, "Pump", forbidden)
        with panel(root) as c:
            admin, key, users = register(c, root)
            store = c.app.state.pumps[key].store
            assert not store.agenda_demo and not store.local_capture
            hair, nails, day = setup(c, users)
            current = c.get("/api/state").json()
            assert current["manager"] and current["canBook"] and not current["capture"]
            assert (
                c.post(
                    "/api/action",
                    json=dict(
                        action="customer",
                        operation=uuid4().hex,
                        admission=current["admission"],
                        text="Oi",
                    ),
                ).status_code
                == 403
            )
            reception = login(c, DESK, users[DESK])
            assert c.get("/api/state").json()["reception"]
            assert c.get("/api/config").status_code == 403
            assert c.get("/api/admin").status_code == 403
            post(c, "block", staff=hair, day=day, start=840, end=900, reason="Reunião")
            command = dict(
                day=day,
                customer=CLIENT,
                key=uuid4().hex,
                items=[item(hair, 780), item(nails, 825, "nail")],
            )
            post(c, "visit", **command)
            saved = post(c, "visit", **command)
            (original,) = saved["visits"]
            assert original["history"][0]["actor"] == DESK and original["end"] == 855
            post(
                c,
                "visit",
                409,
                day=day,
                id=original["id"],
                version=1,
                **appointment(hair, 840, original["customer"]),
            )
            assert get(c)["visits"] == [original]
            other = post(
                c,
                "visit",
                day=day,
                **appointment(
                    hair, 930, dict(CLIENT, name="Cliente reservada", phone="11000000001")
                ),
            )["result"]["id"]
            manager = login(c, MANAGER, users[MANAGER])

            def last(headers):
                return c.post(
                    "/api/agenda",
                    headers=headers,
                    json=dict(
                        op="visit",
                        day=day,
                        **appointment(hair, 1020),
                        key=uuid4().hex,
                    ),
                ).status_code

            race(lambda: last(manager), lambda: last(reception))
            assert len(get(c)["visits"]) == 3
            pro = login(c, PRO, users[PRO])
            assert get(c)["visits"][0]["partial"] and other not in str(get(c))
            assert "Cliente reservada" not in str(get(c))
            assert "queue" not in c.get("/api/state").json()
            assert c.get("/api/crm").status_code == 403
            assert c.get("/api/memory/" + original["customer"]).status_code == 403
            post(c, "visit", 403, day=day, **appointment(hair, 975))
            c.headers.update(manager)
            grant(c, PRO, [], version=1)
            assert not c.get("/api/agenda", headers=pro).json()["visits"]
            assert not c.get("/api/state", headers=pro).json()["canBook"]
            c.headers.update(admin)
            directory = c.get("/api/admin").json()["users"]
            revoke = next(row for row in directory if row["email"] == PRO)
            c.post("/api/admin/user", json=dict(revoke, active=False)).raise_for_status()
            assert c.get("/api/state", headers=pro).status_code == 401
    with pytest.raises(ValueError, match="exclusiva"):
        app.create_app(root, agenda_demo=True)
    with panel(root, capture=True) as c:
        assert c.get("/api/state", headers=reception).status_code == 401
        login(c, MANAGER, users[MANAGER])
        assert get(c)["visits"][0] == original
        store = c.app.state.pumps[key].store
        assert not store.agenda_demo and store.local_capture
        from rj_studio_ai.livia_pg import assist

        ref = assist.seed(store, "Preciso de ajuda")
        sender = post(c, "customer", conversation=ref, **CLIENT)["result"]["id"]

        def agent(start):
            try:
                agenda.execute(
                    store,
                    None,
                    dict(
                        op="visit",
                        day=day,
                        conversation=ref,
                        key=uuid4().hex,
                        **appointment(hair, start, sender),
                    ),
                    ai=True,
                )
            except HTTPException as exc:
                return exc.status_code
            return 200

        assert agent(840) == 409

        def employee():
            return c.post(
                "/api/agenda",
                json=dict(op="visit", day=day, **appointment(hair, 1095), key=uuid4().hex),
            ).status_code

        race(employee, lambda: agent(1095))
        assert sum(v["start"] == 1095 for v in get(c)["visits"]) == 1
        assert agent(510) == 200
        ai_visit = get(c)["visits"][-1]
        assert ai_visit["history"][0]["actor"] == "Lívia"
        login(c, DESK, users[DESK])
        updated = post(
            c, "visit", day=day, id=ai_visit["id"], version=1, **appointment(hair, 600, sender)
        )["visits"][-1]
        assert updated["version"] == 2
        assert (
            c.post(
                "/api/action", json=dict(action="customer", operation=uuid4().hex, text="oi")
            ).status_code
            == 403
        )
    with panel(root) as c:
        login(c, DESK, users[DESK])
        assert get(c)["visits"][-1] == updated
        with pytest.raises(HTTPException) as error:
            agenda.execute(
                c.app.state.pumps[key].store,
                None,
                dict(
                    op="visit",
                    day=day,
                    key=uuid4().hex,
                    conversation=ref,
                    **appointment(hair, 660, sender),
                ),
                ai=True,
            )
        assert error.value.status_code == 403
        assert c.get("/api/state").json()["chats"][0]["id"] == ref
        assert len(post(c, "visit", **command)["visits"]) == 5
        assert c.app.state.pumps[key].store.used == 0


def certificate(tmp_path):
    from datetime import UTC, datetime
    from ipaddress import ip_address

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]), False
        )
        .sign(key, hashes.SHA256())
    )
    pem = tmp_path / "local.pem"
    private = tmp_path / "private.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private.touch(mode=0o600)
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return str(pem), str(private)


def test_team_tls_and_private_recovery(tmp_path, fresh):
    import re
    import socket
    import ssl
    import time
    from threading import Thread

    import httpx
    import uvicorn

    from checks.livia.mailbox53 import mailbox
    from rj_studio_ai.livia_pg import identity

    def port():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    root = fresh("https")
    for invalid in [
        "http://host.test",
        "https://name@other.test",
        "https://host.test/",
        "https://host.test#x",
        "https://host.test:81234",
        "http://localhost:8000",
    ]:
        with pytest.raises(ValueError):
            identity.validate_origin(invalid)
    cert, key = certificate(tmp_path)
    tls = ssl.create_default_context(cafile=cert)
    admin_port, smtp_port = port(), port()
    origin = f"https://127.0.0.1:{admin_port}"
    boxes = {email: secrets.token_urlsafe(24) for email in (DESK, PRO)}
    with mailbox(boxes, smtp_port=smtp_port, port=port(), certfile=cert, keyfile=key) as inbox:
        workspace = app.create_app(root, team=True, origin=origin, smtp_port=smtp_port, inbox=inbox)
        server = uvicorn.Server(
            uvicorn.Config(
                workspace,
                host="127.0.0.1",
                port=admin_port,
                ssl_certfile=cert,
                ssl_keyfile=key,
                access_log=False,
                proxy_headers=False,
                log_level="error",
                ws="none",
            )
        )
        worker = Thread(target=server.run, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 15
            while not server.started:
                assert worker.is_alive() and time.monotonic() < deadline
                time.sleep(0.025)
            with (
                httpx.Client(
                    base_url=origin,
                    headers={"Origin": origin},
                    trust_env=False,
                    timeout=35,
                    verify=tls,
                ) as c,
                httpx.Client(
                    base_url=inbox, headers={"Origin": inbox}, trust_env=False, verify=tls
                ) as box,
            ):
                assert c.get("/api/context").json()["inbox"] == inbox
                for headers in (
                    {"Origin": "https://outside.test"},
                    {"Host": "elsewhere.test"},
                    {"Origin": "null"},
                    {"Origin": "http://127.0.0.1:4185"},
                ):
                    assert c.post("/api/login", json={}, headers=headers).status_code == 403
                _, _, users = register(c, root)
                old = login(c, DESK, users[DESK])
                new = secrets.token_urlsafe(24)

                def request_code():
                    payload = {"email": DESK}
                    assert c.post("/api/forgot", json=payload).json() == {"ok": True}
                    assert not (root / "mail").exists()
                    assert box.post("/", data=dict(payload, password=boxes[PRO])).status_code == 401
                    assert (
                        box.post(
                            "/",
                            data=dict(payload, password=boxes[DESK]),
                            headers={"Origin": origin},
                        ).status_code
                        == 403
                    )
                    response = box.post("/", data=dict(payload, password=boxes[DESK]))
                    (code,) = re.findall(r"<code>([\w-]{32})</code>", response.text)
                    assert code not in box.post("/", data=dict(email=PRO, password=boxes[PRO])).text
                    return code

                def reset(code):
                    return c.post(
                        "/api/reset", json=dict(email=DESK, password=new, code=code)
                    ).status_code

                assert c.post("/api/forgot", json=dict(email="nobody@agenda.test")).json() == {
                    "ok": True
                }
                expired = request_code()
                with cluster.owner(cluster.credentials(root, "control")[0]) as db:
                    db.execute("UPDATE accounts SET reset_expires=now()-interval '1 second'")
                assert reset(expired) == 400
                replaced = request_code()
                valid = request_code()
                assert reset(replaced) == 400
                with ThreadPoolExecutor(2) as pool:
                    assert sorted(pool.map(reset, [valid, valid])) == [200, 400]
                assert c.get("/api/me", headers=old).status_code == 401
                login(c, DESK, new)
                assert c.get("/api/me").json()["email"] == DESK
                assert c.post("/api/logout", json={}).is_success
                assert c.get("/api/me").status_code == 401
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            assert not worker.is_alive()


def test_team_cold_restore_control_and_memory(tmp_path, fresh):
    import json
    import shutil
    import subprocess
    import time

    from rj_studio_ai.livia_pg import embeddings, memory

    source, target = fresh("source"), fresh("restored")
    with panel(source) as c:
        _, key, users = register(c, source)
        hair, nails, day = setup(c, users)
        login(c, DESK, users[DESK])
        cmd = dict(
            day=day,
            customer=CLIENT,
            key=uuid4().hex,
            items=[item(hair, 780), item(nails, 825, "nail")],
        )
        saved = post(c, "visit", **cmd)
        (visit,) = saved["visits"]
        customer = visit["customer"]
        c.post(
            "/api/tasks",
            json=dict(
                op="create",
                key=uuid4().hex,
                customer=customer,
                reason="Conferir duração",
                due=day,
                owner=DESK,
            ),
        ).raise_for_status()
        queue = c.get("/api/state").json()["queue"]["items"]
        assert queue and queue[0]["reason"] == "Conferir duração"
        store = c.app.state.pumps[key].store
        vector = json.dumps([1] + [0] * 383)
        with store._connect() as db:
            uid = memory.seed(db, customer, "Preferência", "Esmalte cereja", kind="preference")
            db.execute(
                "INSERT INTO memory_embeddings(id,version,model,embedding) "
                "SELECT id,version,?,?::vector FROM care_memory WHERE id=?",
                (embeddings.REVISION, vector, uid),
            )
            receipts = db.execute(
                "SELECT actor,operation,digest,result FROM agenda_receipts ORDER BY actor,operation"
            ).fetchall()
        old = c.headers["Authorization"]
    # The test's own local db, read only while all writers are stopped.
    assert cluster.LOCAL["host"] == "127.0.0.1"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    if os.getenv("GITHUB_ACTIONS") == "true":
        command = ["docker", "exec", "-i", "agenda-ci"]
    else:
        pgpass = tmp_path / "pass"
        pgpass.touch(mode=0o600)
        pgpass.write_text(
            f"127.0.0.1:{cluster.LOCAL['port']}:*:postgres:"
            + (cluster.ROOT / "pg-owner").read_text().strip()
            + "\n"
        )
        env.update(PGHOST="127.0.0.1", PGPORT=str(cluster.LOCAL["port"]), PGPASSFILE=str(pgpass))
        command = []
    begin = time.monotonic()
    backups = {
        name: subprocess.check_output(
            [
                *command,
                "pg_dump",
                "-Fc",
                "-Z0",
                "--no-acl",
                "-U",
                "postgres",
                cluster.credentials(source, name)[0],
            ],
            env=env,
        )
        for name in ["control", key]
    }
    start = time.monotonic()
    target.mkdir(mode=0o700)
    for file in ["team-v1", "witness-" + key]:
        shutil.copy2(source / file, target / file)
    for name, data in backups.items():
        cluster.provision_db(target, name, lambda db: None)
        new = cluster.credentials(target, name)[0]
        assert new != cluster.credentials(source, name)[0]
        subprocess.run(
            [
                *command,
                "pg_restore",
                "--single-transaction",
                "--exit-on-error",
                "--no-owner",
                "--no-acl",
                "-U",
                "postgres",
                "-d",
                new,
            ],
            input=data,
            env=env,
            check=True,
        )
    with panel(target) as c:
        assert c.get("/api/state", headers={"Authorization": old}).status_code == 401
        login(c, DESK, users[DESK])
        assert c.get("/api/state").json()["queue"]["items"] == queue
        assert get(c)["visits"] == [visit]
        assert post(c, "visit", **cmd)["visits"] == [visit]
        with c.app.state.pumps[key].store._connect() as db:
            assert (
                db.execute(
                    "SELECT actor,operation,digest,result FROM agenda_receipts "
                    "ORDER BY actor,operation"
                ).fetchall()
                == receipts
            )
            status = {}
            found = memory.search(db, customer, "consulta", vector, status=status)
            assert status["semantic"] and found[0][0] == uid and found[0][-1] == 1
        assert (
            c.post("/api/memory/search", json=dict(customer=customer, query="cereja")).json()[
                "results"
            ][0]["value"]
            == "Esmalte cereja"
        )
        login(c, PRO, users[PRO])
        assert get(c)["visits"][0]["partial"]
        assert c.get("/api/memory/" + customer).status_code == 403
    print(f"Dump {start - begin:.3f} s, verificação {time.monotonic() - start:.3f} s")


def test_schedule_only(fresh):
    root = fresh("limited")
    with panel(root) as c:
        _, _, users = register(c, root)
        hair, nails, day = setup(c, users)
        rights = [
            dict(staff=k, read=True, write=True, block=False, fit=False) for k in (hair, nails)
        ]
        limited = dict(email=DESK, version=1, scheduleOnly=True, rights=rights)
        post(c, "grant", expected=403, reception=True, **limited)
        post(c, "grant", **limited)
        first = post(c, "visit", day=day, note="Privado", **appointment(hair, 540))
        other = post(c, "customer", name="Mônica", phone="11912345678")["result"]["id"]
        login(c, DESK, users[DESK])
        state = c.get("/api/state").json()
        assert state["restricted"] and not state["chats"]
        for path in ("admin", "config", "crm", "tasks", "memory", "memory/any"):
            assert c.get("/api/" + path).status_code in (403, 404, 405, 422)
        data = get(c)
        assert data["scheduleOnly"] and not data["manager"] and not data["reception"]
        assert not data["grants"] and "accounts" not in data and not data["blockHistory"]
        (customer,) = data["customers"]
        assert customer["phone"] == "•••• 0000" and not customer["preferences"]
        assert other not in str(data) and MANAGER not in str(data)
        (v,) = data["visits"]
        assert not v["note"] and not v["history"]
        assert v["id"] == first["result"]["id"]
        post(c, "customer", expected=403, **CLIENT)
        post(c, "lookup", query="mon", expected=422)
        for q in ("moni", "5678"):
            (found,) = post(c, "lookup", query=q)["matches"]
            assert found["id"] == other and found["phone"] == "•••• 5678"
        change = dict(
            day=day, id=v["id"], version=v["version"], **appointment(hair, 600, customer["id"])
        )
        post(c, "visit", note="novo", expected=403, **change)
        post(c, "visit", **change)
        new = post(c, "visit", day=day, **appointment(hair, 660, other))
        post(c, "status", id=new["result"]["id"], version=1, status="cancelled")
        login(c, MANAGER, users[MANAGER])
        assert get(c)["visits"][0]["note"] == "Privado"
