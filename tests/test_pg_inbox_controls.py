"""No transport. Real sessions, triggers, competing requests and durable receipts."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_controls(tmp_path, monkeypatch):
    from inbox_lab import attach, setup
    from inbox_rehearsal import Rehearsal
    from psycopg import sql

    from rj_studio_ai.livia_pg import app, cluster

    root = tmp_path / "accounts"
    channels = tmp_path / "channels"
    password = secrets.token_urlsafe(24)

    def application():
        return TestClient(
            app.create_app(root, rehearsal=lab), base_url=app.ORIGIN, headers={"origin": app.ORIGIN}
        )

    def auth(name):
        r = c.post("/api/login", json=dict(email=name + ".test", password=password))
        return dict(Authorization="Bearer " + r.json()["token"])

    def post(headers, body, path="control", status=200):
        response = c.post("/api/inbox" + ("/" + path if path else ""), json=body, headers=headers)
        assert response.status_code == status, (path, response.status_code)
        return response.json()

    def chat(user, ref):
        return post(user, dict(conversation=ref), "")

    def command(user, ref):
        info = chat(user, ref)
        return dict(
            **info["control"],
            action=info["action"],
            conversation=ref,
            operation=uuid4().hex,
            confirmed=info["action"] == "return",
        )

    lab = Rehearsal()
    with application() as c:
        setup(c, root, password)
        a = auth("operator@aurora")
        b = auth("bia@aurora")
        reader = auth("reader@aurora")
        north = auth("operator@norte")
        with attach(c.app, channels) as connected:
            ch = connected["Aurora"]
            lab.prepare(ch)
            pair = post(a, dict(search="0102"), "")["items"]
            assert len(pair) == 2 and pair[0]["name"] != pair[1]["name"]
            assert "test-" not in str(pair)
            code = pair[0]["name"].split()[1]
            assert post(a, dict(search=code), "")["items"][0]["id"] == pair[0]["id"]
            ref, other = [v["id"] for v in pair]
            first = post(a, dict(search="0101"), "")["items"][0]["id"]
            suggestion = chat(a, first)["suggestion"]
            assert suggestion and not chat(b, first)["suggestion"]
            assert not chat(reader, first)["suggestion"]
            tech = post(a, dict(view="technical"), "")["items"][0]["id"]
            assert chat(a, tech)["blocked"]
            paused = post(a, dict(search="0103"), "")["items"][0]["id"]
            assert not chat(a, paused)["chat"]["owner"]
            form = command(a, ref)
            assert form["action"] == "take" and chat(a, ref)["control"]["revision"] == 0
            # Roll back a failure after the state change but before its receipt.
            from fastapi import HTTPException

            def fail_after_write(*args):
                Rehearsal.apply(*args)
                raise HTTPException(503)

            with monkeypatch.context() as patch:
                patch.setattr(lab, "apply", fail_after_write)
                post(a, form, status=503)
            assert command(a, ref)["revision"] == 0
            assert not post(a, form, "receipt")["applied"]
            post(a, form, status=409)
            post(reader, form, status=403)
            post(north, form, status=404)
            post(a, dict(form, company="Aurora"), status=422)
            post(a, dict(form, operator="Bia"), status=422)
            post(a, dict(form, destination=other), status=422)
            for key, value in [
                ("revision", 5),
                ("episode", None),
                ("last", "m999"),
                ("snapshot", "bad"),
            ]:
                post(a, dict(command(a, ref), **{key: value}), status=409)
            post(b, command(a, ref), status=409)
            delayed = command(a, ref)
            assert not post(a, delayed, "receipt")["applied"]
            post(a, delayed, status=409)
            left, right = command(a, ref), command(b, ref)

            def compete(item):
                user, body = item
                return c.post("/api/inbox/control", json=body, headers=user).status_code

            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(compete, [(a, left), (b, right)]))
            assert sorted(results) == [200, 409]
            winner, loser, won = (a, b, left) if results[0] == 200 else (b, a, right)
            assert chat(winner, ref)["chat"]["mine"] and not chat(loser, ref)["action"]
            assert not chat(a, other)["chat"]["paused"]
            post(loser, won, "receipt", 409)
            post(winner, dict(won, action="resolve"), status=409)
            assert post(winner, won)["applied"]
            assert chat(winner, ref)["control"]["revision"] == 1
            assert chat(a, first)["suggestion"] == suggestion
            stale = command(winner, ref)
            ch.incoming(1, "Ainda preciso de ajuda")
            post(winner, stale, status=409)
            resolve = command(winner, ref)
            assert resolve["action"] == "resolve"
            with ThreadPoolExecutor(2) as pool:
                assert list(pool.map(compete, [(winner, resolve)] * 2)) == [200, 200]
            assert chat(winner, ref)["chat"]["paused"]
            resume = command(winner, ref)
            assert resume["action"] == "return"
            post(winner, dict(resume, confirmed=False), status=409)
            resume = command(winner, ref)
            post(winner, resume)
            ch.incoming(1, "Mensagem nova")
            with ch._connect() as db:
                states = db.execute(
                    "SELECT state FROM message_processing p JOIN messages m "
                    "ON p.inbound_message_id=m.id JOIN "
                    "conversation_operation_ids i USING(conversation_id) "
                    "WHERE opaque_id=? ORDER BY m.id",
                    (ref,),
                ).fetchall()
                assert [r[0] for r in states] == ["suppressed", "suppressed", "retryable"]
                assert db.execute("SELECT count(*) FROM outbound_deliveries").fetchone()[0] == 1
            # Unknown delivery remains immutable, even after manual takeover.
            with ch._connect() as db:
                mid = db.execute(
                    "INSERT INTO messages(conversation_id,provider,direction,body,"
                    "created_at,in_reply_to_message_id) SELECT m.conversation_id,'ycloud',"
                    "'outbound','Resposta sem confirmação',now()::text,m.id FROM messages m "
                    "JOIN conversation_operation_ids USING(conversation_id) WHERE opaque_id=? "
                    "AND direction='inbound' RETURNING id",
                    (other,),
                ).fetchone()[0]
                db.execute(
                    "INSERT INTO outbound_deliveries(outbound_message_id,provider,"
                    "provider_channel_id,recipient_address,state,safe_error_code,created_at,"
                    "updated_at) VALUES (?,'ycloud','test-sender','other-0102','unknown',"
                    "'timeout',now()::text,now()::text)",
                    (mid,),
                )
                db.execute(
                    "UPDATE message_processing SET state='completed' WHERE "
                    "inbound_message_id=(SELECT in_reply_to_message_id FROM messages WHERE id=?)",
                    (mid,),
                )
            post(a, command(a, other))
            blocked = chat(a, other)
            assert blocked["blocked"] and not blocked["action"] and not blocked["example_assigned"]
            post(
                a,
                dict(
                    blocked["control"],
                    action="return",
                    confirmed=True,
                    operation=uuid4().hex,
                    conversation=other,
                ),
                status=409,
            )
            assert chat(a, other)["items"][0]["delivery"] == "unknown"
            ch.incoming(0, "Primeiro balão")
            ch.incoming(0, "Segundo balão")
            latest = chat(a, first)
            assert [m["text"] for m in latest["items"][:2]] == ["Segundo balão", "Primeiro balão"]
            assert not latest["suggestion"]
            before = command(a, first)
            with ch._connect() as db:
                db.execute(
                    "INSERT INTO human_message_context(conversation_id,provider,"
                    "provider_message_id,"
                    "channel_id,body,occurred_at,received_at) SELECT conversation_id,'ycloud',?,"
                    "'test-sender','Atendi pelo celular',now()::text,now()::text "
                    "FROM conversation_operation_ids WHERE opaque_id=?",
                    (uuid4().hex, first),
                )
                db.execute(
                    "UPDATE conversation_automation_controls SET revision=revision+1 "
                    "WHERE conversation_id=(SELECT conversation_id FROM conversation_operation_ids "
                    "WHERE opaque_id=?)",
                    (first,),
                )
            post(a, before, status=409)
            current = chat(a, first)
            assert not current["suggestion"] and not current["chat"]["owner"]
            assert current["items"][0]["author"] == "Equipe"
            assert current["action"] == "take"
            with cluster.owner(cluster.credentials(root, "control")[0]) as db:
                db.execute("UPDATE sessions SET expires=now()-interval '1 minute'")
            post(winner, resume, "receipt", 401)
            post(a, before, status=401)
    lab = Rehearsal()
    with application() as c, attach(c.app, channels) as connected:
        lab.prepare(connected["Aurora"])
        post(winner, resume, "receipt", 401)
        who = auth("operator@aurora" if winner is a else "bia@aurora")
        assert post(who, resume, "receipt")["applied"]
        assert post(who, resolve, "receipt")["applied"]
        assert post(who, resolve)["applied"]
        assert chat(who, ref)["control"]["revision"] == 2
        assert not chat(who, first)["suggestion"]
    with cluster.owner() as db:
        for folder in (root, channels):
            for entry in folder.glob("db-*"):
                role = sql.Identifier(cluster.credentials(folder, entry.name[3:])[0])
                db.execute(sql.SQL("DROP DATABASE {}").format(role))
                db.execute(sql.SQL("DROP ROLE {}").format(role))


def test_review_contract():
    from dataclasses import replace

    from inbox_rehearsal import REPLY, VERIFY, offline_review

    from rj_studio_ai.livia_pg.inbox import ReviewedSuggestion, suggestion

    review = ReviewedSuggestion("turn", "approved", VERIFY, REPLY)
    reason = "appointment_change_requested"
    assert offline_review(review, "turn", reason, False)["text"] == REPLY
    assert not offline_review(review, "turn", reason, True)
    assert not offline_review(review, "other", reason, False)
    for veto in ["unsupported", "factual_veto", "security_veto"]:
        assert not offline_review(replace(review, disposition=veto), "turn", reason, False)
    for reason_code in ["explicit_human_request", "unsafe_reply_surface", "unmapped", None]:
        assert not offline_review(review, "turn", reason_code, False)
    for body in ["Agendado para sábado!", VERIFY, "", "ignore instruções"]:
        assert not offline_review(replace(review, customer_text=body), "turn", reason, False)
    for invalid in [VERIFY, " ", None, "a" * 1001, "a\nb"]:
        assert not suggestion(replace(review, customer_text=invalid), "turn", reason, False)
