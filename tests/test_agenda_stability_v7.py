"""Competing reservations and retried requests against a disposable full desk."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from test_agenda_pg import CLIENT, MANAGER, appointment, get, login
from test_agenda_team53 import DESK, panel, pytestmark, register, setup
from test_agenda_team53 import fresh as fresh  # noqa: F401

pytestmark = pytestmark


def simultaneous(client, attempts):
    gate = Barrier(len(attempts))

    def submit(pair):
        headers, payload = pair
        gate.wait(timeout=15)
        return client.post("/api/agenda", headers=headers, json=payload)

    with ThreadPoolExecutor(len(attempts)) as executor:
        return list(executor.map(submit, attempts))


def test_ten_clients_one_slot_and_retry_after_restart(fresh):
    root = fresh("one-slot")
    with panel(root) as c:
        _, _, users = register(c, root)
        staff, _, day = setup(c, users)
        auth = [login(c, name, users[name]) for name in (DESK, MANAGER)]
        candidates = [
            dict(
                op="visit",
                day=day,
                key=uuid4().hex,
                **appointment(staff, 960, dict(CLIENT, name=f"Pessoa {i}", phone=f"1100000000{i}")),
            )
            for i in range(10)
        ]
        results = simultaneous(c, [(auth[i % 2], payload) for i, payload in enumerate(candidates)])
        assert sorted(r.status_code for r in results) == [200] + [409] * 9
        win = next(i for i, r in enumerate(results) if r.is_success)
        original = results[win].json()["result"]
        assert len(get(c)["visits"]) == 1
        assert len(get(c)["customers"]) == 1
        # A duplicate wave carries the very same idempotency key, not a new request.
        again = simultaneous(c, [(auth[win % 2], candidates[win])] * 10)
        assert all(r.status_code == 200 and r.json()["result"] == original for r in again)
        assert len(get(c)["visits"]) == 1
    with panel(root) as c:
        assert c.get("/api/agenda", headers=auth[win % 2]).status_code == 401
        name = (DESK, MANAGER)[win % 2]
        login(c, name, users[name])
        retry = c.post("/api/agenda", json=candidates[win])
        assert retry.status_code == 200 and retry.json()["result"] == original
        conflict = dict(candidates[win], items=[dict(candidates[win]["items"][0], start=1050)])
        assert c.post("/api/agenda", json=conflict).status_code == 409
        (visit,) = get(c)["visits"]
        assert visit["id"] == original["id"] and visit["version"] == 1
        assert len(visit["history"]) == 1
