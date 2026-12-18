import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from rj_studio_ai.livia_local import ORIGIN, create_app


def test_only_local_operator_can_read_the_synthetic_store(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "commercial.db"))
    app = create_app(tmp_path / "demo")
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/api/state").status_code == 401
        client.headers["Authorization"] = "Bearer invalid"
        assert client.get("/api/state").status_code == 401
        client.headers["Authorization"] = "Bearer " + app.state.ticket
        assert client.get("/api/state").json()["chats"] == []
        assert client.get("/api/state", headers={"Host": "untrusted"}).status_code == 403
        assert client.post("/api/action", json={}).status_code == 403
        assert client.get("/.local/secret").status_code == 404
        assert "connect-src 'self'" in client.get("/").text
        assert not (tmp_path / "commercial.db").exists()


def test_six_views_share_loaded_data_without_preview_chats(tmp_path):
    app = create_app(tmp_path / "demo")
    with TestClient(app, base_url=ORIGIN) as client:
        client.headers["Authorization"] = "Bearer " + app.state.ticket
        data = client.get("/api/state").json()
        assert data["counts"] == {"active": 0, "paused": 0, "pending": 0}
        assert data["reviews"]["conhecimento"][0][1].endswith("às 18h.")
        assert data["reviews"]["personalidade"][0] == ["Tom de voz", "Acolhedor"]
        assert "indisponível" in data["reviews"]["conexoes"][0][1]


@pytest.fixture
def operator(tmp_path):
    app = create_app(tmp_path / "demo")
    with TestClient(app, base_url=ORIGIN) as client:
        client.headers.update({"Authorization": "Bearer " + app.state.ticket, "Origin": ORIGIN})
        yield client


def send(client, text, **kwargs):
    response = client.post(
        "/api/action",
        json={
            "action": "customer",
            "admission": client.get("/api/state").json()["admission"],
            "operation": uuid4().hex,
            "text": text,
            **kwargs,
        },
    )
    assert response.status_code == 200, response.text


def chat(client, length=1):
    for _ in range(100):
        chats = client.get("/api/state").json()["chats"]
        if chats and len(chats[0]["messages"]) >= length:
            return chats[0]
        time.sleep(0.05)
    pytest.fail(str(chats))


def test_customer_fragments_and_approved_fact_reach_responses_adapter(operator):
    send(operator, "Oi")
    send(operator, "Qual o horário de atendimento?")
    first = chat(operator, 3)
    assert first["messages"][-1]["text"] == "Atendemos de segunda a sexta, das 9h às 18h."
    first_request = operator.app.state.model.last_request
    assert first_request["input"] == [
        {"role": "user", "content": "Oi\nQual o horário de atendimento?"}
    ]
    assert "Atendemos de segunda a sexta" in first_request["instructions"]
    assert "Faça uma pergunta por vez" in first_request["instructions"]
    send(operator, "Obrigado")
    chat(operator, 5)
    turns = operator.app.state.model.last_request["input"]
    assert {"role": "assistant", "content": first["messages"][-1]["text"]} in turns


def command(current, action, **extra):
    return dict(
        action=action, operation=uuid4().hex, id=current["id"], review=current["review"], **extra
    )


def act(client, payload, status=200):
    response = client.post("/api/action", json=payload)
    assert response.status_code == status, response.text
    return response.json()


def test_resolve_keeps_pause_until_new_confirmed_review(operator):
    send(operator, "Quero falar com uma pessoa")
    waiting = chat(operator, 2)
    assert waiting["pending"]
    take = command(waiting, "take")
    taken = act(operator, take)["chats"][0]
    act(operator, take, 409)
    manual = command(taken, "manual", text="Eu cuido disso.")
    replied = act(operator, manual)["chats"][0]
    act(operator, manual, 409)
    assert len(replied["messages"]) == 3
    assert replied["messages"][-1]["author"] == "Você"
    act(operator, command(replied, "release", confirmed=True), 409)
    resolve = command(replied, "resolve")
    resolved = act(operator, resolve)["chats"][0]
    delayed = dict(
        action="customer",
        admission=operator.get("/api/state").json()["admission"],
        operation=uuid4().hex,
        text="Mensagem atrasada",
    )
    act(operator, {**delayed, "operation": resolve["operation"]}, 409)
    assert resolved["control"] == "human" and not resolved["pending"]
    act(operator, command(resolved, "release"), 409)
    send(operator, "Ainda estou aqui")
    act(operator, command(resolved, "release", confirmed=True), 409)
    act(operator, command(chat(operator), "release", confirmed=True))
    act(operator, delayed, 409)
    send(operator, "Qual o horário?")
    assert len(chat(operator, 6)["messages"]) == 6
    turns = operator.app.state.model.last_request["input"]
    assert any("Eu cuido disso." in turn["content"] for turn in turns)
    assert act(operator, command(chat(operator), "take"))["chats"][0]["issue"] is None


