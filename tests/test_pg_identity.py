"""Authentication, revocation and admin contracts against a disposable control DB."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PostgreSQL")


@pytest.fixture
def system(tmp_path):
    from psycopg import sql

    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.identity import Identity, migrate

    dsn = provision_db(tmp_path, "control", migrate)
    runtime = {}

    @contextmanager
    def provision(company, *, create):
        key = company["key"]
        if create:
            assert key not in runtime
            runtime[key] = dict(revision=0, paused=company["paused"], used=0)
        else:
            state = runtime[key]
            assert state["paused"] == company["expected_paused"]
            assert state["revision"] == company["expected_pause_revision"]
            state.update(paused=company["paused"], revision=state["revision"] + 1)

        yield

    identity = Identity(dsn, tmp_path, provision, runtime.get)
    identity.bootstrap()
    app = FastAPI()
    app.include_router(identity.router)

    @app.get("/read")
    def read(request: Request):
        return identity.authorize(request)

    @app.post("/write")
    def write(request: Request):
        return identity.authorize(request, write=True)

    admin_file = tmp_path / "admin.txt"
    assert admin_file.stat().st_mode & 0o077 == 0
    email, password = admin_file.read_text().splitlines()
    with TestClient(app) as client:
        admin = login(client, email, password)
        yield client, identity, admin, runtime

    with owner() as db:
        ident = sql.Identifier(credentials(tmp_path, "control")[0])
        db.execute(sql.SQL("DROP DATABASE {}").format(ident))
        db.execute(sql.SQL("DROP ROLE {}").format(ident))


def login(client, email, password):
    result = client.post("/api/login", json=dict(email=email, password=password))
    assert result.status_code == 200
    return {"Authorization": "Bearer " + result.json()["token"]}


def test_company_permissions_and_revoke(system):
    client, identity, admin, runtime = system

    def dashboard():
        return client.get("/api/admin", headers=admin).json()

    assert client.get("/read", headers=admin).status_code == 403
    assert client.get("/api/admin").status_code == 401
    a, b = "Alpha", "Beta"
    for name in (a, b):
        result = client.post(
            "/api/admin/company",
            headers=admin,
            json=dict(name=name, limit=88, paused=False, summary=True),
        )
        assert result.status_code == 200
    first, second = dashboard()["companies"]
    assert [item["key"] for item in identity.companies()] == [first["key"], second["key"]]

    def change_company(record):
        body = dict(record, name="Alpha 2", limit=90, paused=True, summary=False)
        del body["used"]
        return client.post("/api/admin/company", headers=admin, json=body).status_code

    runtime[first["key"]]["revision"] += 2
    assert change_company(first) == 409
    current = dashboard()["companies"][0]
    assert change_company(current) == 200
    assert change_company(current) == 409
    assert dashboard()["companies"][0]["paused"]
    assert not dashboard()["companies"][1]["paused"]
    email, password = "person@livia.test", secrets.token_urlsafe(18)
    form = dict(email=email, company=first["key"], role="operator", password=password, active=True)

    def update(user, headers=admin):
        return client.post("/api/admin/user", headers=headers, json=user).status_code

    assert update(dict(form, role="admin")) == 422
    assert update(dict(form, email="admin@livia.local")) == 403
    assert update(form) == 200
    assert update(form) == 409
    operator = login(client, email.upper(), password)
    assert client.post("/write", headers=operator).json()["company"] == first["key"]
    assert update(form, operator) == 403
    assert client.get("/api/admin", headers=operator).status_code == 403
    forged = {**operator, "X-Company": second["key"]}
    assert client.get("/read", headers=forged).status_code == 403
    assert client.get("/read?tenant=x", headers=operator).status_code == 403

    access = dashboard()["users"][0]
    assert "password" not in access
    assert update(dict(access, company=second["key"], role="reader")) == 200
    assert update(access) == 409
    assert client.get("/read", headers=operator).status_code == 401
    reader = login(client, email, password)
    assert client.get("/read", headers=reader).json()["company"] == second["key"]
    assert client.post("/write", headers=reader).status_code == 403
    assert update(dict(dashboard()["users"][0], active=False)) == 200
    assert client.get("/read", headers=reader).status_code == 401
    assert client.post("/api/login", json=dict(email=email, password=password)).status_code == 401


def test_reset_single_use_expiry_and_logout(system, tmp_path):
    client, identity, admin, _ = system
    email, password = (tmp_path / "admin.txt").read_text().splitlines()
    mailbox = tmp_path / "mail" / (email + ".txt")
    unknown = client.post("/api/forgot", json=dict(email="missing@livia.test"))
    assert not list(mailbox.parent.iterdir())

    def forgot():
        response = client.post("/api/forgot", json=dict(email=email))
        assert response.status_code == 200 and response.json() == unknown.json()
        assert mailbox.stat().st_mode & 0o077 == 0
        return mailbox.read_text().strip()

    new_password = secrets.token_urlsafe(18)

    def reset(code):
        return client.post(
            "/api/reset", json=dict(email=email, code=code, password=new_password)
        ).status_code

    expired = forgot()
    with identity._connect() as db:
        db.execute("UPDATE accounts SET reset_expires=now()-interval '1 second'")
    assert reset(expired) == 400
    replaced = forgot()
    code = forgot()
    assert reset(replaced) == 400
    assert client.post("/api/forgot", json=dict(email=email)).status_code == 429
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(reset, [code, code])) == [200, 400]
    assert not mailbox.exists()
    assert client.get("/api/me", headers=admin).status_code == 401
    assert client.post("/api/login", json=dict(email=email, password=password)).status_code == 401
    current = login(client, email, new_password)
    with identity._connect() as db:
        db.execute("UPDATE sessions SET expires=now()-interval '1 second'")
    assert client.get("/api/admin", headers=current).status_code == 401
    fresh = login(client, email, new_password)
    assert client.post("/api/logout", headers=fresh, json={}).status_code == 200
    assert client.get("/api/me", headers=fresh).status_code == 401
    identity.bootstrap()
    assert not (tmp_path / "admin.txt").exists()
    assert login(client, email, new_password)


def test_control_and_companies_have_no_cross_database_access(tmp_path):
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict

    from rj_studio_ai.livia_pg.cluster import owner, provision_db
    from rj_studio_ai.livia_pg.driver import migrate
    from rj_studio_ai.livia_pg.identity import migrate as control

    connections = {}
    try:
        for key, migration in (("control", control), ("A", migrate), ("B", migrate)):
            connections[key] = conninfo_to_dict(provision_db(tmp_path, key, migration))
        with pytest.raises(ValueError, match="banco próprio"):
            provision_db(tmp_path, "A", control)
        for key, config in connections.items():
            with psycopg.connect(**config) as db:
                assert db.execute(
                    "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls OR "
                    "rolreplication OR has_schema_privilege('public','CREATE') OR "
                    "has_database_privilege(current_database(),'TEMPORARY') "
                    "FROM pg_roles WHERE rolname=current_user"
                ).fetchone() == (False,)
                if key != "control":
                    assert db.execute(
                        "SELECT has_table_privilege('livia_schema','INSERT,UPDATE,DELETE')"
                    ).fetchone() == (False,)
            for other, target in connections.items():
                if key != other:
                    with pytest.raises(psycopg.OperationalError, match="permission denied"):
                        psycopg.connect(**dict(config, dbname=target["dbname"]))
    finally:
        with owner() as db:
            for config in connections.values():
                ident = sql.Identifier(config["dbname"])
                db.execute(sql.SQL("DROP DATABASE {}").format(ident))
                db.execute(sql.SQL("DROP ROLE {}").format(ident))
