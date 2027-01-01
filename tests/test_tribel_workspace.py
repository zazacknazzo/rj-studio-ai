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
    assert "businessHours" not in data
    assert details["businessHours"] == web.request("business", owner)["details"]["hours"]
    assert data["scheduleOnly"] and not data["reception"] and not data["manager"]
    assert data["customers"][0]["phone"] == "•••• 0000"
    assert not data["visits"][0]["history"] and "Nota reservada" not in str(data)
    assert "Preferência privada" not in str(data)
    for page in ("team", "business", "crm", "tasks", "tasks/today", "agenda/day", "channel/state"):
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
    assert not web.request("business", owner)["simulated"]
    from tribel_lab import check_business

    staff(web, owner)
    check_business(web, owner)
    staff(web, owner, name="Lara")
    assert not web.request("business", owner)["simulated"]


def test_no_indirect_pipeline_and_do_not_cancel_inbox(web):
    owner, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    data = web.request("agenda", user, visit(user, web, pro))
    contact = data["visits"][0]["customer"]
    lead = dict(
        op="lead",
        key=uuid4().hex,
        customer=contact,
        customerVersion=web.request("crm", user)["customers"][0]["version"],
        service="ret",
        stage="interest",
        action="Proposta reservada",
    )
    web.request("crm", user, lead)
    tasks = web.request("tasks", user)
    assert any(item["source"].startswith("lead:") for item in tasks["items"])
    task = dict(op="create", key=uuid4().hex, customer=contact, reason="Ligar", due=data["today"])
    for _ in range(2):
        web.request("tasks", user, task)
    with web.store.company(owner, write=True) as db:
        assert db.execute("""SELECT count(*) FROM company_events
                    WHERE event='tasks.create'""").fetchone() == (1,)
        db.execute("""UPDATE care_tasks SET source='chat:test',
            body=body || '{"source":"chat:test","kind":"communication"}'
             WHERE source LIKE 'manual:%%'""")
    with web.store.control() as db:
        db.execute("UPDATE plans SET modules=array_remove(modules,'pipeline')")
    customers = web.request("crm", user)
    assert customers["customers"][0]["leads"] == []
    web.request("crm", user, lead, 403)
    tasks = web.request("tasks", user)
    assert tasks["crm"]["customers"][0]["leads"] == []
    assert all(not t["source"].startswith("lead:") for t in tasks["items"])
    assert any(t["source"] == "chat:test" and t["status"] == "open" for t in tasks["items"])
    with web.store.company(owner) as db:
        assert db.execute("""SELECT body->>'status' FROM care_tasks
                WHERE source LIKE 'lead:%%'""").fetchone() == ("open",)
    with web.store.control() as db:
        db.execute("UPDATE plans SET modules=array_remove(modules,'crm')")
    web.request("agenda", user, status=403)
    web.request("tasks", user, status=403)


def test_reception_cannot_transfer_or_reopen_closed_visit(web):
    key, owner = web.signup()
    profile(web, owner)
    pro = staff(web, owner)
    original = visit(owner, web, pro) | {"note": "Equipe somente"}
    appt = web.request("agenda", owner, original)["visits"][0]
    second = web.request(
        "contacts", owner, dict(op="customer", key=uuid4().hex, name="Outra", phone="11000000001")
    )["id"]
    web.request("team", owner, {"email": "desk@solar.test", "role": "agenda"})
    desk = web.enter(web.login("desk@solar.test"), key)
    change = visit(desk, web, pro, at=840) | dict(
        id=appt["id"], version=appt["version"], customer=second
    )
    web.request("agenda", desk, change, 403)
    web.request(
        "agenda", desk, change | {"customer": {"name": "Outra", "phone": "11000000001"}}, 403
    )
    change["customer"] = appt["customer"]
    changed = web.request("agenda", desk, change)["visits"][0]
    assert changed["start"] == 840
    assert web.request("agenda", owner)["visits"][0]["note"] == "Equipe somente"
    with web.store.company(key, write=True) as db:
        db.execute("""UPDATE agenda_records SET body=body || '{"status":"done"}'
                     WHERE kind='visits'""")
    web.request("agenda", desk, change | dict(key=uuid4().hex, version=changed["version"]), 403)
    web.request(
        "agenda",
        desk,
        dict(
            op="status", key=uuid4().hex, id=appt["id"], version=changed["version"], status="booked"
        ),
        403,
    )


def test_working_hours_must_fit_an_actual_service(web):
    _, token = web.signup()
    profile(web, token)
    for minutes, breaks in [(30, []), (60, [dict(start=540, end=600)])]:
        web.request(
            "agenda",
            token,
            dict(
                op="staff",
                key=uuid4().hex,
                name="Exemplo",
                days=[1],
                start=540,
                end=540 + minutes,
                breaks=breaks,
                skills=[dict(service="av1", minutes=60)],
            ),
        )
        assert not web.request("business", token)["staffReady"]
    staff(web, token)
    assert web.request("business", token)["staffReady"]


def test_daily_report_counts_whole_visits_in_company_month(web):
    _, user = web.signup()
    profile(web, user)
    specialist = staff(web, user)
    form = visit(user, web, specialist)
    report = web.request("reports", user)
    assert report["visits_by_day"] == {}
    # Use a future day for the booking, including on the final day of a month.
    form["items"].append(dict(staff=specialist, service="ret", start=600))
    booked = web.request("agenda", user, form)["visits"][0]
    row = web.request("reports", user)
    expected = {form["day"]: 1} if form["day"][:7] == row["month"][:7] else {}
    assert row["visits_by_day"] == expected
    assert row["visits"] == sum(expected.values())
    web.request(
        "agenda",
        user,
        dict(
            op="status",
            key=uuid4().hex,
            id=booked["id"],
            version=booked["version"],
            status="cancelled",
        ),
    )
    assert not web.request("reports", user)["visits_by_day"]
    _, another = web.signup("team@fixture.test", "Exemplo", vertical="agencia")
    restricted = web.request("reports", another)
    assert "visits_by_day" not in restricted and "today" not in restricted
