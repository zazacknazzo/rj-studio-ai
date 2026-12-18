from dataclasses import replace

from fastapi.testclient import TestClient

from rj_studio_ai.livia_local.companies import ORIGIN, create_companies


def headers(app, account):
    return {"Authorization": "Bearer " + app.state.accounts.tickets[account], "Origin": ORIGIN}


def test_membership_and_expiry(tmp_path):
    app = create_companies(tmp_path / "private")
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/api/state").status_code == 401
        for key in "ABC":
            for role in ("reader", "operator"):
                auth = headers(app, f"{key}-{role}")
                data = client.get("/api/state", headers=auth).json()
                assert data["company"] == "Empresa " + key
                assert data["writable"] == (role == "operator")
                assert client.get("/api/state?tenant=B", headers=auth).status_code == 401
                assert (
                    client.get(
                        "/api/state", headers={**auth, "X-Channel": "simulation-B"}
                    ).status_code
                    == 401
                )
        accounts = app.state.accounts
        auth = headers(app, "A-operator")
        member = accounts.members.pop("A-operator")
        assert client.get("/api/state", headers=auth).status_code == 401
        accounts.members["A-operator"] = replace(member, channel="simulation-B")
        assert client.get("/api/state", headers=auth).status_code == 401
        accounts.members["A-operator"] = member
        accounts.expires = 0
        assert client.get("/api/state", headers=auth).status_code == 401
