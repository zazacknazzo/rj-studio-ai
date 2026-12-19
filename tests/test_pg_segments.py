"""Disposable PostgreSQL and synthetic sender only. No gateway or external model."""

import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from rj_studio_ai.livia_local.company_store import CompanyCapture, Settings, configuration
from rj_studio_ai.livia_local.pipeline import Command, Pump, execute
from rj_studio_ai.persistence import DeliveryState, PersistenceUnavailable
from rj_studio_ai.providers.base import OutboundOutcomeUnknown, OutboundPermanentError

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")

PARTS = ("Há duas opções.", "A básica inclui a embalagem.", "Qual delas te interessa?")


@pytest.fixture
def lab(tmp_path):
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.driver import migrate
    from rj_studio_ai.livia_pg.segments import install_segments
    from rj_studio_ai.livia_pg.store import PgStore

    def provision(db):
        migrate(db)
        install_segments(db)
        install_segments(db)

    dsn = provision_db(tmp_path, "A", provision)
    instances = []

    def boot():
        store = PgStore(dsn, tmp_path / "A", "A", "simulation-A", Settings(**configuration()["A"]))
        instances.append(store)
        store.running = True
        store.commercial = True
        store.segment_limit = 3
        return store

    try:
        yield boot
    finally:
        for store in instances:
            store.close()
        with owner() as db:
            name = psycopg.sql.Identifier(credentials(tmp_path, "A")[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(name))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(name))


def inbound(store, text="O que está incluído?", *, chat=None):
    cmd = Command(
        operation=uuid4().hex, action="customer", id=chat, text=text, admission=store.admission()
    )
    execute(store, cmd, datetime.now(UTC))
    with store._connect() as db:
        return db.execute(
            "SELECT id FROM messages WHERE provider_message_id=?", (cmd.operation,)
        ).fetchone()[0]


def plan(store, parts=PARTS, *, ident=None, version=None):
    ident = ident or inbound(store)
    message = store.load_recoverable_inbound_message(inbound_message_id=ident)
    claim = store.claim_generation(message)
    assert claim.acquired
    store.reserve()
    kwargs = dict(
        inbound_message_id=ident,
        owner_token=claim.owner_token,
        reply_body=" ".join(parts),
        segments=parts,
        plan_version=store.profile.version if version is None else version,
        delivery_state=DeliveryState.PENDING,
    )
    assert store.complete_generation(**kwargs)
    assert not store.complete_generation(**kwargs)
    return Pump(store, sender=CompanyCapture(store))


def results(store):
    with store._connect() as db:
        return db.execute("""
            SELECT r.state,a.at IS NOT NULL FROM capture_segments s
            LEFT JOIN capture_results r USING(segment_id)
            LEFT JOIN capture_submissions a USING(segment_id)
            ORDER BY delivery,position
        """).fetchall()


def visible(store):
    return [m["text"] for m in store.view()["chats"][0]["messages"] if m["author"] == "Lívia"]


def test_pump_captures_only_confirmed_prefix(lab):
    store = lab()
    pump = plan(store)
    assert visible(store) == []
    pump.thread.start()
    try:
        end = time.monotonic() + 6
        while time.monotonic() < end and len(visible(store)) < 3:
            time.sleep(0.04)
        assert visible(store) == list(PARTS)
        assert results(store) == [("accepted", True)] * 3
        assert store.used == 1
    finally:
        pump.stop.set()
        pump.thread.join(3)
    store.running = True
    new = inbound(store, "A básica.", chat=store.view()["chats"][0]["id"])
    history = store.load_recent_context_history(
        inbound_message_id=new, maximum_age=timedelta(days=1), maximum_messages=10
    )
    assert [m.body for m in history.records if m.direction == "outbound"] == list(PARTS)


