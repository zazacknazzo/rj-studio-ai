"""An operator changes a committed booking while its confirmation is in the outbox."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import request
from test_agenda_pg import post as manual
from test_crm import write
from test_luna_desk49 import api
from test_luna_last_slot54 import ACCEPT, INQUIRY, OFFER, SUCCESS, deliver_offer, prepare
from test_luna_last_slot54 import pytestmark as channel_only
from test_luna_review52 import reading, vote
from test_pg_pilot import A, drain, live, post
from test_pg_pilot import salon as disposable

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.providers.base import OutboundPermanentError
from rj_studio_ai.providers.ycloud import encode_message

salon = disposable
pytestmark = channel_only


def queued_booking(lab, monkeypatch):
    proposal = prepare(lab, monkeypatch)
    offer, _ = deliver_offer(lab, proposal["day"], monkeypatch)
    job = request("book", services=[], offer=offer["id"], consent="customer")
    del job["name"]
    lab.answers = [
        ("reading52", reading(SUCCESS, agenda=job, introduction=None)),
        (
            "audit52",
            vote(
                "customer",
                "agenda",
                "conditional",
                claims=[("operation", "conditional")],
                booking_claim="book",
            ),
        ),
    ]
    assert post(lab, A, "choice", ACCEPT) == 204
    live.process_ready(lab.child)
    (visit,) = api(lab, "agenda")["visits"]
    assert visit["status"] == "confirmed" and len(lab.sent) == 1 and not lab.answers
    return dict(id=visit["id"], version=visit["version"], status="cancelled")


def test_cancel_before_submission_keeps_history_and_allows_manual_reply_after_restart(
    salon, monkeypatch
):
    lab = salon
    cancel = queued_booking(lab, monkeypatch)
    store = lab.state.store
    manual(lab.panel, "status", **cancel)
    runner = OutboundDeliveryRunner(store, lab.state.sender, 1, provider="ycloud")
    suppressed = runner.run_once()
    assert suppressed.state == "cancelled" and suppressed.first_submission_at is None
    assert runner.run_once(now=datetime.now(UTC) + timedelta(hours=1)) is None
    assert [m["text"]["body"] for m in lab.sent] == [OFFER]

    def verify():
        with lab.state.store._connect() as db:
            (row,) = db.execute(
                """SELECT d.state,a.outcome,a.safe_error_code,d.safe_error_code,
                   d.first_submission_at,d.submission_started_at,a.submission_started_at,
                   d.provider_message_id,d.owner_token,d.lease_expires_at
                   FROM outbound_deliveries d
                   JOIN delivery_attempts a ON a.outbound_delivery_id=d.id
                   WHERE d.id=?""",
                (suppressed.delivery_id,),
            ).fetchall()
            assert row[:2] == ("cancelled", "failed")
            assert row[2] == row[3] == "superseded_before_submission"
            assert all(value is None for value in row[4:])
        (visit,) = api(lab, "agenda")["visits"]
        assert visit["id"] == cancel["id"] and visit["status"] == "cancelled"
        state = api(lab)
        (card,) = state["queue"]["crm"]["customers"]
        assert "nextVisit" not in card
        (chat,) = state["chats"]
        assert chat["pending"] and chat["issue"]["reason"] == "Revisão humana"
        assert [m["text"] for m in chat["messages"]] == [INQUIRY, OFFER, ACCEPT, SUCCESS]
        assert chat["messages"][-1]["delivery"] == "cancelled"
        return chat

    verify()
    assert lab.ops.post("/ops/pause").status_code == 200
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()
    lab.boot()
    assert lab.ops.post("/ops/activate").status_code == 200
    assert post(lab, A, "choice", ACCEPT) == 204
    drain(lab, 1)
    assert len(lab.calls) == 6 and len(lab.sent) == 1
    chat = verify()
    api(
        lab,
        "real/inbox/action",
        conversation=chat["id"],
        cursor=chat["review"],
        action="take",
        confirmed=True,
        operation=uuid4().hex,
    )
    (owned,) = api(lab)["chats"]
    assert owned["can_reply"]
    reply = dict(
        conversation=owned["id"],
        cursor=owned["review"],
        confirmed=True,
        operation=uuid4().hex,
        text="Nina, o horário das 10h foi cancelado. Quer ver outra opção?",
    )
    for _ in range(2):
        api(lab, "real/inbox/reply", **reply)
    assert [(m["to"], m["text"]["body"]) for m in lab.sent] == [(A, OFFER), (A, reply["text"])]


def claim_reply(store):
    claim = store.claim_next_delivery(provider="ycloud")
    message = OutboundMessage(
        claim.provider_channel_id,
        claim.recipient_address,
        claim.body,
        submission_key=claim.submission_key,
    )
    return claim, message


def test_corrected_customer_requires_review_without_cancelling_the_visit(salon, monkeypatch):
    lab = salon
    booking = queued_booking(lab, monkeypatch)
    (card,) = api(lab, "crm")["customers"]
    write(lab.panel, "profile", id=card["id"], version=card["version"], name="Nina Costa")
    store = lab.state.store
    claim, message = claim_reply(store)
    params = dict(delivery_id=claim.delivery_id, message=message)
    assert not store.authorize_delivery_submission(**params, owner_token=uuid4().hex)
    assert store.get_delivery(claim.delivery_id) == claim
    assert not store.authorize_delivery_submission(**params, owner_token=claim.owner_token)
    assert store.get_delivery(claim.delivery_id).state == "cancelled"
    state = api(lab)
    (customer,) = state["queue"]["crm"]["customers"]
    assert customer["name"] == "Nina Costa" and customer["nextVisit"]["id"] == booking["id"]
    assert customer["nextVisit"]["status"] == "confirmed" and state["chats"][0]["pending"]
    assert len(lab.sent) == 1


def test_started_attempt_cannot_be_discarded(salon, monkeypatch):
    lab = salon
    cancel = queued_booking(lab, monkeypatch)
    store = lab.state.store
    claim, message = claim_reply(store)
    params = dict(delivery_id=claim.delivery_id, message=message)
    assert store.authorize_delivery_submission(**params, owner_token=claim.owner_token)
    manual(lab.panel, "status", **cancel)
    with (
        pytest.raises(OutboundPermanentError, match="ownership_or_policy_changed"),
        store.submission(message, encode_message(message)),
    ):
        pytest.fail("stale confirmation reached the provider")
    guarded = store.get_delivery(claim.delivery_id)
    assert guarded.state == "sending" and guarded.first_submission_at is not None
    assert len(lab.sent) == 1
