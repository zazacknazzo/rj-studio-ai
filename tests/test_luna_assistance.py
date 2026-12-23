"""Panel → sealed PostgreSQL → local witness → captured provider, no external calls."""

import os
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_luna_channel import adapter, approved
from test_pg_pilot import A, drain, post, read
from test_pg_pilot import salon as salon_fixture

salon = salon_fixture
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_WORKER_TEST") != "1" or os.getenv("LIVIA_PG_TEST") != "1",
    reason="disposable PG + local workerd only",
)
API = "/api/real/inbox/"


def enable(lab):
    result = lab.panel.post(
        "/api/real/suggestions-on", json=dict(revision=lab.state.journal.control_revision)
    )
    assert result.status_code == 200, result.text


def form(lab, ref):
    return dict(conversation=ref, cursor=read(lab, conversation=ref)["cursor"])


def control(lab, ref, action):
    request = dict(form(lab, ref), action=action, confirmed=True, operation=uuid4().hex)
    assert lab.panel.post(API + "action", json=request).status_code == 200


def test_suggestion_after_factual_veto(salon):
    lab = salon
    calls = adapter(lab, "invalid")
    assert post(lab, A, "first", "Tem horário?") == 204
    drain(lab, 1)
    ref = read(lab)["items"][0]["id"]
    assert read(lab, conversation=ref)["chat"]["pending"]
    assert len(calls) == 4 and not lab.sent
    enable(lab)
    # Never accept the rejected copy, silently retry a veto or charge a fifth call.
    blocked = read(lab, conversation=ref)
    assert not blocked["suggestion"] and not blocked.get("suggestible")
    assert lab.panel.post(API + "suggest", json=form(lab, ref)).status_code == 409
    assert len(calls) == 4
    calls = adapter(lab, "ok", publish_first=False)
    assert post(lab, A, "follow-up", "Quero combinar o período") == 204
    drain(lab, 1)
    first = read(lab, conversation=ref)
    assert first["suggestible"] and first["reply_mode"] == "take"
    assert not first["can_reply"] and not calls and not lab.sent
    assert lab.panel.post(API + "suggest", json=form(lab, ref)).json() == {"ready": True}
    preview = read(lab, conversation=ref)["suggestion"]
    assert preview["text"] == approved and len(calls) == 2 and not lab.sent
    assert lab.panel.post(API + "suggest", json=form(lab, ref)).status_code == 409
    draft = dict(form(lab, ref), text=approved, operation=uuid4().hex, confirmed=True)
    assert lab.panel.post(API + "reply", json=draft).status_code == 409
    control(lab, ref, "take")
    assert read(lab, conversation=ref)["suggestion"] == preview
    draft.update(form(lab, ref), suggestion_revision=preview["revision"])
    for _ in range(2):
        assert lab.panel.post(API + "reply", json=draft).status_code == 200
    control(lab, ref, "resolve")
    assert read(lab, conversation=ref)["chat"]["paused"]
    control(lab, ref, "return")
    drain(lab, 1)
    assert not read(lab, conversation=ref)["chat"]["paused"]
    assert len(calls) == 2 and len(lab.sent) == 1
    assert lab.sent[0]["to"] == A and lab.sent[0]["text"]["body"] == approved


