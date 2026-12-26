"""V2. Dedicated PostgreSQL companies, independent sessions and capture only."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")

MANAGER = "manager@agenda.test"
READER = "reader@agenda.test"
PRO = "pro@agenda.test"
OTHER = "other@agenda.test"
CLIENT = dict(name="Ana Mel", phone="11000000000", preferences="Sem perfume")


def login(c, email, password):
    response = c.post("/api/login", json=dict(email=email, password=password))
    response.raise_for_status()
    headers = dict(Authorization="Bearer " + response.json()["token"])
    c.headers.update(headers)
    return headers


def get(c):
    response = c.get("/api/agenda")
    response.raise_for_status()
    return response.json()


def post(c, op, expected=200, **params):
    params.setdefault("key", uuid4().hex)
    result = c.post("/api/agenda", json=dict(op=op, **params))
    assert result.status_code == expected, (result.status_code, result.text[:300])
    return result.json()


def item(staff, start, service="cut"):
    return dict(staff=staff, start=start, service=service)


def appointment(staff, start, customer=CLIENT):
    return dict(items=[item(staff, start)], customer=customer)


def client(root):
    from rj_studio_ai.livia_pg.app import ORIGIN, create_app

    return TestClient(
        create_app(root, agenda_demo=True), base_url=ORIGIN, headers={"Origin": ORIGIN}
    )


@pytest.fixture
def company(tmp_path):
    from rj_studio_ai.livia_pg import agenda, cluster

    root = tmp_path / "demo"
    password = secrets.token_urlsafe(20)
    keys = ["control"]
    try:
        with client(root) as c:
            login(c, *(root / "admin.txt").read_text().splitlines())
            for name, email in [("Alameda", MANAGER), ("Esquina", OTHER)]:
                c.post(
                    "/api/admin/company",
                    json=dict(name=name, limit=20, paused=False, summary=False),
                ).raise_for_status()
                key = next(k for k in c.app.state.pumps if k not in keys)
                keys.append(key)
                agenda.manager(c.app.state.pumps[key].store, email)
                users = {email: "operator"}
                if email == MANAGER:
                    users.update({READER: "reader", PRO: "operator"})
                for who, role in users.items():
                    c.post(
                        "/api/admin/user",
                        json=dict(
                            email=who, password=password, role=role, active=True, company=key
                        ),
                    ).raise_for_status()
            login(c, MANAGER, password)
            c.post(
                "/api/config", json=dict(action="publish", revision=1, document=dict(services=[]))
            ).raise_for_status()
            schedule = dict(
                start=480, end=1140, days=list(range(1, 8)), breaks=[dict(start=720, end=780)]
            )
            services = [
                dict(id="cut", name="Corte", minutes=30, cents=9000),
                dict(id="hair", name="Progressiva", minutes=150, cents=30000),
                dict(id="nail", name="Pedicure", minutes=45, cents=4500),
            ]
            skills = [dict(service=s["id"], minutes=s["minutes"]) for s in services]
            first = post(c, "staff", name="Bia", **schedule, skills=skills, newServices=services)
            second = post(c, "staff", name="Lia", **schedule, skills=skills[2:])
            members = [first["result"]["id"], second["result"]["id"]]
            day = (date.fromisoformat(second["today"]) + timedelta(days=1)).isoformat()
        yield root, password, members, day, keys[1]
    finally:
        with cluster.owner() as db:
            for company in keys:
                ident = psycopg.sql.Identifier(cluster.credentials(root, company)[0])
                db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
                db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))


def test_atomic_group_wait_and_recovery(company):
    root, password, (hair, nail), day, _ = company
    with client(root) as c:
        session = login(c, MANAGER, password)
        login(c, MANAGER, password)
        customer = post(c, "customer", **CLIENT)["result"]["id"]
        cut = post(c, "visit", day=day, **appointment(hair, 780, customer))
        assert cut["visits"][0]["end"] == 810
        assert c.get("/api/agenda", headers=session).json()["visits"] == cut["visits"]
        post(c, "pairs", version=1, pairs=[["hair", "nail"]])
        group = [item(hair, 810, "hair"), item(nail, 840, "nail")]
        block = post(c, "block", staff=nail, day=day, start=870, end=900, reason="Folga")
        refused = post(c, "visit", 409, day=day, customer=CLIENT, items=group)
        assert refused["detail"]["alternatives"]
        assert len(get(c)["customers"]) == 1
        post(c, "unblock", id=block["result"]["id"])
        payload = dict(day=day, customer=customer, items=group, key=uuid4().hex)
        created = post(c, "visit", **payload)
        assert post(c, "visit", **payload)["visits"] == created["visits"]
        post(c, "visit", 409, **payload, note="changed")
        v = created["visits"][-1]
        assert (v["start"], v["end"]) == (810, 960)
        assert sum(i["cents"] for i in v["items"]) == 34500
        post(c, "visit", 409, day=day, **appointment(hair, 840))
        post(c, "block", staff=nail, day=day, start=1020, end=1035, reason="Pausa")
        target = dict(id=v["id"], version=v["version"])
        refused = post(
            c,
            "visit",
            409,
            day=day,
            **target,
            customer=customer,
            items=[item(hair, 960, "hair"), item(nail, 990, "nail")],
        )
        assert refused["detail"]["alternatives"]
        assert get(c)["visits"][-1] == v
        cancel = dict(**target, status="cancelled", key=uuid4().hex)
        cancelled = post(c, "status", **cancel)
        post(c, "status", 409, **target, status="confirmed")
        assert len(cancelled["visits"][-1]["history"]) == 2
    with client(root) as c:
        login(c, MANAGER, password)
        repeated = post(c, "status", **cancel)
        assert repeated["visits"] == cancelled["visits"]
        staff = repeated["staff"][0]
        for key in ("write", "block", "fit"):
            staff.pop(key)
        staff["skills"][1].update(waitStart=30, waitEnd=60)
        post(c, "staff", **staff)
        post(c, "staff", 409, **staff)
        post(c, "visit", day=day, customer=customer, items=group)
        for minute in (825, 855):
            post(c, "visit", 409, day=day, **appointment(hair, minute))
        post(c, "visit", day=day, **appointment(hair, 840))
        post(c, "visit", 409, day=day, **appointment(hair, 840))
        fit = post(c, "visit", day=day, fit=True, **appointment(hair, 840))["visits"][-1]
        assert fit["fit"] and fit["history"][0]["actor"] == MANAGER
        post(c, "visit", 409, day=day, fit=True, **appointment(hair, 720))


def test_access_scope_and_hidden_history(company):
    root, password, (hair, nail), day, _ = company
    with client(root) as c:
        login(c, MANAGER, password)
        rights = [dict(staff=hair, read=True, write=True, block=False, fit=False)]
        for email in (READER, PRO):
            post(c, "grant", email=email, home=hair, rights=rights)
        post(c, "grant", 403, email=OTHER, rights=rights)
        private = post(c, "visit", day=day, items=[item(nail, 510, "nail")], customer=CLIENT)
        other = private["visits"][0]
        post(c, "pairs", version=1, pairs=[["hair", "nail"]])
        group = post(
            c,
            "visit",
            day=day,
            customer=CLIENT,
            note="hidden",
            items=[item(hair, 810, "hair"), item(nail, 840, "nail")],
        )
        shared = group["visits"][1]
        login(c, READER, password)
        reader = get(c)
        assert len(reader["staff"]) == 1 and not reader["staff"][0]["write"]
        post(c, "visit", 403, day=day, **appointment(hair, 780))
        login(c, PRO, password)
        scoped = get(c)
        assert scoped["home"] == hair and not scoped["manager"]
        assert len(scoped["visits"]) == len(scoped["customers"]) == 1
        clipped = scoped["visits"][0]
        assert clipped["partial"] and not clipped["note"] and not clipped["history"]
        assert len(clipped["items"]) == 1 and clipped["items"][0]["staff"] == hair
        assert c.get("/api/config").status_code == 403
        assert c.get("/api/state").json()["chats"] == []
        assert c.get("/api/agenda", headers={"X-Company": "forged"}).status_code == 403
        post(c, "grant", 403, email=PRO, rights=rights)
        post(c, "visit", 403, day=day, **appointment(hair, 780, other["customer"]))
        post(c, "visit", 403, day=day, fit=True, **appointment(hair, 780))
        post(c, "visit", 403, day=day, items=[item(nail, 780, "nail")], customer=CLIENT)
        for visit in (shared, other):
            post(c, "status", 403, id=visit["id"], version=1, status="cancelled")
        post(c, "block", 403, staff=hair, day=day, start=1000, end=1015, reason="Saída")
        post(c, "visit", day=day, **appointment(hair, 780))
        login(c, MANAGER, password)
        post(
            c,
            "visit",
            id=other["id"],
            version=1,
            day=day,
            **appointment(hair, 1000, other["customer"]),
        )
        login(c, PRO, password)
        moved = next(v for v in get(c)["visits"] if v["id"] == other["id"])
        assert not moved["history"]
        login(c, OTHER, password)
        assert not get(c)["staff"] and not get(c)["customers"]
        post(c, "status", 403, id=shared["id"], version=1, status="confirmed")
        post(c, "visit", 403, day=day, **appointment(hair, 780, shared["customer"]))


def test_reception_and_capture_same_slot(company):
    from rj_studio_ai.livia_pg import agenda

    root, password, (hair, _), day, key = company
    with client(root) as c:
        login(c, MANAGER, password)
        store = c.app.state.pumps[key].store
        admission = c.get("/api/state").json()["admission"]
        c.post(
            "/api/action",
            json=dict(action="customer", operation=uuid4().hex, admission=admission, text="Olá"),
        ).raise_for_status()
        opaque = c.get("/api/state").json()["chats"][0]["id"]
        sender = post(c, "customer", conversation=opaque, **CLIENT)["result"]["id"]
        start = Barrier(2)
        payload = dict(op="visit", day=day, **appointment(hair, 780, sender), conversation=opaque)

        def ai():
            start.wait()
            try:
                return agenda.execute(store, None, dict(payload, key=uuid4().hex), ai=True)[
                    "result"
                ]
            except HTTPException as exc:
                assert exc.status_code == 409
                return exc.detail

        def human():
            start.wait()
            data = c.post(
                "/api/agenda",
                json=dict(op="visit", day=day, **appointment(hair, 780), key=uuid4().hex),
            )
            assert data.status_code in (200, 409)
            return data.json()["result" if data.is_success else "detail"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda request: request(), [ai, human]))
        assert sum("id" in result for result in outcomes) == 1
        assert next(r for r in outcomes if "alternatives" in r)["alternatives"][0]["start"] == 810
        assert len(get(c)["visits"]) == 1
        for update in (dict(fit=True), dict(conversation=uuid4().hex)):
            with pytest.raises(HTTPException) as exc:
                agenda.execute(store, None, dict(payload, key=uuid4().hex, **update), ai=True)
            assert exc.value.status_code == 403


def test_publication_and_personalized_durations(company):
    root, password, (hair, _), day, _ = company
    with client(root) as c:
        login(c, MANAGER, password)
        current = c.get("/api/config").json()
        draft = current["draft"]
        draft["services"].extend(
            [
                dict(
                    id="probe",
                    name="Avaliação",
                    status="active",
                    availability="available",
                    duration="variable",
                    price=dict(kind="evaluation"),
                ),
                dict(
                    id="shade",
                    name="Tonalização",
                    status="active",
                    availability="available",
                    duration="variable",
                    price=dict(
                        kind="variant",
                        variants=[
                            dict(id="long", name="Longo", cents=24500),
                            dict(id="short", name="Curto", cents=16000),
                        ],
                    ),
                ),
            ]
        )
        published = c.post(
            "/api/config", json=dict(action="publish", revision=current["revision"], document=draft)
        ).json()
        draft["services"][0]["price"]["cents"] = 100
        c.post(
            "/api/config", json=dict(action="save", revision=published["revision"], document=draft)
        ).raise_for_status()
        form = dict(day=day, customer=CLIENT, items=[item(hair, 780, "shade:long")])
        post(c, "visit", 422, **form)
        state = get(c)
        staff = state["staff"][0]
        for key in ("write", "block", "fit"):
            staff.pop(key)
        staff["skills"].append(dict(service="shade:long", minutes=90))
        staff["skills"].append(dict(service="probe", minutes=15))
        post(c, "staff", **staff, newServices=[dict(id="new", name="Novo", minutes=30, cents=9000)])
        prices = {s["id"]: s["cents"] for s in get(c)["services"]}
        assert prices["probe"] is None and prices["cut"] == 9000
        assert c.get("/api/config").json()["draft"]["services"][0]["price"]["cents"] == 100
        post(c, "visit", 409, **form, publication=state["publication"])
        post(
            c,
            "visit",
            409,
            day=day,
            customer=CLIENT,
            items=[dict(form["items"][0], staffVersion=1)],
        )
        post(c, "visit", 422, day=day, customer=CLIENT, items=[item(hair, 780, "shade:short")])
        visit = post(c, "visit", **form)["visits"][0]
        assert visit["end"] == 870 and visit["items"][0]["cents"] == 24500


def test_future_only_and_first_valid_opening(company):
    """The panel, a replay and a forged request cannot create a past appointment."""
    root, password, (hair, nail), day, _ = company
    with client(root) as c:
        login(c, MANAGER, password)
        state = get(c)
        past = (date.fromisoformat(state["today"]) - timedelta(days=1)).isoformat()
        for overrides in ({}, {"fit": True}, {"status": "done"}):
            post(c, "visit", 409, day=past, **appointment(hair, 780), **overrides)
        assert not get(c)["customers"]
        assert not post(c, "next", day=past)["alternatives"]
        assert not post(c, "next", day=day, start=1111)["alternatives"]
        assert not post(c, "next", day=day, staff=[nail], service="cut")["alternatives"]
        post(c, "block", day=day, staff=hair, start=480, end=1109, reason="Curso")
        opening = post(c, "next", day=day, service="cut")["alternatives"][0]
        assert opening == dict(day=day, staff=hair, service="cut", start=1109, end=1139)
        v = post(c, "visit", day=day, **appointment(hair, 1109))["visits"][0]
        assert not post(c, "next", day=day, staff=[hair])["alternatives"]
        assert post(c, "next", day=day)["alternatives"][0]["staff"] == nail
        post(c, "visit", 409, id=v["id"], version=1, day=past, **appointment(hair, 780))
        assert get(c)["visits"] == [v]
        rights = [dict(staff=hair, read=True, write=True, block=False, fit=False)]
        post(c, "grant", email=PRO, rights=rights)
        login(c, PRO, password)
        post(c, "next", 403, day=day, staff=[nail])
        assert not post(c, "next", day=day)["alternatives"]


def test_same_customer_overlap_requires_manager_pair_even_across_visits(company):
    root, password, (hair, nail), day, _ = company
    with client(root) as c:
        login(c, MANAGER, password)
        person = post(c, "customer", **CLIENT)["result"]["id"]
        group = [item(hair, 810, "hair"), item(nail, 840, "nail")]
        post(c, "visit", 422, day=day, customer=person, items=group)
        post(c, "slots", 422, day=day, customer=person, items=group)
        pair = [["hair", "nail"]]
        for invalid in ([["cut", "cut"]], [["cut", "missing"]], [*pair, ["nail", "hair"]]):
            post(c, "pairs", 422, version=1, pairs=invalid)
        state = post(c, "pairs", version=1, pairs=[["nail", "hair"]])
        assert state["pairs"] == pair and state["pairsVersion"] == 2
        post(c, "pairs", 409, version=1, pairs=[])
        second = state["staff"][1]
        for key in ("write", "block", "fit"):
            second.pop(key)
        second["skills"].append(dict(service="cut", minutes=30))
        post(c, "staff", **second)
        both = [item(hair, 810), item(nail, 825)]
        post(c, "visit", 422, day=day, customer=person, items=both, fit=True)
        post(c, "visit", day=day, customer=person, items=[both[0]])
        post(c, "visit", 409, day=day, customer=person, items=[both[1]], fit=True)
        opening = post(c, "next", day=day, start=825, staff=[nail], customer=person)
        assert opening["alternatives"][0]["start"] == 840
        post(c, "visit", day=day, customer=person, items=[item(hair, 900, "hair")])
        post(c, "visit", day=day, customer=person, items=[item(nail, 930, "nail")])
        post(c, "pairs", version=2, pairs=[])
        post(c, "visit", 409, day=day, customer=person, items=[item(nail, 990, "nail")])
        login(c, PRO, password)
        post(c, "pairs", 403, version=3, pairs=pair)


def test_explicit_link_preserves_history_and_never_reassigns(company):
    root, password, (hair, _), day, _ = company
    with client(root) as c:
        login(c, MANAGER, password)
        admission = c.get("/api/state").json()["admission"]
        c.post(
            "/api/action",
            json=dict(action="customer", operation=uuid4().hex, admission=admission, text="Olá"),
        ).raise_for_status()
        opaque = c.get("/api/state").json()["chats"][0]["id"]
        first, second = (post(c, "customer", **CLIENT)["result"]["id"] for _ in range(2))
        command = dict(id=second, version=1, conversation=opaque)
        post(c, "link", 409, **command)
        assert not any(p["conversation"] for p in get(c)["customers"])
        visit = post(c, "visit", day=day, **appointment(hair, 780, second))["visits"][0]
        login(c, PRO, password)
        post(c, "link", 403, **command)
        login(c, MANAGER, password)
        post(c, "link", 403, id=second, version=1, conversation=uuid4().hex)
        post(c, "link", 409, id=second, version=4, conversation=opaque)
        updated = post(c, "link", **command)
        assert updated["customers"][0]["conversation"] is None
        assert updated["customers"][1] == dict(**CLIENT, id=second, version=2, conversation=opaque)
        assert updated["visits"] == [visit]
        post(c, "link", 409, id=first, version=1, conversation=opaque)
        post(c, "customer", 403, id=second, version=2, conversation=None, **CLIENT)
        post(c, "customer", 403, id=first, version=1, conversation=opaque, **CLIENT)
        login(c, OTHER, password)
        post(c, "link", 403, **command)
    with client(root) as c:
        login(c, MANAGER, password)
        assert get(c)["customers"] == updated["customers"]
        assert get(c)["visits"] == [visit]


def test_absence_and_holiday_are_atomic_scoped_and_audited(company):
    root, password, (hair, nail), day, _ = company
    last = (date.fromisoformat(day) + timedelta(days=2)).isoformat()
    opening = dict(day=day, start=0, end=1440, until=last)
    holiday = dict(**opening, all=True, kind="Feriado", reason="Fechado para a equipe")
    with client(root) as c:
        login(c, MANAGER, password)
        rights = [dict(staff=hair, read=True, write=True, block=True, fit=False)]
        post(c, "grant", email=PRO, rights=rights)
        visit = post(c, "visit", day=last, items=[item(nail, 900, "nail")], customer=CLIENT)
        post(c, "block", 409, **holiday)
        assert not get(c)["blocks"] and not get(c)["blockHistory"]
        post(c, "status", id=visit["result"]["id"], version=1, status="cancelled")
        created = post(c, "block", **holiday)
        assert len(created["blocks"]) == 6
        assert created["blockHistory"][0]["count"] == 3
        assert not post(c, "next", day=day)["alternatives"]
        release = created["result"]["ids"]
        login(c, PRO, password)
        post(c, "block", 403, **holiday)
        post(c, "unblock", 403, id=release[0])
        post(c, "unblock", 403, id=release[0], series=True)
        post(c, "block", 409, **opening, staff=hair, reason="Curso")
        post(c, "visit", 409, day=day, **appointment(hair, 780))
        scoped = get(c)
        assert len(scoped["blocks"]) == 3 and not scoped["blockHistory"]
        assert all(b["reason"] == "Salão fechado" and "actor" not in b for b in scoped["blocks"])
        login(c, MANAGER, password)
        one = post(c, "unblock", id=release[1])
        assert len(one["blocks"]) == 4
        assert not post(c, "unblock", id=release[0], series=True)["blocks"]
        login(c, PRO, password)
        absent = post(c, "block", staff=hair, kind="Ausência", reason="Curso", **opening)
        assert len(absent["blocks"]) == 3
        login(c, MANAGER, password)
        assert post(c, "next", day=day)["alternatives"][0]["staff"] == nail
        post(c, "visit", 409, day=day, fit=True, **appointment(hair, 780))
        post(c, "unblock", id=absent["result"]["id"], series=True)
    with client(root) as c:
        login(c, MANAGER, password)
        state = get(c)
        assert not state["blocks"]
        assert [(e["action"], e["actor"], e["count"]) for e in state["blockHistory"]] == [
            ("unblock", MANAGER, 3),
            ("block", PRO, 3),
            ("unblock", MANAGER, 2),
            ("unblock", MANAGER, 1),
            ("block", MANAGER, 3),
        ]


def test_receipt_does_not_outlive_rights_or_authorize_another_recipient(company):
    from rj_studio_ai.livia_pg import agenda

    root, password, (hair, _), day, key = company
    with client(root) as c:
        login(c, MANAGER, password)
        rights = [dict(staff=hair, read=True, write=True, block=True, fit=False)]
        post(c, "grant", email=PRO, rights=rights)
        login(c, PRO, password)
        command = dict(day=day, key=uuid4().hex, **appointment(hair, 780))
        original = post(c, "visit", **command)["result"]
        assert post(c, "visit", **command)["result"] == original
        login(c, MANAGER, password)
        post(c, "grant", email=PRO, version=1, rights=[])
        login(c, PRO, password)
        post(c, "visit", 403, **command)
        login(c, MANAGER, password)
        admission = c.get("/api/state").json()["admission"]
        c.post(
            "/api/action",
            json=dict(action="customer", operation=uuid4().hex, admission=admission, text="Olá"),
        ).raise_for_status()
        opaque = c.get("/api/state").json()["chats"][0]["id"]
        sender = post(c, "customer", conversation=opaque, **CLIENT)["result"]["id"]
        visit = post(c, "visit", day=day, sender=sender, **appointment(hair, 840))["visits"][-1]
        with pytest.raises(HTTPException) as exc:
            agenda.execute(
                c.app.state.pumps[key].store,
                None,
                dict(
                    op="status",
                    id=visit["id"],
                    key=uuid4().hex,
                    version=1,
                    conversation=opaque,
                    status="cancelled",
                ),
                ai=True,
            )
        assert exc.value.status_code == 403
        assert get(c)["visits"][-1] == visit
