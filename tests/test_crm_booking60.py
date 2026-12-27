"""The committed composition owns the outcome, even without an earlier CRM event."""

import pytest

pytest.importorskip("psycopg")
from rj_studio_ai.livia_pg import crm_leads


@pytest.mark.parametrize(
    "origin,sender,expect",
    [("WhatsApp", None, True), ("Recepção", None, False), ("WhatsApp", "other", False)],
)
def test_only_new_self_booking_completes_the_record(monkeypatch, origin, sender, expect):
    visit = dict(
        id="visit",
        customer="me",
        sender=sender,
        origin=origin,
        history=[{"at": "2026-12-28T10:00:00-03:00"}],
        items=[dict(service=k, name=k.upper()) for k in ("a", "b", "b", "c:x")],
    )
    existing = crm_leads.new_interest("me", dict(id="a", name="A"))
    existing.update(version=4, stage="quoted", cents=4300)
    saved = {existing["id"]: existing}

    class Db:
        def execute(self, sql, args):
            assert args == ("visit",)
            return [(row,) for row in saved.values() if row["visit"] == "visit"]

    monkeypatch.setattr(
        crm_leads,
        "active",
        lambda db, key: {
            v["service"]: v for v in saved.values() if not v["visit"] and v["customer"] == key
        },
    )
    monkeypatch.setattr(crm_leads, "put", lambda db, row: saved.update({row["id"]: row}))
    db = Db()
    crm_leads.scheduled(db, visit, None)
    assert sorted(r["service"] for r in saved.values()) == (["a", "b", "c:x"] if expect else ["a"])
    assert saved[existing["id"]] == dict(existing, version=5, visit="visit")
    for row in saved.values():
        assert row["customer"] == "me" and row["visit"] == "visit"
        if row["service"] != "a":
            assert row["cents"] is None and not row["action"] and not row["due"]
            assert row["name"] == row["service"].upper()
            assert row["version"] == 1 and row["at"] == visit["history"][0]["at"]
        assert crm_leads.public(row, {"visit": {"status": "confirmed"}})["stage"] == "booked"
    before = dict(saved)
    crm_leads.scheduled(db, visit, None)
    crm_leads.scheduled(db, dict(visit, status="cancelled"), visit)
    assert saved == before
