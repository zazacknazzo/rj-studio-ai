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
