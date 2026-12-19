"""Real PostgreSQL, dedicated lab identities, no external systems."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from rj_studio_ai.conversation_context import ConversationForgotten
from rj_studio_ai.domain import InboundMessageReceived
from rj_studio_ai.livia_local.company_store import Settings, configuration
from rj_studio_ai.livia_pg.memory import Memory, install_memory
from rj_studio_ai.persistence import PersistenceUnavailable

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.fixture
def lab(tmp_path):
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.driver import migrate
    from rj_studio_ai.livia_pg.store import PgStore

    root = tmp_path / "lab"
    stores = {}

    def start(key="A", *, segments=False):
        def install(db):
            from rj_studio_ai.livia_pg.segments import install_segments

            migrate(db)
            if segments:
                install_segments(db)
            install_memory(db)

        dsn = provision_db(root, key, install)
        store = stores[key] = PgStore(
            dsn, tmp_path / key, key, "simulation-" + key, Settings(**configuration()[key])
        )
        assert isinstance(store.relationship_memory, Memory)
        store.commercial = True
        return store

    yield start
    for key, store in stores.items():
        store.close()
        with owner() as db:
            role = psycopg.sql.Identifier(credentials(root, key)[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(role))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(role))


def incoming(store, text, number=1):
    operation = uuid4().hex
    event = InboundMessageReceived(
        store.batching_provider, operation, f"+00000000{number:03d}", store.channel, text
    )
    store.record_webhook_events((event,))
    with store._connect() as db:
        return db.execute(
            "SELECT id FROM messages WHERE provider_message_id=?", (operation,)
        ).fetchone()[0]


def recall(store, text, number=1, facts=(), budget=640):
    inbound = incoming(store, text, number)
    return store.relationship_memory.recall(store, inbound, text, facts, budget).notes


def test_correction_conflict_replay_expiry_and_isolation(lab):
    a = lab()
    b = lab("B")
    assert recall(a, "Prefiro sábado.") == ""
    assert recall(b, "Quando?") == ""
    assert recall(a, "Quando?", 2) == ""
    with pytest.raises(PersistenceUnavailable):
        a.relationship_memory.recall(b, 1, "Quando?", (), 640)
    assert "sabado" in recall(a, "Quando?")
    assert recall(a, "Sexta ou sábado?") == ""
    conflict = recall(a, "Oii, consegui sim")
    assert "conflito" in conflict and "sabado" not in conflict
    correction = incoming(a, "sexta*")
    for _ in range(2):
        a.relationship_memory.recall(a, correction, "sexta*", (), 640)
    with a._connect() as db:
        records = db.execute(
            "SELECT evidence,revision,replaced_by FROM relationship_evidence ORDER BY source_id"
        ).fetchall()
        assert len(records) == 3
        assert records[1][2] == correction and records[2][2] is None
    a.close()
    a = lab()
    assert "sexta" in recall(a, "Qual dia?")
    assert not recall(a, "Qual o endereço?")
    assert not recall(a, "Quando?", budget=5)
    a.relationship_memory.clock = lambda: datetime.now(UTC) + timedelta(days=91)
    assert not recall(a, "Quando?")
    with a._connect() as db:
        assert not db.execute("SELECT 1 FROM relationship_evidence").fetchall()


def test_topics_stages_and_minimization(lab):
    from rj_studio_ai.livia_pg.studio import Document

    a = lab()
    facts = (
        Document(items=[dict(category="service", topic="Entrega", statement="Entregamos.")])
        .compile(datetime.now(UTC).isoformat())
        .facts
    )
    recall(a, "Quanto custa a entrega?", facts=facts)
    recall(a, "Achei caro, outra empresa cobra 150", facts=facts)
    recall(a, "Minha senha é 151515 e meu comprovante está na foto")
    for _ in range(18):
        recall(a, "ok")
    assert "Entrega" not in recall(a, "Retomar")
    summary = recall(a, "Vamos retomar?", facts=facts)
    assert "Entrega" in summary and "objeção" in summary and "inferência" in summary
    assert len(summary.encode()) <= 640
    with a._connect() as db:
        assert set(db.execute("SELECT value FROM relationship_evidence")) == {
            (facts[0].id,),
            ("objeção",),
            ("consulta de preço",),
        }


def test_verified_only_metrics_and_contact_forgetting(lab):
    from rj_studio_ai.livia_pg.cluster import owner

    a = lab()
    m = a.relationship_memory
    first = incoming(a, "Pode marcar")
    m.recall(a, first, "Pode marcar", (), 640)
    second = incoming(a, "Já paguei")
    assert m.commercial_metrics(second) is None
    now = datetime.now(UTC)
    with pytest.raises(PersistenceUnavailable), a._connect() as db:
        db.execute("INSERT INTO relationship_settlements VALUES ('x',?,?,2000,NULL)", (first, now))
    with owner(a._db.info.dbname) as db:
        for ref, src, days, value in [
            ("a", first, 10, 4000),
            ("b", second, 2, 3000),
            ("c", first, 370, 100),
        ]:
            db.execute(
                "INSERT INTO relationship_settlements VALUES (%s,%s,%s,%s,NULL)",
                (ref, src, now - timedelta(days=days), value),
            )
    assert m.commercial_metrics(second) == dict(
        purchases_365d=2, average_cents_brl=3500, mean_interval=timedelta(days=8)
    )
    third = incoming(a, "Já paguei", number=2)
    assert m.commercial_metrics(third) is None
    with owner(a._db.info.dbname) as db:
        db.execute("UPDATE relationship_settlements SET reversed_at=now() WHERE receipt='a'")
    assert m.commercial_metrics(second)["mean_interval"] is None
    assert m.commercial_metrics(second)["average_cents_brl"] == 3000
    a.pause(True, a.admission())
    m.forget(first)
    a.pause(False, a.admission())
    assert m.commercial_metrics(second) is None
    with pytest.raises(ConversationForgotten):
        m.recall(a, first, "Pode marcar", (), 640)
    assert not recall(a, "Quero retomar")
    with a._connect() as db:
        assert not db.execute("SELECT 1 FROM relationship_evidence").fetchall()


def test_negative_and_pending_do_not_become_received_media(lab):
    a = lab()
    recall(a, "Prefiro sexta")
    recall(a, "Não posso mais na sexta.")
    recall(a, "Vou enviar a foto")
    summary = recall(a, "Oii, consegui sim")
    assert "evitar sexta" in summary and "possível envio de foto" in summary
    recall(a, "Já enviei")
    correction = recall(a, "Retomar")
    assert "não solicitar novamente" in correction and "possível envio" not in correction
    assert "recebido" not in correction


def test_builder_cache_boundary_and_durable_forgetting(lab):
    from types import SimpleNamespace

    from test_commercial_turn import NativeProfile

    from rj_studio_ai.conversation_context import ConversationContextLimits
    from rj_studio_ai.operational_intelligence import VersionedContext
    from rj_studio_ai.providers.openai_contract import response_request

    def build(text, *, history_budget=2000):
        builder = VersionedContext(
            store=a,
            salon_knowledge=NativeProfile(),
            limits=ConversationContextLimits(
                use_history_for_knowledge=True,
                history_token_budget=history_budget,
                maximum_prior_messages=2,
            ),
        )
        return builder.build(inbound_message_id=incoming(a, text), current_body=text)

    a = lab()
    a.commercial = True
    build("Prefiro sexta-feira")
    build("ok")
    build("ok")
    context = build("Consegui sim")
    assert all("sexta" not in turn.body for turn in context.history)
    assert "sexta" in context.relationship_notes
    request = response_request(
        SimpleNamespace(body="Consegui sim"),
        context,
        model="synthetic",
        reasoning_effort="low",
        max_output_tokens=500,
        optimize_native=True,
    )
    assert {"role": "user", "content": context.relationship_notes} in request["input"]
    assert all(
        "Memória anterior" not in str(t) for t in request["input"] if t["role"] == "developer"
    )
    assert request["input"][-1] == {"role": "user", "content": "Consegui sim"}
    assert not build("Consegui sim", history_budget=10).relationship_notes

    def revision():
        with a._connect() as db:
            return db.execute("SELECT revision FROM relationship_cursor").fetchone()[0]

    before = revision()
    a.commercial = False
    assert not build("Consegui sim").relationship_notes
    assert not build("Prefiro domingo").relationship_notes
    assert revision() == before
    a.commercial = True
    assert "sexta" in build("Quando?").relationship_notes
    build("Prefiro sábado")
    a.pause(True, a.admission())
    a.relationship_memory.forget(1)
    a.pause(False, a.admission())
    a.close()
    a = lab()
    a.commercial = False
    after = build("O que combinamos?")
    assert not after.relationship_notes and not after.history
    assert after.history_may_be_incomplete
    assert [turn.body for turn in build("Oi").history] == ["O que combinamos?"]


def test_install_refuses_channel(lab):
    from rj_studio_ai.livia_pg.cluster import owner

    a = lab()
    name = a._db.info.dbname
    a.close()
    with owner(name) as db, db.transaction(), pytest.raises(PersistenceUnavailable):
        db.execute("CREATE TABLE livia_channel (dummy int)")
        install_memory(db)


def test_forget_hides_all_accepted_segments_from_recall_but_preserves_audit(lab):
    from test_pg_segments import PARTS, plan, visible

    from rj_studio_ai.conversation_context import ConversationContextLimits
    from rj_studio_ai.operational_intelligence import VersionedContext

    a = lab(segments=True)
    a.running = a.commercial = True
    a.segment_limit = 3
    first = plan(a).delivery.run_once()
    for delay in (2, 4):
        assert (
            a.capture_next_segment(now=first.accepted_at + timedelta(seconds=delay)) == "accepted"
        )
    assert visible(a) == list(PARTS)
    a.pause(True, a.admission())
    a.relationship_memory.forget(1)
    a.pause(False, a.admission())
    text = "Oi de novo"
    context = VersionedContext(
        store=a, salon_knowledge=a.profile, limits=ConversationContextLimits()
    ).build(inbound_message_id=incoming(a, text), current_body=text)
    assert not context.history and not context.relationship_notes
    assert visible(a) == list(PARTS)


def test_forget_requires_pause_and_blocks_unsent_tail(lab):
    from test_pg_segments import PARTS, plan, visible

    a = lab(segments=True)
    a.running = a.commercial = True
    a.segment_limit = 3
    first = plan(a).delivery.run_once()
    with pytest.raises(ValueError, match="Pause"):
        a.relationship_memory.forget(1)
    a.pause(True, a.admission())
    a.relationship_memory.forget(1)
    a.pause(False, a.admission())
    with a._connect() as db:
        assert a.relationship_memory.forgotten(db, 1)
    a.capture_next_segment(now=first.accepted_at + timedelta(seconds=3))
    assert visible(a) == [PARTS[0]]


def test_already_claimed_entry_forgotten_before_context_never_reaches_model(lab):
    from test_commercial_turn import ClosingDouble, NativeProfile

    from rj_studio_ai.livia_local.pipeline import Pump

    a = lab()
    a.profile = NativeProfile()
    a.commercial = a.running = True
    inbound = incoming(a, "Prefiro sexta")
    msg = a.load_recoverable_inbound_message(inbound_message_id=inbound)
    claim = a.claim_generation(msg)
    assert claim.acquired
    a.pause(True, a.admission())
    a.relationship_memory.forget(inbound)
    a.pause(False, a.admission())
    pump = Pump(a, model=ClosingDouble())
    assert pump.processing.responder.process_persisted(msg, preclaimed=claim) is None
    assert pump.model.calls == 0
    assert pump.delivery.run_once() is None


def test_forget_between_build_and_inference_does_not_disclose_or_charge(lab, monkeypatch):
    from test_commercial_turn import ClosingDouble, NativeProfile

    from rj_studio_ai.livia_local.pipeline import Pump

    store = lab()
    store.profile = NativeProfile()
    store.running = True
    inbound = incoming(store, "Prefiro sexta")
    msg = store.load_recoverable_inbound_message(inbound_message_id=inbound)
    pump = Pump(store, model=ClosingDouble())
    responder = pump.processing.responder
    build = responder._build_context

    def interrupt(*args):
        ctx = build(*args)
        store.pause(True, store.admission())
        store.relationship_memory.forget(inbound)
        store.pause(False, store.admission())
        return ctx

    monkeypatch.setattr(responder, "_build_context", interrupt)
    assert responder.process_persisted(msg) is None
    assert pump.model.calls == 0 and pump.delivery.run_once() is None


def test_an_active_model_exchange_must_drain_before_forget(lab):
    store = lab()
    store.running = True
    inbound = incoming(store, "Prefiro sexta")
    with store.relationship_memory.generation(inbound, 1) as allowed:
        assert allowed
        store.pause(True, store.admission())
        with pytest.raises(ValueError):
            store.relationship_memory.forget(inbound)
    store.relationship_memory.forget(inbound)


def test_resume_days_later_uses_dated_clues_and_drops_temporary_correction(lab):
    from rj_studio_ai.livia_pg.studio import Document

    store = lab()
    then = datetime.now(UTC)
    facts = (
        Document(items=[dict(category="service", topic="Montagem", statement="Fazemos montagem.")])
        .compile(then.isoformat())
        .facts
    )
    recall(store, "Quanto custa a montagem?", facts=facts)
    recall(store, "Sábado", facts=facts)
    recall(store, "sexta*", facts=facts)
    recall(store, "Vou enviar as medidas", facts=facts)
    store.close()
    store = lab()
    store.relationship_memory.clock = lambda: then + timedelta(days=4)
    resume = recall(store, "Oii, consegui sim", facts=facts)
    assert then.date().isoformat() in resume
    assert "Montagem" in resume and "sexta" in resume and "sabado" not in resume
    assert "possível envio de medidas" in resume
    store.relationship_memory.clock = lambda: then + timedelta(days=8)
    later = recall(store, "Oii, consegui sim", facts=facts)
    assert "sexta" not in later and "sabado" not in later and "Montagem" in later
