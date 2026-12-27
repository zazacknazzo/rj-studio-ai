"""A real publication and Luna wire, with an in-memory editorial store and no model I/O."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from threading import RLock
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote
from test_pg_pilot import salon as private_salon

from rj_studio_ai.livia_pg import agenda52, dialogue, owner_workspace, studio, turn

salon = private_salon


@pytest.fixture
def publish():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE publications(version INTEGER PRIMARY KEY, at, document, actor);"
            "CREATE TABLE editorial(singleton INTEGER PRIMARY KEY, revision, active, draft);"
        )
        store = SimpleNamespace(_connect=lambda: db, journal=SimpleNamespace(lock=RLock()))
        profile = studio.Published(store, owner_workspace.BRAND, True)

        def install(doc):
            profile.change("test", studio.Change(action="publish", revision=1, document=doc))
            return studio.Published(store, owner_workspace.BRAND, False)

        yield install


class Availability:
    current = True
    services = ["s25", "s81", "corte"]
    offered = ["opt-1", "opt-2", "opt-3"]

    def run(self, fn, *args):
        if fn == agenda52.context:
            return dict(
                offers=[],
                identity=dict(name_required=True),
                team=[
                    dict(id="a", name="Dara", minutes=dict(s25=45, s81=30)),
                    dict(id="b", name="Eva", minutes=dict(corte=60, luzes=210, escova=45)),
                ],
            )
        assert fn == agenda52.carry
        assert args[1] == self.offered
        return True

    def execute(self, job, approved):
        assert job.op == "slots" and not approved
        options = []
        for key, hour in zip(self.offered, (9, 14, 16), strict=True):
            options.append(
                dict(
                    id=key,
                    day=job.day,
                    action="book",
                    subject="self",
                    finish=f"{hour + 2:02}:15",
                    stages=[
                        dict(id="s25", at=f"{hour:02}:00", professional="Dara", staff="a"),
                        dict(id="s81", at=f"{hour:02}:45", professional="Dara", staff="a"),
                        dict(id="corte", at=f"{hour + 1:02}:15", professional="Eva", staff="b"),
                    ],
                )
            )
        return dict(kind="options", options=options, needs_name=True)


def test_private_publication_reaches_both_author_passes_under_history_pressure(
    publish, monkeypatch
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    profile = publish(owner_workspace.CATALOG)
    history = [
        SimpleNamespace(
            role="customer" if i % 2 == 0 else "assistant",
            at=datetime.now(UTC) - timedelta(minutes=40 - i),
            body="Tô vendo o que fica melhor pra mim. " * 7,
        )
        for i in range(40)
    ]
    history[-2].body = "Queria pé, mão e corte no mesmo dia."
    history[-1].body = "Qual dia fica melhor pra você?"
    args = turn.inputs(
        profile.snapshot(),
        SimpleNamespace(history=history, history_may_be_incomplete=False, appointment_intake=None),
        SimpleNamespace(body="Quinta. Tem que horas e quanto dá tudo?"),
        "lab",
    )
    board = Availability()
    row, calls = run(
        reading(
            agenda=request("slots", services=board.services, day="2027-01-07"),
            groups=[board.services],
        ),
        vote("customer", "prices"),
        repair=dict(message="Os três ficam R$ 185. Tenho 9h, 14h e 16h.", shown=board.offered),
        again=vote("prices", "result", claims=[("price", "prices"), ("availability", "result")]),
        tools=board,
        **args,
    )
    assert row["status"] == "approved" and row["truncated"]
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    for stage in ("generation", "correction"):
        wire = calls[stage]
        assert [t["content"] for t in wire["input"][-3:-1]] == [h.body for h in history[-2:]]
        payload = data(wire)
        voice = payload["voice"]
        assert voice["business"] == owner_workspace.BRAND
        assert voice["strategy"] and voice["expressions"]
        assert "Só diga a hora de saída se ela perguntar" in voice["strategy"]
        assert "destaque chegada e saída" not in voice["strategy"]
        assert "Só informe a hora de saída se a cliente perguntar" in wire["instructions"]
        assert dialogue.CONTINUITY in wire["instructions"]
        assert wire["instructions"].endswith(dialogue.RECEPTION)
        assert voice["examples"] == profile.snapshot()["dialogues"]
        assert len(voice["examples"]) == 2
        assert all(len(e["continuation"]) >= 3 for e in voice["examples"])
        assert voice["examples"][0]["customer"] not in wire["instructions"]
        assert "RJ Studio" not in json.dumps(voice)
        assert len([key for key in payload if key.startswith("service:")]) == 6
        assert payload["service:corte"]["price"]["cents"] == 9500
    assert data(calls["correction"])["voice"] == data(calls["generation"])["voice"]
    assert data(calls["correction"])["prices"][0]["total_cents"] == 18500
    options = data(calls["correction"])["result"]["options"]
    assert [o["finish"] for o in options] == ["11:15", "16:15", "18:15"]
    assert data(calls["reaudit"])["result"]["options"] == options
    for stage in ("audit", "reaudit"):
        assert "voice" not in data(calls[stage])
        assert dialogue.CONTINUITY not in calls[stage]["instructions"]
        assert dialogue.RECEPTION not in calls[stage]["instructions"]
        assert voice["examples"][0]["customer"] not in json.dumps(calls[stage], ensure_ascii=False)
    assert len(json.dumps(calls["generation"], ensure_ascii=False).encode()) <= 26800
    assert all(
        len(json.dumps(w, ensure_ascii=False).encode()) + 1024 <= 32768 for w in calls.values()
    )


def test_first_contact_plans_before_wording_without_irrelevant_context(publish, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    args = turn.inputs(
        publish(owner_workspace.CATALOG).snapshot(),
        SimpleNamespace(history=[], history_may_be_incomplete=False, appointment_intake=None),
        SimpleNamespace(body="Quero mudar o cabelo."),
        "lab",
    )
    board = Availability()
    board.offered = []
    _, calls = run(
        reading("Pensou em cor ou corte?", agenda=None),
        vote("customer"),
        tools=board,
        **args,
    )
    assert list(calls) == ["generation", "audit"]
    first = calls["generation"]
    schema = first["text"]["format"]["schema"]
    fields = list(schema["properties"])
    assert schema["required"] == fields
    assert fields[-1] == "message" and "agenda" in fields and "groups" in fields
    for guide in (
        dialogue.CONTINUITY,
        agenda52.OFFER_GUIDE,
        agenda52.VISIT_GUIDE,
        dialogue.SLOT_STYLE,
    ):
        assert guide not in first["instructions"]
    assert dialogue.RECEPTION in first["instructions"]


def _panel(profile):
    return SimpleNamespace(
        journal=SimpleNamespace(owner_persona="test"),
        settings=SimpleNamespace(
            owner_persona="test", v2_manager=owner_workspace.MANAGER, v2_zone="America/Sao_Paulo"
        ),
        profile=profile,
        gate=SimpleNamespace(plan={"audio": False}),
    )


def test_previous_panel_can_be_maintained_but_needs_its_new_voice_before_activation(publish):
    profile = publish(owner_workspace._LEGACY)
    previous = profile.snapshot()
    pg = _panel(profile)
    assert owner_workspace.sandbox(pg, maintenance=True)
    assert not owner_workspace.sandbox(pg)
    owner_workspace._prepare_voice(profile)
    assert owner_workspace.sandbox(pg)
    assert profile.version == 3
    current = studio.Published(profile.store, owner_workspace.BRAND, False)
    owner_workspace._prepare_voice(current)
    assert current.version == 3
    assert current.snapshot()["catalog"] == previous["catalog"]
    old_hours = previous["document"]["facts"][0]["statement"]
    assert current.snapshot()["document"]["facts"][0]["statement"] == old_hours
    assert current.snapshot()["dialogues"] and not previous["dialogues"]


@pytest.mark.parametrize(
    "previous",
    [owner_workspace._LEGACY, owner_workspace._D39, owner_workspace._D42, owner_workspace._D46],
)
def test_private_publication_never_replaces_a_draft(publish, previous):
    profile = publish(previous)
    draft = profile.edition.model_copy(deep=True)
    draft.personality.expressions = "Teste de edição."
    profile.change("test", studio.Change(action="save", revision=2, document=draft))
    with pytest.raises(ValueError, match="owner_draft_changed"):
        owner_workspace._prepare_voice(profile)
    assert profile.version == 2 and profile.draft == draft


def test_unrecognized_voice_or_catalog_cannot_enter_the_private_channel(publish):
    profile = publish(owner_workspace.CATALOG)
    pg = _panel(profile)
    assert owner_workspace.sandbox(pg)
    owner_workspace._prepare_voice(profile)
    assert profile.version == 2
    profile.edition.personality.expressions += " Alterado."
    assert not owner_workspace.sandbox(pg, maintenance=True)
    assert not owner_workspace.sandbox(pg)


@pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="disposable Postgres and signed loopback Worker only",
)
@pytest.mark.parametrize("salon", ["owner"], indirect=True)
def test_previous_panel_upgrades_on_paused_transfer_before_first_message(
    salon, tmp_path, monkeypatch
):
    from test_luna_channel52 import ask
    from test_luna_owner54 import setup

    original = owner_workspace.setup

    def prior_panel(*args):
        with monkeypatch.context() as previous:
            previous.setattr(owner_workspace, "CATALOG", owner_workspace._LEGACY)
            original(*args)

    monkeypatch.setattr(owner_workspace, "setup", prior_panel)
    lab = setup(salon, tmp_path, monkeypatch)
    assert lab.company.profile.version == 3
    assert not lab.calls and not lab.sent
    calls = ask(lab, "Quero mudar o cabelo.", "Pensou em mudar a cor ou o corte?")
    assert data(calls[0])["voice"]["strategy"] == owner_workspace.CATALOG.personality.strategy
    assert data(calls[0])["voice"]["examples"]
    assert "voice" not in data(calls[1])


def test_cp12_personality_can_only_be_upgraded_intact(publish):
    profile = publish(owner_workspace._CP12)
    before = profile.snapshot()
    assert not owner_workspace.sandbox(_panel(profile))
    owner_workspace._prepare_voice(profile)
    assert profile.version == 3 and owner_workspace.sandbox(_panel(profile))
    assert before["catalog"] == profile.snapshot()["catalog"]
    assert before["dialogues"] != profile.snapshot()["dialogues"]


@pytest.mark.parametrize(
    "previous,version",
    [(owner_workspace._D39, n) for n in (2, 3, 4)]
    + [(owner_workspace._D42, n) for n in (2, 3, 4, 5)]
    + [(owner_workspace._D46, n) for n in (2, 3, 4, 5, 6)],
)
def test_voice_upgrade_keeps_catalog_and_is_idempotent(publish, previous, version):
    profile = publish(previous)
    for revision in range(2, version):
        profile.change(
            "test", studio.Change(action="publish", revision=revision, document=previous)
        )
    assert profile.version == version
    assert owner_workspace.sandbox(_panel(profile), maintenance=True)
    assert not owner_workspace.sandbox(_panel(profile))
    owner_workspace._prepare_voice(profile)
    current = studio.Published(profile.store, owner_workspace.BRAND, False)
    assert current.edition.model_dump(exclude={"personality"}) == previous.model_dump(
        exclude={"personality"}
    )
    assert current.edition.personality != previous.personality
    assert owner_workspace.sandbox(_panel(current))
    owner_workspace._prepare_voice(current)
    assert current.version == version + 1


@pytest.mark.parametrize(
    "prior", [owner_workspace._D39, owner_workspace._D42, owner_workspace._D46]
)
def test_modified_prior_voice_is_never_migrated(publish, prior):
    edited = prior.model_copy(deep=True)
    edited.personality.examples[0].response = "Edição local."
    profile = publish(edited)
    with pytest.raises(ValueError, match="synthetic_profile_required"):
        owner_workspace._prepare_voice(profile)
    assert profile.version == 2 and profile.edition == edited
