"""A whole appointment across turns via the reception API and disposable PostgreSQL."""

import os
import secrets

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client, post

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")

DIALOGUE = (
    "Quanto vocês cobram pra fazer pé e mão?",
    "Amanhã tem horário?",
    "As duas que pedi o preço",
    "De tarde, 15h.",
    "A primeira",
    "Confirmo, pode marcar. Sou Noemi Reis.",
)


def setup(c, root):
    d = Reception(c)
    d.setup(root, secrets.token_urlsafe(18))
    extra = [
        dict(id="f-23", name="Pedicure", minutes=45, cents=4500),
        dict(id="f-82", name="Manicure", minutes=30, cents=3000),
    ]
    post(
        c,
        "staff",
        name="Oriana Melo",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service=s["id"], minutes=s["minutes"]) for s in extra],
        newServices=extra,
    )
    return d


def test_whole_visit(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import crm_double

    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")

    def events(body, edition):
        if body != DIALOGUE[0]:
            return []
        return [
            dict(kind="query", service=k, quote=body, when=None, condition=None, subject="self")
            for k in ["f-23", "f-82"]
        ]

    monkeypatch.setattr(crm_double, "events", events)
    root = tmp_path / "full"
    with client(root) as c:
        d = setup(c, root)
        ref = None
        for msg in DIALOGUE:
            assert not d.agenda()["visits"]
            ref, _ = d.send(msg, ref)
        with d.store._connect() as db:
            trace = db.execute(
                """SELECT t.details::jsonb->'evidence'->'agenda_proof',d.state->'request'
                FROM private_turns t LEFT JOIN agenda_dialog d ON d.inbound=t.inbound
                ORDER BY t.inbound"""
            ).fetchall()
        assert len(d.agenda()["visits"]) == 1, trace