@pytest.mark.parametrize("control", ["pause", "correction", "optout", "flag", "budget", "profile"])
def test_terminate_tail_on_invalidation(lab, control):
    store = lab()
    plan(store).delivery.run_once()
    assert visible(store) == [PARTS[0]]
    if control == "pause":
        store.pause(True, store.admission())
    elif control == "flag":
        store.segment_limit = 1
    elif control == "budget":
        store.submission_limit = 1
    elif control == "profile":
        store.profile.version += 1
    else:
        inbound(
            store, "PARE" if control == "optout" else "sexta*", chat=store.view()["chats"][0]["id"]
        )
    store.capture_next_segment(now=datetime.now(UTC) + timedelta(seconds=3))
    assert results(store) == [("accepted", True), ("cancelled", False), ("cancelled", False)]
    assert visible(store) == [PARTS[0]]


def test_atomic_claim_and_concurrent_consumption(lab):
    store = lab()
    with pytest.raises(PersistenceUnavailable):
        lab()
    pump = plan(store, PARTS[:2])
    with pytest.raises(PersistenceUnavailable), store._connect() as db:
        db.execute("UPDATE capture_segments SET body='x' WHERE position=2")
    first = pump.delivery.run_once()
    assert first.state == "accepted"
    assert store.capture_next_segment(now=first.accepted_at) is None
    due = first.accepted_at + timedelta(seconds=2)
    with ThreadPoolExecutor(2) as pool:
        assert (
            list(pool.map(lambda _: store.capture_next_segment(now=due), range(2))).count(
                "accepted"
            )
            == 1
        )
    assert results(store) == [("accepted", True)] * 2


@pytest.mark.parametrize("failure", [OutboundOutcomeUnknown, OutboundPermanentError, SystemExit])
def test_second_failure_or_crash_never_replays(lab, monkeypatch, failure):
    store = lab()
    first = plan(store).delivery.run_once()
    due = first.accepted_at + timedelta(seconds=2)
    original = CompanyCapture.send
    calls = []

    def lose(self, message, **kwargs):
        original(self, message, **kwargs)
        calls.append(message)
        raise failure()

    monkeypatch.setattr(CompanyCapture, "send", lose)
    if failure is SystemExit:
        with pytest.raises(SystemExit):
            store.capture_next_segment(now=due)
    else:
        store.capture_next_segment(now=due)
    store.close()
    store = lab()
    store.capture_next_segment(now=due + timedelta(seconds=2))
    status = "failed" if failure is OutboundPermanentError else "unknown"
    assert len(calls) == 1
    assert results(store) == [("accepted", True), (status, True), ("cancelled", False)]
    assert visible(store) == [PARTS[0]]
    assert store.view()["chats"][0]["control"] == "blocked"


@pytest.mark.parametrize("option", ["flag", "quota"])
def test_single_validated_fallback(lab, option):
    store = lab()
    if option == "flag":
        store.segment_limit = 1
    else:
        store.submission_limit = 1
    plan(store).delivery.run_once()
    assert visible(store) == [" ".join(PARTS)]
    assert results(store) == [("accepted", True)]


def test_disable_before_first_or_reboot(lab):
    store = lab()
    pump = plan(store)
    store.commercial = False
    assert pump.delivery.run_once().state == "cancelled"
    assert results(store) == [("cancelled", False)] * 3
    store.commercial = True
    plan(store)
    store.close()
    store = lab()
    assert results(store) == [("cancelled", False)] * 6


@pytest.mark.parametrize("parts", [PARTS, PARTS[:1]])
def test_no_submission_credit_left_blocks_even_single(lab, parts):
    store = lab()
    store.submission_limit = 0
    assert plan(store, parts).delivery.run_once() is None
    assert visible(store) == []
    assert results(store) == []


