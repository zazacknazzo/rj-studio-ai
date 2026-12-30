"""The appointment receipt alone never authorizes a commercial replacement."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_luna_crm77 import PG, SERVICES, batch, event

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import crm52, crm_leads, free_reply, memory

box = inbox
crm_company = company
DAY = "2033-01-05"


def offer(*keys, token="full"):
    option = dict(
        subject="self", action="book", id=token, day=DAY, stages=[dict(id=k) for k in keys]
    )
    return dict(
        free_crm=True,
        shown=[token],
        reading=dict(agenda=dict(op="slots", subject="self", services=list(keys), day=DAY)),
        evidence=dict(agenda_proof=dict(kind="options", options=[option])),
    )


def receipt(visit="saved", choice="single"):
    return dict(
        free_crm=True,
        commercial_subset=["nail"],
        reading=dict(agenda=dict(op="book", subject="self", services=["cut"], offer=choice)),
        evidence=dict(
            agenda_proof=dict(
                kind="receipt",
                completed="book",
                slot=dict(day=DAY),
                offer=choice,
                saved=dict(id=visit, version=1),
            )
        ),
    )


def group():
    client = batch()
    active = {
        k: dict(service=k, id=k, automatic=True, version=1, stage="interest") for k in SERVICES
    }

    def project(row, events):
        return crm52._offered_group(client, row, events, row["evidence"]["agenda_proof"], active)

    pair = offer("cut", "nail")
    events = [event("query", "cut"), event("query", "nail")]
    assert not project(dict(pair, shown=[]), events)
    client.current["nail"] = active["nail"]
    assert not project(pair, events)
    client.current.clear()
    client.prior["offered_group"] = project(pair, events)
    client.current.update(active)
    assert not project(offer("hair", token="other"), [event("interest", "hair")])
    conversational = dict(evidence=dict(agenda_proof=dict(kind="conversation")))
    assert not project(conversational, [event("interest", "nail")])
    assert project(conversational, []) == client.prior["offered_group"]
    assert project(conversational, [event("introduction")]) == client.prior["offered_group"]
    single = offer("cut", token="single")
    client.prior["offered_group"] = project(single, [event("query", "cut")])
    assert client.prior["offered_group"]["selection"] == ["cut"]
    return client


def test_only_a_reviewed_replacement_with_the_matching_visit_can_archive(monkeypatch):
    client = group()
    linked = dict(client.current.pop("cut"), visit="saved", version=2)

    def execute(sql, args):
        if "care_tasks" in sql:
            return SimpleNamespace(fetchone=lambda: None)
        assert args == (client.customer, "saved")
        return [(linked,)]

    db = SimpleNamespace(execute=execute)

    def verify(row, *events):
        return crm52._replaced_at_booking(
            db, client, row, events, row["evidence"]["agenda_proof"], {"cut"}
        )

    approved = receipt()
    for excluded in (None, [], ["cut"], ["hair"], ["nail", "hair"]):
        assert not verify(dict(approved, commercial_subset=excluded))
    assert not verify(receipt(choice="full"))
    assert not verify(dict(approved, free_crm=False))
    assert not verify(approved, event("callback", "nail"))
    assert not verify(approved, event("interest", "nail"))
    assert not verify(approved, event("choose", "cut", subject="other"))
    assert not verify(offer("cut"))
    client.prior["hold"] = ["nail"]
    assert not verify(approved)
    client.prior["hold"] = []
    original = client.current["nail"]
    for edit in (
        dict(version=3),
        dict(id="other"),
        dict(automatic=False),
        dict(stage="requested"),
        dict(due=DAY),
        dict(action="retornar"),
    ):
        client.current["nail"] = original | edit
        assert not verify(approved)
    client.current["nail"] = original
    linked["id"] = "later"
    assert not verify(approved)
    linked["id"] = "cut"
    assert verify(approved, event("choose", "cut")) == {"nail"}
    writes = []
    monkeypatch.setattr(crm_leads, "put", lambda db, item: writes.append(item))
    outcome = crm52._commercial(
        db,
        client,
        SERVICES,
        [],
        approved=True,
        contact=True,
        booked={"cut"},
        replaced_at_booking=verify(approved),
    )
    assert [x["service"] for x in writes] == ["nail"]
    assert writes[0]["superseded"] and not writes[0].get("withdrawn")
    assert not outcome["blocked"] and not outcome["hold"] and not outcome["withdrawn"]


def test_recheck_requires_the_same_leads_day_and_visible_options():
    client = group()
    active = dict(client.current)
    single = offer("cut", token="later")
    pair = offer("cut", "nail", token="recheck")

    def project(row, after=active):
        return crm52._offered_group(client, row, [], row["evidence"]["agenda_proof"], after)

    assert not project(offer("nail"))
    assert not project(dict(single, shown=[]))
    assert not project(pair, dict(active, nail=dict(id="other")))
    assert project(single)["offers"] == ["later"]
    assert project(pair) == dict(day=DAY, leads={"cut": "cut", "nail": "nail"})
    client.current["nail"] = dict(id="different")
    assert not project(pair)
    client.current.update(active)
    client.prior["offered_group"]["day"] = "2033-01-06"
    assert not project(pair)


@PG
@pytest.mark.parametrize("recheck", [False, True])
def test_only_a_completed_subset_archives_its_sibling_on_the_real_card(box, recheck):
    def receive(data, *events):
        row = box.receive("Teste", *events, suspend=False)
        row.update(data)
        return row

    receive(offer("cut", "nail"), change("query", "cut"), change("query", "nail"))
    box.apply()
    before = box.active()
    assert set(before) == {"cut", "nail"}
    receive(dict(free_crm=True, evidence=dict(agenda_proof=dict(kind="conversation"))))
    box.apply()
    if recheck:
        receive(
            offer("cut", "nail", token="again"), change("query", "cut"), change("query", "nail")
        )
        box.apply()
        receive(offer("cut", token="first"), change("query", "cut"))
        box.apply()
    receive(offer("cut", token="single"), change("query", "cut"))
    box.apply()
    assert box.active() == before
    saved = dict(
        id=uuid4().hex,
        customer=box.person,
        origin="WhatsApp",
        day=DAY,
        status="confirmed",
        items=[dict(service="cut", name="Corte", staff="staff", start=540, end=570, cents=9000)],
        start=540,
        end=570,
        history=[],
        version=1,
        sender=None,
        fit=False,
        note="",
    )
    row = receive(receipt(saved["id"]), change("choose", "cut"))
    with box.store._connect() as db:
        with crm52.agenda_write(db, box.inbound):
            db.execute(
                "INSERT INTO agenda_records(kind,id,body) VALUES('visits',?,?::jsonb)",
                (saved["id"], canonical(saved)),
            )
            crm_leads.scheduled(db, saved, None)
        row["care_snapshot"] = [box.ref, memory.fingerprint(db, box.ref)]
    box.apply()
    assert row["status"] == "approved" and not box.active()
    assert not row["crm"]["hold"] and not row["crm"]["blocked"]
    with box.store._connect() as db:
        leads = {
            x["service"]: x
            for (x,) in db.execute("SELECT body FROM crm_leads WHERE customer=?", (box.person,))
        }
    assert leads["cut"]["visit"] == saved["id"]
    assert leads["nail"]["superseded"] and not leads["nail"].get("withdrawn")
    assert not box.callbacks()


def test_price_for_the_same_rechecked_package_cannot_create_an_interest():
    option = dict(
        id="current",
        subject="self",
        action="book",
        still_available=True,
        previously_offered=True,
        stages=[dict(id="cut"), dict(id="nail")],
    )
    agenda = dict(offers=[option], last_shown=["current"])
    assert not free_reply._standing_quote(dict(agenda, last_shown=[]))
    assert not free_reply._standing_quote(dict(agenda, offers=[option, option]))
    for update in [
        dict(subject="other"),
        dict(action="reschedule"),
        dict(still_available=False),
        dict(previously_offered=False),
        dict(id="older"),
    ]:
        assert not free_reply._standing_quote(dict(agenda, offers=[option | update]))
    row = dict(
        free_crm=True,
        quoted_for="self",
        shown=[],
        standing_quote_services=free_reply._standing_quote(agenda),
        quote=[dict(items=[dict(service=k) for k in ("cut", "nail")])],
        reply_review=dict(approved=True, quote_subject="self", quotes=[dict(ref="price")]),
    )
    current = {k: dict(automatic=True, stage="interest") for k in ("cut", "nail")}
    targets = crm52._existing_quote_targets
    assert targets(row, [], current) == {"cut", "nail"}
    assert not targets(row, [], dict(cut=current["cut"]))
    assert not targets(dict(row, standing_quote_services=["cut"]), [], current)
    assert not targets(dict(row, quoted_for="other"), [], current)
    assert targets(row, [], dict(current, cut=dict(current["cut"], cents=1200))) == {"nail"}
