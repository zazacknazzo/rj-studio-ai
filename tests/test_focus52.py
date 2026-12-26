"""A previous reading can point only at already-authorized history, after delivery."""

import json
import os
import secrets

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client
from test_crm52 import change
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as isolated_salon

from rj_studio_ai.livia_pg import crm52, memory, turn


def test_focus_contains_only_canonical_pointers():
    stamps = [f"2026-06-09 11:03:0{i}.000001" for i in range(6)]
    assert crm52.pointers(["$current", None, "private", 4, stamps[0], *stamps]) == [
        "$current",
        *stamps[:4],
    ]
    assert not crm52.pointers({"text": "private"})


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PostgreSQL")
def test_delivered_focus_after_restart_and_revocation(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    seen = []

    def approved(**kwargs):
        seen.append(kwargs)
        events = []
        if len(seen) == 1:
            events = [change("preference", field="tom", value="violeta", quote=kwargs["message"])]
        return dict(
            source="simulation",
            status="approved",
            evidence={"agenda_proof": {"kind": "conversation"}},
            final="Entendi.",
            audit=dict(approved=True, authorized=True, coherent=True, contact=True),
            events=events,
            focus=["$current", *kwargs["timestamps"][:1]],
        )

    monkeypatch.setattr(turn, "run_turn", approved)
    root = tmp_path / "focus"
    password = secrets.token_urlsafe(24)
    with client(root) as c:
        d = Reception(c)
        d.setup(root, password)
        ref, _ = d.send("Eu prefiro violeta", None)
        assert "focus" not in seen[-1]["facts"]
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        (pump,) = c.app.state.pumps.values()
        store = pump.store
        d.send("Para as mãos", ref)
        first = seen[-1]["timestamps"][0]
        assert seen[-1]["facts"]["focus"] == [first]
        # A conflicting receipt normally blocks the channel. Reproduce that
        # state strictly inside a rolled-back read probe, leaving the delivery
        # fence in force when the responder resumes.
        focus = crm52._focus

        def without_last_receipt(db, *args):
            with db._db.transaction(force_rollback=True):
                db.execute("""UPDATE outbound_deliveries SET status_conflict=1
                    WHERE id=(SELECT max(id) FROM outbound_deliveries)""")
                focus(db, *args)

        with monkeypatch.context() as probe:
            probe.setattr(crm52, "_focus", without_last_receipt)
            d.send("E o acabamento?", ref)
        # The conflicting receipt may not promote its own new pointer.
        assert seen[-1]["facts"]["focus"] == [first]
        d.send("Deixa como estava.", ref)
        assert seen[-1]["facts"]["focus"] == [seen[-1]["timestamps"][-2], first]
        with store._connect() as db:
            key, owner, version = db.execute(
                "SELECT id, customer, version FROM care_memory"
            ).fetchone()
            form = memory.Review(id=key, customer=owner, version=version, action="delete")
            memory.review(db, form, "recepcao@local.test")
        d.send("Pode repetir?", ref)
        assert "focus" not in seen[-1]["facts"]
        assert "violeta" not in str(seen[-1]["history"])
        assert first not in seen[-1]["timestamps"]


salon = isolated_salon


@pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated PostgreSQL and local Worker",
)
@pytest.mark.parametrize("salon", ["external"], indirect=True)
def test_channel_retains_only_pointers_and_allows_empty_focus(salon, monkeypatch):
    from test_luna_channel52 import configure, vote

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    configure(salon)
    for n, text in enumerate(["Vou viajar no sábado.", "Vou adiar a viagem.", "Obrigada."]):
        plan = dict(
            message="Entendi.",
            shown=[],
            refs=["customer"],
            events=[],
            groups=[],
            intake=None,
            focus=[] if n else ["customer"],
        )
        salon.answers = [("reading52", plan), vote()]
        assert post(salon, A, f"focus-{n}", text) == 204
        drain(salon, 1)
        assert not salon.answers and len(salon.sent) == n + 1
        facts = json.loads(salon.calls[-2]["input"][0]["content"])
        assert facts["active_refs"] == (["h0"] if n == 1 else [])
    with salon.state.store._connect() as db:
        details = db.execute("SELECT details::jsonb FROM private_turns ORDER BY inbound").fetchall()
    assert [r["focus"] for (r,) in details] == [["$current"], [], []]
    assert "viajar" not in str(details)