def test_stale_generation_and_optout_member_cannot_become_single_fallback(lab):
    store = lab()
    assert plan(store, version=store.profile.version - 1).delivery.run_once() is None
    first = inbound(store, "Oi")
    inbound(store, "PARE", chat=store.view()["chats"][-1]["id"])
    store.list_pending_generations(now=datetime.now(UTC) + timedelta(seconds=10))
    with store._connect() as db:
        assert db.execute(
            "SELECT COUNT(*) FROM waha_message_batches WHERE leader_id=?", (first,)
        ).fetchone() == (2,)
    assert plan(store, ident=first).delivery.run_once() is None
    assert results(store) == []
    assert store.view()["counts"]["active"] == 2


def test_accepted_capture_requires_own_unreplayable_permit(lab, monkeypatch):
    store = lab()
    first = plan(store).delivery.run_once()
    original = CompanyCapture.send
    attempted = []

    def once(self, message, **kw):
        with self.store._connect() as db:
            assert db.execute(
                "SELECT 1 FROM capture_submissions WHERE segment_id=?", (message.submission_key,)
            ).fetchone() == (1,)
        acceptance = original(self, message, **kw)
        attempted.append(message.submission_key)
        with pytest.raises(OutboundOutcomeUnknown):
            original(self, message, **kw)
        return acceptance

    monkeypatch.setattr(CompanyCapture, "send", once)
    for delay in [2, 4]:
        assert (
            store.capture_next_segment(now=first.accepted_at + timedelta(seconds=delay))
            == "accepted"
        )
    assert len(set(attempted)) == 2
    assert results(store) == [("accepted", True)] * 3


def test_claim_or_marker_cannot_fabricate_an_acceptance(lab):
    from rj_studio_ai.domain import OutboundMessage

    store = lab()
    plan(store)
    claim = store.claim_next_delivery(provider="synthetic")
    owner = dict(delivery_id=claim.delivery_id, owner_token=claim.owner_token)
    fake = dict(**owner, outcome=DeliveryState.ACCEPTED, provider_message_id="fabricated")
    assert not store.finalize_delivery(**fake)
    message = OutboundMessage(store.channel, claim.recipient_address, claim.body)
    assert store.authorize_delivery_submission(**owner, message=message)
    assert not store.finalize_delivery(**fake)
    receipt = CompanyCapture(store).send(message, timeout_seconds=1)
    assert not store.finalize_delivery(**fake)
    assert store.finalize_delivery(
        **owner, outcome=DeliveryState.ACCEPTED, provider_message_id=receipt.provider_message_id
    )
    assert visible(store) == [PARTS[0]]


@pytest.mark.parametrize("quota", [1, 3])
def test_publish_after_finalization_cancels_even_a_single(lab, quota):
    store = lab()
    store.submission_limit = quota
    runner = plan(store, PARTS if quota == 1 else PARTS[:1]).delivery
    store.profile.version += 1
    assert runner.run_once().state == "cancelled"
    assert visible(store) == []


def test_expired_claim_on_boot_is_not_reissued(lab, monkeypatch):
    from rj_studio_ai.livia_pg import segments

    store = lab()
    plan(store)
    claim = store.claim_next_delivery(provider="synthetic")

    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return claim.lease_expires_at + timedelta(seconds=1)

    store.close()
    monkeypatch.setattr(segments, "datetime", Later)
    store = lab()
    assert store.get_delivery(claim.delivery_id).state == "unknown"
    assert store.capture_next_segment() is None and visible(store) == []


def test_order_of_grouped_messages_in_next_turn(lab):
    store = lab()
    first = inbound(store, "Sábado")
    chat = store.view()["chats"][0]["id"]
    inbound(store, "sexta*", chat=chat)
    store.list_pending_generations(now=datetime.now(UTC) + timedelta(seconds=10))
    record = plan(store, PARTS[:2], ident=first).delivery.run_once()
    store.capture_next_segment(now=record.accepted_at + timedelta(seconds=2))
    after = inbound(store, "E o prazo?", chat=chat)
    history = store.load_recent_context_history(
        inbound_message_id=after, maximum_age=timedelta(days=1), maximum_messages=3
    )
    assert [r.body for r in history.records] == ["sexta*", *PARTS[:2]]
