"""Compare bounded reads with the complete, authoritative Agenda in the same transaction."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException

pytest.importorskip("psycopg")
from psycopg.types.json import Jsonb
from test_tribel_simulation import choice, scene, turn
from tribel_lab import isolated, profile, staff, visit, web_fixture  # noqa: F401

from rj_studio_ai.livia_pg import agenda, agenda_forms
from rj_studio_ai.livia_pg.agenda_rules import Availability
from rj_studio_ai.tribel import assistant, inbox, language

pytestmark = isolated


def test_snapshot_and_slot_projection_match_the_full_authoritative_calendar(web):
    _, user = web.signup()
    profile(web, user)
    a = staff(web, user)
    b = staff(web, user, "Beatriz")
    other = visit(user, web, a)
    other["customer"]["preferences"] = "Não publicar esta anotação"
    outsider = web.request("agenda", user, other)["result"]["id"]
    start = date.fromisoformat(other["day"])

    def on(offset):
        return (start + timedelta(days=offset)).isoformat()

    with scene(web, user) as view:
        t = turn(view, web)
        v = assistant.automated(view)
        with pytest.raises(HTTPException):
            assistant.calendar_view(view)
        proposal = assistant.plan(v, t, choice(other, day=on(22)), "e")
        assert proposal.proposal
        effect = assistant.accept(v, dict(t, pending=proposal.proposal), "e", ["Sim"]).effect
        assert effect
        own = effect["id"]
        customer = assistant.person(v, t)
        db = v.db
        base = db.execute(
            "SELECT body FROM agenda_records WHERE kind='visits' AND id=%s", (own,)
        ).fetchone()[0]
        someone = db.execute(
            "SELECT body->>'customer' FROM agenda_records WHERE kind='visits' AND id=%s",
            (outsider,),
        ).fetchone()[0]
        assert someone != customer["id"]

        def insert(kind, **value):
            ident = uuid4().hex
            db.execute(
                "INSERT INTO agenda_records(kind,id,body) VALUES(%s,%s,%s)",
                (kind, ident, Jsonb(dict(value, id=ident))),
            )
            return ident

        for n, state in enumerate(["cancelled", "missed", "done", "active"]):
            insert("visits", **dict(base, day=on(40 + n), status=state))
        insert("visits", **dict(base, day=on(36), sender=someone))
        insert("visits", **dict(base, day=on(-3)))
        future = insert("visits", **dict(base, day=on(38), sender=customer["id"], status="pending"))
        future2 = insert("visits", **dict(base, day=on(37), status="booked"))
        read = assistant.calendar_view(v, customer)
        assert list(read.visits) == [own, future, future2]
        snap = language.snapshot(v, t, ["Tenho horário?"], [])
        assert list(snap.visits.values()) == list(read.visits)
        assert list(snap.workers.values()) == [a, b]
        assert "Não publicar" not in language.planning(snap)["input"]
        assert "Pessoa de exemplo" not in language.planning(snap)["input"]

        def compare(*, failure=None, **options):
            req = agenda_forms.parse(
                dict(
                    op="slots",
                    key=uuid4().hex,
                    day=on(0),
                    conversation=t["id"],
                    customer=customer["id"],
                    items=other["items"],
                )
                | options
            )
            full = agenda.Book(v.desk, v.desk.tx, None, lock=True)
            part = agenda.Book(v.desk, v.desk.tx, None, lock=True, slot_query=req)
            assert list(part.state["customers"]) == [customer["id"]]
            assert len(part.state["visits"]) < len(full.state["visits"])
            if failure:

                def counts():
                    return db.execute("""SELECT revision,(SELECT count(*) FROM agenda_records),
                       (SELECT count(*) FROM agenda_receipts) FROM agenda_control""").fetchone()

                before = counts()
                errors = []
                for apply in (
                    lambda: full.apply(req),
                    lambda: part.apply(req),
                    lambda: agenda.execute(v.desk, None, req.model_dump(), ai=True),
                ):
                    with pytest.raises(HTTPException) as issue:
                        apply()
                    errors.append((issue.value.status_code, issue.value.detail))
                    assert counts() == before
                assert errors[0][0] == failure and errors == [errors[0]] * 3
                return
            expected = full.apply(req)["alternatives"]
            assert part.apply(req)["alternatives"] == expected
            assert (
                agenda.execute(v.desk, None, req.model_dump(), ai=True)["alternatives"] == expected
            )
            with pytest.raises(HTTPException):
                part.apply(req.model_copy(update={"op": "visit"}))
            with pytest.raises(HTTPException):
                part.put("visits", "other", {})
            return expected

        assert compare()[0]["start"] > 540
        move = dict(id=own, version=base["version"])
        assert compare(**move)[0]["start"] > 540
        assert compare(items=[dict(staff=b, service="ret", start=540)])[0]["start"] == 540
        for offset in range(14):
            insert("blocks", day=on(offset), start=540, end=1080, all=True)
        insert("blocks", day=on(14), start=540, end=701, all=False, staff=a)
        # The block ends at 11:41. This one-hour treatment would overlap
        # the noon break, so both readers have to wait until 13:00.
        assert compare(**move)[0] == dict(day=on(14), start=780)
        assert compare(items=[dict(staff=b, service="ret", start=540)])[0] == dict(
            day=on(14), start=540
        )
        insert("blocks", day=on(14), start=540, end=1080, all=True)
        assert not compare(**move)
        insert("blocks", day=on(15), start=540, end=617, all=True)
        assert compare(day=on(1))[0] == dict(day=on(15), start=617)
        assert len(Availability.slot_days(on(0), read.now)) == 15
        assert compare(day=on(22), **move)[0] == dict(day=on(22), start=540)
        assert compare(day=on(22))[0]["start"] > 540
        compare(customer=someone, failure=403)
        compare(id=own, version=base["version"] + 1, failure=409)


def test_phone_candidates_match_the_original_identity_rule_without_loading_other_profiles(web):
    _, user = web.signup()
    profile(web, user)
    with scene(web, user) as v:
        key = uuid4().hex
        db = v.db
        peers = [
            "+5511000000000",
            "+551100000000",
            "+15550004000",
            "+55000000000",
            "+4411000000000",
        ]
        for peer in peers:
            t = inbox.locate(
                web.store,
                db,
                dict(id="a" * 32, tenant=v.company.tenant),
                peer,
                assistant.cases.local(v),
            )
            for number in [
                peer,
                peer[1:],
                "11 00000-0000",
                "11 0000-0000",
                "+11 00000-0000",
                "(11) 00000-0000",
                "+55 (11) 00000-0000",
                "15550004000",
                "11000000001",
                "(55) 00000-0000",
            ]:
                db.execute(
                    """INSERT INTO agenda_records(kind,id,body) VALUES('customers',%s,%s)
                      ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body""",
                    (
                        key,
                        Jsonb(dict(id=key, name="Teste Privado", phone=number, conversation=None)),
                    ),
                )
                if assistant.same_phone(number, peer):
                    with pytest.raises(HTTPException) as issue:
                        assistant.person(v, t)
                    assert issue.value.detail == "identity"
                else:
                    assert assistant.person(v, t) is None
            db.execute(
                """UPDATE agenda_records SET body=body || %s WHERE kind='customers' AND id=%s""",
                (Jsonb(dict(conversation=t["id"], phone="+5500000000099")), key),
            )
            with pytest.raises(HTTPException) as issue:
                assistant.person(v, t)
            assert issue.value.detail == "identity"
