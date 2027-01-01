"""Disposable V7 fixture. No connection to an installation and no usable credentials."""

import os
from contextlib import contextmanager
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from psycopg import sql

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import provision

isolated = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


@contextmanager
def platform(tmp_path, slots=4):
    assert os.getenv("LIVIA_PG_TEST") == "1" and cluster.LOCAL["host"] == "127.0.0.1"
    path = tmp_path / uuid4().hex
    try:
        yield provision.bootstrap(path, slots)
    finally:
        with cluster.owner() as db:
            for file in path.rglob("db-*"):
                assert file.name in {"db-control", "db-company"}
                name, _ = cluster.credentials(file.parent, file.name[3:])
                role = sql.Identifier(name)
                db.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(role))
                db.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(role))


@pytest.fixture(name="store")
def platform_fixture(tmp_path):
    with platform(tmp_path) as storage:
        yield storage


def request_company(store, vertical="beleza"):
    principal, key = uuid4().hex, uuid4().hex
    email = principal + "@studio.test"
    with store.control() as db:
        db.execute(
            "INSERT INTO principals(id,email,verified_at) VALUES (%s,%s,now())", (principal, email)
        )
        db.execute(
            """INSERT INTO tenants(id,name,creator,vertical,plan,state,onboarding_key)
            VALUES (%s,'Ateliê',%s,%s,'sandbox','pending','1')""",
            (key, principal, vertical),
        )
        db.execute(
            """INSERT INTO memberships(tenant,principal,role,enabled)
            VALUES (%s,%s,'owner',true)""",
            (key, principal),
        )
    return key, email