def test_pending_work_is_suppressed_and_duplicate_clicks_conflict(operator, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    event = dict(
        action="customer",
        admission=operator.get("/api/state").json()["admission"],
        operation=uuid4().hex,
        text="Primeira mensagem",
    )
    act(operator, event)
    act(operator, event, 409)
    initial = chat(operator)

    def take(_):
        return operator.post("/api/action", json=command(initial, "take")).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(take, range(2))) == [200, 409]
    paused = chat(operator)
    (tmp_path / "demo/PAUSA").touch()
    assert not operator.get("/api/state").json()["ready"]
    act(operator, command(paused, "release", confirmed=True), 409)
    assert chat(operator)["action"] is None
    (tmp_path / "demo/PAUSA").unlink()
    act(operator, command(chat(operator), "release", confirmed=True))
    time.sleep(1.7)
    assert len(chat(operator)["messages"]) == 1
    assert operator.app.state.model.last_request is None


def test_ingress_before_resume_arriving_late_stays_suppressed(tmp_path):
    from datetime import UTC, datetime

    from rj_studio_ai.livia_local.pipeline import Command, execute
    from rj_studio_ai.livia_local.state import LocalStore

    store = LocalStore(tmp_path / "demo")
    store.running = True
    earlier = datetime.now(UTC)

    def apply(payload, source=None):
        return execute(store, Command.model_validate(payload), source or datetime.now(UTC))[
            "chats"
        ][0]

    def inbound(text):
        return dict(
            action="customer", admission=store.admission(), operation=uuid4().hex, text=text
        )

    first = apply(inbound("Olá"))
    paused = apply(command(first, "take"))
    apply(command(paused, "release", confirmed=True))
    late = inbound("Antes da devolução")
    apply(late, earlier)
    result = store.get_generation(provider="synthetic", provider_message_id=late["operation"])
    assert result.state.value == "suppressed"


def test_write_error_does_not_claim_success(operator, tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "demo/synthetic.sqlite") as db:
        db.execute("""CREATE TRIGGER fail_write BEFORE INSERT ON messages
            BEGIN SELECT RAISE(ABORT,'synthetic write failure'); END""")
    failed = operator.post(
        "/api/action",
        json=dict(
            action="customer",
            admission=operator.get("/api/state").json()["admission"],
            operation=uuid4().hex,
            text="oi",
        ),
    )
    assert failed.status_code == 503
    assert operator.get("/api/state").json()["chats"] == []


def test_audio_decoder_fails_closed_without_prlimit(tmp_path, monkeypatch):
    from test_ycloud_audio import recording

    from rj_studio_ai.ycloud_audio import AudioUnavailable, decode_audio

    def missing_executable(argv, **kwargs):
        assert argv[0] == "prlimit"
        raise FileNotFoundError("prlimit")

    monkeypatch.setattr("subprocess.run", missing_executable)
    with pytest.raises(AudioUnavailable, match="audio_decoder_unavailable"):
        decode_audio(recording(), private_root=tmp_path)
    assert not list(tmp_path.iterdir())


def test_unrelated_database_is_rejected_before_migration(tmp_path):
    import sqlite3

    db = tmp_path / "synthetic.sqlite"
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE unrelated(id)")
    before = db.read_bytes()
    with pytest.raises(ValueError):
        create_app(tmp_path)
    assert db.read_bytes() == before


def test_human_can_take_during_generation(operator, monkeypatch):
    from threading import Event

    started = Event()
    finish = Event()
    original = operator.app.state.model.exchange

    def wait_for_operator(request):
        started.set()
        assert finish.wait(4)
        return original(request)

    monkeypatch.setattr(operator.app.state.model, "exchange", wait_for_operator)
    send(operator, "Oi")
    assert started.wait(5)
    try:
        taken = act(operator, command(chat(operator), "take"))
        assert taken["chats"][0]["control"] == "human"
    finally:
        finish.set()
    time.sleep(0.7)
    assert len(chat(operator)["messages"]) == 1
    assert operator.get("/api/state").json()["ready"]


def test_synthetic_identity_survives_handoff_without_changing_default(operator):
    from rj_studio_ai.livia_persona import LiviaPersona

    send(operator, "Você é IA?")
    answer = chat(operator, 2)["messages"][-1]["text"]
    assert "atendente virtual" in answer and "RJ Studio" not in answer
    assert "RJ Studio" not in operator.app.state.model.last_request["instructions"]
    send(operator, "Você é IA? Quero falar com uma pessoa")
    confirmation = chat(operator, 4)["messages"][-1]["text"]
    assert "atendente virtual" in confirmation and "RJ Studio" not in confirmation
    assert "RJ Studio" in LiviaPersona().instructions


def test_executor_failure_takes_priority_over_pause(tmp_path):
    from rj_studio_ai.livia_local.state import LocalStore

    store = LocalStore(tmp_path / "demo")
    store.pause_file.touch()
    assert store.view()["status"] == "Executor indisponível"
