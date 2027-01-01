"""The same PostgreSQL calendar is used by reception, managers and the assistant."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_lab import isolated, profile, staff, visit, web_fixture  # noqa: F401

pytestmark = isolated


def test_tenant_booking_conflict_and_receipts(web):
    a, owner = web.signup()
    b, other = web.signup("outra@solar.test", "Outro")
    profile(web, owner, price=18000)
    profile(web, other, name="Mia", price=15000)
    one = staff(web, owner)
    two = staff(web, other)
    assert web.request("business", owner)["configured"]
    key = uuid4().hex
    command = visit(owner, web, one, operation=key)

    def compete(packet):
        return web.client.post(
            "/api/agenda", json=packet, headers={"Authorization": "Bearer " + owner}
        )

    rival = visit(owner, web, one)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(compete, [command, rival]))
    assert sorted(r.status_code for r in results) == [200, 409]
    win = next(i for i, r in enumerate(results) if r.status_code == 200)
    replay = web.request("agenda", owner, [command, rival][win])
    assert len(replay["visits"]) == 1
    assert replay["result"] == results[win].json()["result"]
    assert replay["visits"][0]["items"][0]["cents"] == 18000
    assert not web.request("agenda", other)["visits"]
    second = web.request("agenda", other, visit(other, web, two, operation=key))
    assert second["visits"][0]["items"][0]["cents"] == 15000
    forged = web.client.get(
        "/api/agenda", headers={"Authorization": "Bearer " + owner, "X-Company": b}
    )
    assert {s["id"] for s in forged.json()["staff"]} == {one}
    assert a != b


def test_schedule_only_even_with_imported_reception_access(web):
    tenant, owner = web.signup()
    profile(web, owner)
    pro = staff(web, owner)
    booking = visit(owner, web, pro)
    booking["note"] = "Nota reservada da equipe"
    booking["customer"]["preferences"] = "Preferência privada"
    booking["items"].append(dict(staff=pro, service="ret", start=600))
    details = web.request("agenda", owner, booking)
    appt = details["visits"][0]
    assert appt["start"] == 540 and appt["end"] == 630
    email = "calendario@solar.test"
    web.request("team", owner, dict(email=email, role="agenda"))
    with web.store.company(tenant, write=True) as db:
        db.execute(
            """INSERT INTO agenda_records(kind,id,body)
           VALUES ('grants',%s,'{"reception":true,"rights":[]}')""",
            (email,),
        )
    desk = web.enter(web.login(email), tenant)
    data = web.request("agenda", desk)
    assert data["scheduleOnly"] and not data["reception"] and not data["manager"]
    assert data["customers"][0]["phone"] == "•••• 0000"
    assert not data["visits"][0]["history"] and "Nota reservada" not in str(data)
    assert "Preferência privada" not in str(data)
    for page in ("team", "business", "crm", "tasks"):
        web.request(page, desk, status=403)
    for op in ("staff", "grant", "customer", "block"):
        payload = dict(op=op, key=uuid4().hex)
        if op == "customer":
            payload.update(name="Outra", phone="11000000000")
        if op == "block":
            payload.update(staff=pro, day=booking["day"], start=800, end=900, reason="Teste")
        if op == "staff":
            payload.update(days=[1], start=540, end=600, name="Pessoa")
        web.request("agenda", desk, payload, 403)
    web.request("agenda", desk, visit(desk, web, pro, at=840) | {"fit": True}, 403)
    web.request(
        "agenda",
        desk,
        dict(
            op="status", key=uuid4().hex, id=appt["id"], version=appt["version"], status="cancelled"
        ),
    )
    assert web.request("agenda", owner)["visits"][0]["status"] == "cancelled"


@pytest.mark.parametrize("vertical", ["clinica", "agencia", "escritorio"])
def test_crm_tasks_catalog_and_segments(web, vertical):
    _, user = web.signup(vertical=vertical)
    before = web.request("business", user)
    assert before["safeguards"] and not before["configured"]
    profile(web, user)
    data = web.request("business", user)
    if vertical == "agencia":
        assert data["configured"]
        web.request("agenda", user, status=403)
    else:
        assert not data["configured"]
        staff(web, user)
        assert web.request("business", user)["configured"]
    customer = web.request(
        "contacts", user, dict(op="customer", key=uuid4().hex, name="Exemplo", phone="11000000000")
    )["id"]
    crm = web.request("crm", user)
    assert crm["customers"][0]["id"] == customer
    web.request(
        "crm",
        user,
        dict(op="lead", key=uuid4().hex, customer=customer, service="av1", stage="interest"),
    )
    tasks = web.request(
        "tasks",
        user,
        dict(
            op="create",
            key=uuid4().hex,
            customer=customer,
            reason="Rever orçamento",
            due=crm["today"],
        ),
    )
    assert tasks["count"] == 1
    rows = web.request("tasks", user)["items"]
    assert any(t["reason"] == "Rever orçamento" for t in rows)


def test_configuration_and_grant_replay(web):
    tenant, owner = web.signup()
    original = web.request("business", owner)
    body = dict(
        operation=uuid4().hex,
        revision=original["revision"],
        publication=original["publication"],
        details={"assistant": "Lia"},
        document={"services": []},
    )
    saved = web.request("business", owner, body)
    assert web.request("business", owner, body) == saved
    web.request("business", owner, body | dict(operation=uuid4().hex), 409)
    web.request("business", owner, body | dict(details={"assistant": "Outro nome"}), 409)
    profile(web, owner)
    with web.store.company(tenant, write=True) as db:
        db.execute("""UPDATE company_settings SET simulation_revision=revision,
              simulation_policy='beleza:1:sandbox:1',reviewed_at=now()""")
    staff(web, owner)
    assert not web.request("business", owner)["simulated"]