def test_suggestion_stays_with_its_owner_and_expires_after_mobile_reply(salon):
    from inbox_lab import login
    from test_pg_pilot import B

    lab = salon
    calls = adapter(lab, "ok")
    enable(lab)
    assert post(lab, A, "hold", "Quero falar com uma pessoa") == 204
    drain(lab, 1)
    assert post(lab, A, "more", "Queria combinar o período") == 204
    drain(lab, 1)
    ref = read(lab)["items"][0]["id"]
    assert lab.panel.post(API + "suggest", json=form(lab, ref)).json() == {"ready": True}
    control(lab, ref, "take")
    preview = read(lab, conversation=ref)["suggestion"]
    draft = dict(
        form(lab, ref),
        text=preview["text"],
        suggestion_revision=preview["revision"],
        operation=uuid4().hex,
        confirmed=True,
    )
    assert post(lab, B, "other", "Quero falar com uma pessoa") == 204
    drain(lab, 1)
    other = read(lab)["items"][0]["id"]
    assert other != ref
    assert lab.panel.post(API + "reply", json=draft).status_code == 409
    control(lab, other, "take")
    assert lab.panel.post(API + "reply", json=draft | form(lab, other)).status_code == 409
    assert read(lab, conversation=ref)["suggestion"] == preview
    login(lab.panel, "bia@aurora.test", lab.password)
    assert not read(lab, conversation=ref)["suggestion"]
    assert lab.panel.post(API + "reply", json=draft | form(lab, ref)).status_code == 409
    login(lab.panel, "ana@aurora.test", lab.password)
    draft.update(form(lab, ref))
    assert post(lab, A, "phone", "Já respondi.", "smb.message.echoes") == 204
    assert not read(lab, conversation=ref)["suggestion"]
    assert lab.panel.post(API + "reply", json=draft).status_code == 409
    assert lab.panel.post(API + "reply", json=draft | form(lab, ref)).status_code == 409
    assert len(calls) == 2 and not lab.sent


@pytest.mark.parametrize("salon", ["single"], indirect=True)
def test_general_assistance_after_processing_attempt(salon, monkeypatch):
    """Switch the same synthetic channel to general inbound with a new local grant."""
    import json

    from test_luna_channel import publish
    from test_pg_pilot import B

    from rj_studio_ai.livia_pg import maintenance, pilot, ycloud

    lab = salon
    old = lab.state.store
    assert lab.ops.post("/ops/pause").status_code == 200
    transition = lab.config.with_name("audience.next")
    transition.write_text(
        json.dumps(
            dict(
                audience_epoch=1,
                supervised_pilot=False,
                general_inbound=True,
                ycloud_participants=[A],
            )
        )
    )
    transition.chmod(0o600)
    candidate, data = maintenance.prepare(lab.config)
    audience = pilot.transition(old, candidate)
    for resource in (old, lab.state.journal, lab.state.lease):
        resource.close()
    lab.config.write_text(json.dumps(data))
    lab.boot()
    assert lab.ops.post("/ops/activate").status_code == 409
    proof = lab.proof.parent / audience["digest"]
    proof.write_text(lab.proof.read_text())
    proof.chmod(0o600)
    assert lab.ops.post("/ops/activate").status_code == 200
    calls = adapter(lab, "ok")
    enable(lab)
    with monkeypatch.context() as patch:
        patch.setattr(ycloud, "supports_audit", lambda *args: False)
        assert post(lab, B, "first", "Tenho uma dúvida") == 204
        assert post(lab, B, "second", "Queria combinar o período") == 204
        drain(lab, 1)
    ref = read(lab)["items"][0]["id"]
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT state,attempt_count FROM message_processing ORDER BY inbound_message_id"
        ).fetchall() == [("suppressed", 1), ("suppressed", 0)]
    assert read(lab, conversation=ref)["suggestible"]
    assert lab.panel.post(API + "suggest", json=form(lab, ref)).json() == {"ready": True}
    assert calls[0]["input"][-1]["content"] == "Tenho uma dúvida\nQueria combinar o período"
    control(lab, ref, "take")
    revision = read(lab, conversation=ref)["suggestion"]["revision"]
    draft = dict(
        form(lab, ref),
        text=approved,
        suggestion_revision=revision,
        operation=uuid4().hex,
        confirmed=True,
    )
    assert lab.panel.post(API + "reply", json=dict(draft, text="Substituição")).status_code == 409
    publish(lab)
    assert lab.panel.post(API + "reply", json=draft).status_code == 409
    draft.update(form(lab, ref))
    assert lab.panel.post(API + "reply", json=draft).status_code == 409
    assert not read(lab, conversation=ref)["suggestion"]
    assert not read(lab, conversation=ref).get("suggestible")
    assert post(lab, B, "stop", "PARE") == 204
    assert not read(lab, conversation=ref)["can_reply"]
    assert not read(lab, conversation=ref).get("suggestible")
    assert len(calls) == 2 and not lab.sent
