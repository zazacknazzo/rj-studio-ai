"""Panel actions through signed YCloud, real PG, local Worker and captured providers."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_luna_channel52 import ask, vote
from test_luna_owner54 import setup
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as base

salon = base
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


def chat(lab):
    response = lab.operator.get("/api/state")
    assert response.status_code == 200
    (row,) = response.json()["chats"]
    return row


def wire(row):
    return dict(conversation=row["id"], cursor=row["review"])


def action(lab, row, verb, status=200, **kwargs):
    form = dict(**wire(row), operation=uuid4().hex, confirmed=True, action=verb, **kwargs)
    result = lab.operator.post("/api/real/inbox/action", json=form)
    assert result.status_code == status, result.text
    return form


def answer(lab, text, *, draft=False):
    row = dict(refs=["customer"], events=[], message=text, shown=[], groups=[])
    if not draft:
        row["agenda"] = None
    lab.answers = [("reading52", row), vote()]


def take(salon, tmp_path, monkeypatch, *, max_calls=10):
    lab = setup(salon, tmp_path, monkeypatch, operator_replies=True, max_calls=max_calls)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())
    ask(lab, "Oi", "Como posso ajudar?")
    row = chat(lab)
    assert not row["can_reply"] and not row["suggestible"]
    action(lab, row, "take")
    current = chat(lab)
    assert current["reply_mode"] == "ready" and not current["transferable"]
    assert not current["suggestible"] and not current["resume_pending"]
    return lab


def test_return_latest_once(salon, tmp_path, monkeypatch):
    lab = take(salon, tmp_path, monkeypatch)
    assert post(lab, A, "one", "Queria ir aí") == 204
    stale = chat(lab)
    assert stale["resume_pending"] and stale["suggestible"]
    assert post(lab, A, "two", "Qual o endereço?") == 204
    drain(lab, 1)
    assert len(lab.calls) == 2
    action(lab, stale, "return", 409, resume_pending=True)
    current = chat(lab)
    # Neither an older panel nor an unreviewed cursor can queue a reply.
    action(lab, current, "return", 409)
    form = action(lab, current, "return", resume_pending=True)
    assert lab.operator.post("/api/real/inbox/action", json=form).status_code == 409
    assert post(lab, A, "two", "Qual o endereço?") == 204
    answer(lab, "Você vem de qual bairro?")
    drain(lab, 2)
    assert len(lab.calls) == 4 and len(lab.sent) == 2
    assert lab.sent[-1]["text"]["body"] == "Você vem de qual bairro?"
    assert lab.calls[2]["input"][-1]["content"] == "Qual o endereço?"
    assert not chat(lab)["manual"]
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM operator_returns").fetchone() == (1,)
        assert db.execute(
            "SELECT state,attempt_count FROM message_processing ORDER BY inbound_message_id"
        ).fetchall() == [("completed", 1), ("suppressed", 0), ("completed", 1)]
    action(lab, chat(lab), "take")
    done = chat(lab)
    assert not done["resume_pending"]
    action(lab, done, "return", 409, resume_pending=True)
    action(lab, done, "return")
    drain(lab, 1)
    assert len(lab.calls) == 4 and len(lab.sent) == 2


def test_audited_draft_is_not_an_answer(salon, tmp_path, monkeypatch):
    # Exactly one automatic turn, one draft and one automatic return.
    lab = take(salon, tmp_path, monkeypatch, max_calls=6)
    assert post(lab, A, "next", "Quero saber mais") == 204
    row = chat(lab)
    assert row["can_reply"] and row["suggestible"] and row["resume_pending"]
    answer(lab, "Qual serviço você quer conhecer?", draft=True)
    sealed = lab.state.journal.db_digest
    response = lab.operator.post("/api/real/inbox/suggest", json=wire(row))
    assert response.status_code == 200 and response.json()["ready"], response.text
    assert lab.state.journal.db_digest == sealed
    current = chat(lab)
    assert current["review"] == row["review"]
    assert current["suggestion"]["text"] == "Qual serviço você quer conhecer?"
    assert not current["suggestible"] and current["resume_pending"]
    assert len(lab.sent) == 1 and len(lab.calls) == 4
    assert lab.operator.post("/api/real/inbox/suggest", json=wire(current)).status_code == 409
    action(lab, current, "return", resume_pending=True)
    answer(lab, "Me conta qual serviço você tem em mente.")
    drain(lab, 2)
    assert len(lab.sent) == 2 and len(lab.calls) == 6
    assert lab.sent[-1]["text"]["body"] == "Me conta qual serviço você tem em mente."
    usage = lab.state.store.witness.command("status")["owner_usage"]
    assert usage["calls"] == 6 and usage["submissions"] == 2


def test_answered_by_operator_never_replayed(salon, tmp_path, monkeypatch):
    lab = take(salon, tmp_path, monkeypatch)
    assert post(lab, A, "help", "Pode me ajudar?") == 204
    pending = chat(lab)
    assert pending["resume_pending"]
    form = dict(**wire(pending), operation=uuid4().hex, confirmed=True, text="Pode falar!")
    assert lab.operator.post("/api/real/inbox/reply", json=form).status_code == 200
    action(lab, pending, "return", 409, resume_pending=True)
    answered = chat(lab)
    assert answered["messages"][-1]["author"] == "Equipe"
    assert not answered["resume_pending"] and not answered["suggestible"]
    action(lab, answered, "return")
    drain(lab, 1)
    assert len(lab.calls) == 2 and len(lab.sent) == 2
    ask(lab, "Obrigada", "De nada!")


def test_draft_keeps_the_last_pair_for_return(salon, tmp_path, monkeypatch):
    lab = take(salon, tmp_path, monkeypatch, max_calls=5)
    assert post(lab, A, "next", "Qual é o endereço?") == 204
    row = chat(lab)
    assert row["can_reply"] and row["resume_pending"] and not row["suggestible"]
    assert lab.operator.post("/api/real/inbox/suggest", json=wire(row)).status_code == 409
    assert len(lab.calls) == 2 and len(lab.sent) == 1


def test_new_inbound_invalidates_inflight_personal_draft(salon, tmp_path, monkeypatch):
    lab = take(salon, tmp_path, monkeypatch)
    assert post(lab, A, "first", "Quanto fica?") == 204
    answer(lab, "Para qual serviço?", draft=True)
    started, resume = Event(), Event()
    infer = lab.model.infer

    def slow(*args):
        started.set()
        assert resume.wait(15)
        return infer(*args)

    monkeypatch.setattr(lab.model, "infer", slow)
    with ThreadPoolExecutor(1) as pool:
        job = pool.submit(lab.operator.post, "/api/real/inbox/suggest", json=wire(chat(lab)))
        try:
            assert started.wait(10)
            assert post(lab, A, "more", "É para um corte") == 204
        finally:
            resume.set()
        assert job.result(10).json() == {"ready": False}
    current = chat(lab)
    assert current["suggestible"] and not current["suggestion"] and current["resume_pending"]
    assert len(lab.calls) == 3 and len(lab.sent) == 1


def test_return_while_suggestion_is_running(salon, tmp_path, monkeypatch):
    lab = take(salon, tmp_path, monkeypatch)
    assert post(lab, A, "question", "Posso tirar uma dúvida?") == 204
    before = chat(lab)
    answer(lab, "Claro, pode falar!", draft=True)
    started, resume = Event(), Event()
    infer = lab.model.infer

    def slow(*args):
        started.set()
        assert resume.wait(15)
        return infer(*args)

    with ThreadPoolExecutor(1) as pool, monkeypatch.context() as patch:
        patch.setattr(lab.model, "infer", slow)
        job = pool.submit(lab.operator.post, "/api/real/inbox/suggest", json=wire(before))
        try:
            assert started.wait(10)
            during = chat(lab)
            assert during["preparing_suggestion"] and not during["can_reply"]
            assert during["action"] == "release" and during["resume_pending"]
            assert before["review"] == during["review"]
            action(lab, before, "return", resume_pending=True)
            drain(lab, 1)
            assert len(lab.sent) == 1
        finally:
            resume.set()
        assert job.result(10).json() == {"ready": False}
    assert not chat(lab)["suggestion"]
    answer(lab, "Pode sim. Qual é a sua dúvida?")
    drain(lab, 2)
    assert len(lab.calls) == 5 and len(lab.sent) == 2
    assert lab.sent[-1]["text"]["body"] == "Pode sim. Qual é a sua dúvida?"


def test_previous_desk_upgrades_in_pause_and_requires_a_fresh_inbound(salon, tmp_path, monkeypatch):
    from test_luna_owner54 import release, window

    from rj_studio_ai.livia_pg import maintenance, resumption

    with monkeypatch.context() as old:
        old.setattr(resumption, "migrate", lambda db: None)
        lab = setup(salon, tmp_path, monkeypatch)
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())
    ask(lab, "Oi", "Como posso ajudar?")
    action(lab, chat(lab), "take")
    assert post(lab, A, "earlier", "Mensagem da janela passada") == 204
    assert lab.ops.post("/ops/pause").status_code == 200
    window(lab, operator_replies=True)
    assert lab.ops.post("/ops/activate").status_code == 409
    store = lab.state.store
    before = store.journal.db_digest
    assert maintenance.upgrade(store) and not maintenance.upgrade(store)
    assert store.journal.db_digest != before
    release(lab)
    lab.boot(lab.company)
    assert not lab.state.store.active()
    window(lab, operator_replies=True)
    assert lab.ops.post("/ops/activate").status_code == 200
    previous = chat(lab)
    assert previous["manual"] and previous["reply_mode"] == "personal_waiting"
    assert not previous["resume_pending"] and not previous["suggestible"]
    assert len(previous["messages"]) == 3 and len(lab.sent) == 1
    action(lab, previous, "return", 409, resume_pending=True)
    assert post(lab, A, "more", "E agora?") == 204
    current = chat(lab)
    assert current["can_reply"] and current["resume_pending"]
    action(lab, current, "return", resume_pending=True)
    answer(lab, "Como posso ajudar agora?")
    drain(lab, 1)
    assert len(lab.sent) == 2


def test_rollback_preserves_pause_and_terminal_guard(salon, tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import resumption
    from rj_studio_ai.waha_safety import WahaSafetyError

    lab = take(salon, tmp_path, monkeypatch)
    store = lab.state.store
    assert post(lab, A, "pending", "Ainda tem vaga?") == 204
    row = chat(lab)
    before = store.journal.db_digest
    queue = resumption.queue

    def broken(*args):
        queue(*args)
        raise ValueError("stop before commit")

    with monkeypatch.context() as patch:
        patch.setattr(resumption, "queue", broken)
        action(lab, row, "return", 409, resume_pending=True)
    assert store.journal.db_digest == before
    assert chat(lab)["manual"]
    with pytest.raises(WahaSafetyError), store._connect() as db:
        db.execute("UPDATE message_processing SET state='retryable' WHERE state='suppressed'")
    assert store.journal.db_digest == before
    with store._connect() as db:
        assert db.execute("SELECT count(*) FROM operator_returns").fetchone() == (0,)
    drain(lab, 1)
    assert len(lab.sent) == 1


def test_take_again_before_claim_keeps_one_unanswered_turn(salon, tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import owner_session

    lab = take(salon, tmp_path, monkeypatch)
    assert post(lab, A, "help", "Posso tirar uma dúvida?") == 204
    row = chat(lab)
    store = lab.state.store
    with monkeypatch.context() as last_seconds:
        last_seconds.setattr(owner_session, "monotonic", lambda: store.owner_window.deadline - 4)
        assert not chat(lab)["can_reply"]
        send = dict(**wire(row), text="Sim!", confirmed=True, operation=uuid4().hex)
        assert lab.operator.post("/api/real/inbox/reply", json=send).status_code == 409
        assert not store.journal.manual_attempts
    action(lab, row, "return", resume_pending=True)
    action(lab, chat(lab), "take")
    drain(lab, 1)
    assert len(lab.sent) == 1
    second = chat(lab)
    assert second["resume_pending"]
    action(lab, row, "return", 409, resume_pending=True)
    action(lab, second, "return", resume_pending=True)
    answer(lab, "Claro! Qual é a sua dúvida?")
    drain(lab, 2)
    assert len(lab.calls) == 4 and len(lab.sent) == 2
    with store._connect() as db:
        assert db.execute(
            "SELECT count(*),count(DISTINCT inbound) FROM operator_returns"
        ).fetchone() == (2, 1)


def test_exact_suggestion_is_sent_once_as_operator(salon, tmp_path, monkeypatch):
    lab = take(salon, tmp_path, monkeypatch)
    assert post(lab, A, "question", "Quero fazer o cabelo") == 204
    answer(lab, "O que você tem em mente?", draft=True)
    result = lab.operator.post("/api/real/inbox/suggest", json=wire(chat(lab)))
    assert result.status_code == 200 and result.json()["ready"]
    row = chat(lab)
    draft = row["suggestion"]
    form = dict(
        **wire(row),
        confirmed=True,
        operation=uuid4().hex,
        suggestion_revision=draft["revision"],
        text=draft["text"],
    )
    path = "/api/real/inbox/reply"
    assert lab.operator.post(path, json=dict(form, text="Texto diferente")).status_code == 409
    for _ in range(2):
        assert lab.operator.post(path, json=form).status_code == 200
    final = chat(lab)
    assert final["messages"][-1]["author"] == "Equipe" and not final["resume_pending"]
    assert not final["suggestion"] and not final["suggestible"]
    action(lab, final, "return")
    drain(lab, 1)
    assert len(lab.calls) == 4 and len(lab.sent) == 2
    assert lab.sent[-1]["text"]["body"] == draft["text"]
