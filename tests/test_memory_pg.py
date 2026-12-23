"""V2 memory. Real PG isolation, optional semantic weights, C HTTP doubles and capture."""

import os
import statistics
from datetime import date, timedelta
from time import perf_counter
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import MANAGER, OTHER, PRO, READER, client, login
from test_agenda_pg import company as pg_company

from rj_studio_ai.livia_pg import assist, crm, embeddings, memory

memory_company = pg_company
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")
SEMANTIC = os.getenv("LIVIA_SEMANTIC_TEST") == "1"


def read(c, person, code=200):
    response = c.get("/api/memory/" + person)
    assert response.status_code == code, response.text
    return response.json()


def edit(c, person, item, action, value=None, expected=200):
    payload = dict(
        id=item["id"], version=item["version"], customer=person, action=action, value=value
    )
    response = c.post("/api/memory", json=payload)
    assert response.status_code == expected, response.text
    return response.json()


def field(demo, name, kind, **extra):
    return demo.post(
        "crm",
        op="field",
        key=uuid4().hex,
        name=name,
        type=kind,
        purpose="Atendimento",
        visibility="care",
        fill=True,
        use=True,
        ask=True,
        **extra,
    )["result"]["id"]


def declarations(demo):
    technique = field(demo, "Técnica", "choice", options=["Fita", "Microlink", "Queratina"])
    quantity = field(demo, "Quantidade", "number")
    birthday = field(demo, "Aniversário", "birthday")
    field(demo, "Cor da fita", "choice", options=["Mel", "Preta"], services=["hair"])
    return technique, quantity, birthday


def latest(db, ref):
    return db.execute(
        """SELECT max(m.id) FROM messages m
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        WHERE i.opaque_id=? AND m.direction='inbound'""",
        (ref,),
    ).fetchone()[0]


def test_progressive_review_restart_replay_and_tenant(memory_company):
    root, password, _, _, key = memory_company
    with client(root) as c:
        login(c, MANAGER, password)
        demo = Reception(c)
        store = c.app.state.pumps[key].store
        technique, quantity, birthday = declarations(demo)
        ref = assist.seed(store, "Uso fita, já retirei, tenho 100 g")
        with store._connect() as db:
            person = crm.person(db, ref)
            assert memory.values(db, person) == {technique: "Fita", quantity: "100"}
            inbound = latest(db, ref)
            snap = ref, memory.fingerprint(db, ref)
        data = read(c, person)
        assert not SEMANTIC or data["semantic"]
        items = {m["title"]: m for m in data["memories"]}
        assert set(items) == {"Técnica", "Quantidade", "Situação atual"}
        assert "Uso fita" in items["Técnica"]["source"]
        edit(c, person, items["Técnica"], "correct", "Inválida", 422)
        edit(c, person, items["Técnica"], "correct", "Queratina")
        edit(c, person, items["Técnica"], "delete", expected=409)
        edit(c, person, items["Quantidade"], "restrict")
        edit(c, person, items["Situação atual"], "delete")
        with store._connect() as db:
            assert not memory.unchanged(db, snap)
            assert memory.values(db, person) == {technique: "Queratina"}
            assert memory.values(db, person, include_internal=True)[quantity] == "100"
            memory.observe(db, ref, inbound)
            assert db.execute(
                "SELECT failed FROM memory_usage WHERE purpose='extract'"
            ).fetchone() == (0,)
        for member in (PRO, READER):
            login(c, member, password)
            read(c, person, 403)
            assert (
                c.post("/api/memory/search", json=dict(customer=person, query="oi")).status_code
                == 403
            )
            edit(c, person, items["Técnica"], "delete", expected=403)
        login(c, OTHER, password)
        read(c, person, 404)
        assert (
            c.post("/api/memory/search", json=dict(customer=person, query="oi")).status_code == 404
        )
        edit(c, person, items["Técnica"], "delete", expected=404)
        other = next(pump.store for k, pump in c.app.state.pumps.items() if k != key)
        with other._connect() as db:
            assert not memory.search(db, person, "Fita", embeddings.encode("Fita"))
            assert not memory.fingerprint(db, ref)
    with client(root) as c:
        login(c, MANAGER, password)
        store = c.app.state.pumps[key].store
        with store._connect() as db:
            memory.observe(db, ref, inbound)
        memory.rebuild(store, force=True)
        assert {m["value"] for m in read(c, person)["memories"]} == {"Queratina", "100"}
        with store._connect() as db:
            assert memory.values(db, person) == {technique: "Queratina"}
            assert birthday not in memory.values(db, person)
            assert db.execute("SELECT value FROM care_memory WHERE state='deleted'").fetchone() == (
                "",
            )
            assert not memory.search(db, person, "retirou", None)
        args = dict(
            message="Oi",
            facts={},
            history=[dict(role="user", content="Uso fita")],
            timestamps=["2025-01-01 00:00"],
        )
        memory.enrich(store, inbound, args)
        assert not args["history"]
        assert "Queratina" in str(args) and "Uso fita" not in str(args)
        assert "100" not in str(args) and "Já retirou" not in str(args)


def visit(db, customer, service, ago=140, status="done"):
    from rj_studio_ai.knowledge_versions import canonical

    uid = uuid4().hex
    body = dict(
        id=uid,
        customer=customer,
        sender=None,
        status=status,
        version=1,
        day=(date.today() - timedelta(days=ago)).isoformat(),
        items=[dict(name=service, service="svc", staff="staff", start=540, end=600)],
        start=540,
        end=600,
        history=[],
        note="ANOTAÇÃO RESTRITA",
        origin="Recepção",
        fit=False,
    )
    db.execute(
        "INSERT INTO agenda_records(kind,id,body) VALUES('visits',?,?::jsonb)",
        (uid, canonical(body)),
    )
    return uid


EPISODES = [
    ("Penteado de noiva", "Coque baixo com mechas iluminadas para a cerimônia"),
    ("Formatura", "Penteado com trança na entrega do diploma"),
    ("Férias", "Corte curto para viajar ao litoral"),
    ("Manicure", "Esmalte vermelho nas mãos"),
    ("Hidratação", "Tratamento de nutrição para fios ressecados"),
]
QUESTIONS = [
    ("Quero aquele cabelo de antes do casamento", 0),
    ("Lembra como fiquei para as bodas?", 0),
    ("Que penteado fiz na minha colação?", 1),
    ("Fiz algo antes de ir à praia?", 2),
    ("Pintei as unhas de qual cor?", 3),
    ("Meu cabelo estava muito seco, como tratamos?", 4),
    ("Fiz uma trança na formatura?", 1),
    ("Qual era o tom do esmalte na manicure?", 3),
]


def test_hybrid_rrf_reindex_ambiguity_and_real_visit(memory_company, monkeypatch):
    root, password, _, _, key = memory_company
    with client(root) as c:
        login(c, MANAGER, password)
        demo = Reception(c)
        store = c.app.state.pumps[key].store
        ref, _ = demo.send("Oi")
        with store._connect() as db:
            person = crm.person(db, ref)
            assert not SEMANTIC or memory._vectors(db)
            ids = []
            for i, (title, value) in enumerate(EPISODES):
                v = visit(db, person, title, 140 + i)
                ids.append(memory.seed(db, person, title, value, visit=v, days_ago=140 + i))
            restricted = memory.seed(
                db, person, "RESERVADO", "Segredo da cerimônia", kind="preference", allowed=False
            )
            memory.seed(db, person, "Talvez", "Gosta de vermelho", kind="hypothesis")
            memory.seed(db, person, "Viagem", "Volta no domingo", kind="temporary", days=7)
            memory.seed(
                db,
                person,
                "Recebeu orçamento",
                "Nunca aconteceu",
                visit=visit(db, person, "RESERVA", status="cancelled"),
            )
            memory.seed(
                db, person, "Ficha alheia", "Outra noiva", visit=visit(db, "outra", "TERCEIRA")
            )
            memory.seed(db, "outra", "Penteado de noiva", "casamento", kind="preference")
        indexed = memory.rebuild(store)
        assert not SEMANTIC or indexed >= len(ids)
        timings = []
        hits = lexical = first = 0
        for question, target in QUESTIONS:
            then = perf_counter()
            vector = embeddings.encode(question)
            assert not SEMANTIC or vector
            with store._connect() as db:
                result = memory.search(db, person, question, vector)
                timings.append(round((perf_counter() - then) * 1000, 1))
                literal = memory.search(db, person, question, None)
            assert all(row[0] in ids for row in result)
            hits += ids[target] in [r[0] for r in result]
            first += bool(result and result[0][0] == ids[target])
            lexical += ids[target] in [r[0] for r in literal]
            print("Question", question, "targets", target, "got", [ids.index(r[0]) for r in result])
        print(
            "recall",
            hits,
            "first",
            first,
            "lexical",
            lexical,
            "ms",
            timings,
            statistics.median(timings),
        )
        if SEMANTIC:
            assert hits >= 6 and hits > lexical
            message = QUESTIONS[0][0]
            with store._connect() as db:
                assert not memory.search(db, person, message, None)
            lookup = demo.post("memory/search", customer=person, query=message)
            assert lookup["semantic"] and not lookup["ambiguous"]
            assert lookup["results"][0]["id"] == ids[0]
            assert lookup["results"][0]["visit"]["services"] == ["Penteado de noiva"]
            assert "ANOTAÇÃO" not in str(lookup)
            _, reply = demo.send(message, ref)
            assert "Penteado de noiva" in reply
            assert "ANOTAÇÃO" not in reply and "RESERVADO" not in reply
            with store._connect() as db:
                memory.seed(db, person, *EPISODES[0], visit=visit(db, person, "Segunda", ago=280))
            assert demo.post("memory/search", customer=person, query=message)["ambiguous"]
            _, reply = demo.send(message, ref)
            assert "detalhe" in reply and "Penteado" not in reply
        with store._connect() as db:
            assert not memory.search(db, person, "Volta no domingo", None)
            assert not memory.search(db, person, "Nunca aconteceu", None)
            assert not memory.search(db, person, "Outra noiva", None) or all(
                row[0] in ids or row[1] == "Penteado de noiva"
                for row in memory.search(db, person, "Outra noiva", None)
            )
            if memory._vectors(db):
                assert not db.execute(
                    "SELECT 1 FROM memory_embeddings WHERE id=?", (restricted,)
                ).fetchone()
        monkeypatch.setattr(embeddings, "encode", lambda _: None)
        args = dict(message="Lembra da formatura?", facts={}, history=[])
        with store._connect() as db:
            inbound = latest(db, ref)
        memory.enrich(store, inbound, args)
        assert args["facts"]["care_context"]["visits"][0]["title"] == "Formatura"
        assert args["facts"]["care_context"]["visits"][0]["detail"] == EPISODES[1][1]
        assert "ANOTAÇÃO" not in str(args)


def test_revoked_while_embedding_and_preference_change(memory_company, monkeypatch):
    root, password, _, _, key = memory_company
    with client(root) as c:
        login(c, MANAGER, password)
        store = c.app.state.pumps[key].store
        demo = Reception(c)
        ref, _ = demo.send("Prefiro de manhã")
        demo.send("Agora prefiro à tarde", ref)
        with store._connect() as db:
            person = crm.person(db, ref)
            inbound = latest(db, ref)
        item = next(m for m in read(c, person)["memories"] if m["state"] == "active")
        assert item["value"] == "à tarde"
        args = dict(message="Oi", facts={}, history=[])
        memory.enrich(store, inbound, args)
        assert "à tarde" in str(args) and "manhã" not in str(args)
        original = embeddings.encode

        def interrupt(text):
            edit(c, person, item, "delete")
            return original(text)

        monkeypatch.setattr(embeddings, "encode", interrupt)
        if SEMANTIC:
            assert memory.rebuild(store, force=True) == 0
        else:
            edit(c, person, item, "delete")
        monkeypatch.setattr(embeddings, "encode", original)
        with store._connect() as db:
            memory.observe(db, ref, inbound)
        assert memory.rebuild(store, force=True) == 0
        with store._connect() as db:
            assert not memory.search(db, person, "manhã tarde", original("tarde"))
            assert not db.execute("SELECT 1 FROM care_memory WHERE allowed").fetchone()


def test_partial_messages_correction_refusal_and_episode(memory_company):
    from datetime import UTC, datetime

    from rj_studio_ai.domain import EventOrigin, InboundMessageReceived, ProviderEventMetadata

    root, password, _, _, key = memory_company
    with client(root) as c:
        login(c, MANAGER, password)
        demo = Reception(c)
        store = c.app.state.pumps[key].store
        technique, quantity, _ = declarations(demo)
        ref = assist.seed(store, "Uso", since=1)
        with store._connect() as db:
            person = crm.person(db, ref)
            done = visit(db, person, "Corte")
        now = datetime.now(UTC) - timedelta(seconds=45)

        def send(text, offset):
            stamp = now + timedelta(seconds=offset) if offset is not None else datetime.now(UTC)
            operation = uuid4().hex
            event = InboundMessageReceived(
                store.batching_provider,
                operation,
                store.customer(ref),
                store.channel,
                text,
                metadata=ProviderEventMetadata(
                    operation, EventOrigin.CUSTOMER, stamp, message_occurred_at=stamp
                ),
            )
            # All arrive now. Source times can differ, including out-of-order events.
            store.record_webhook_events(
                (event,), require_message_provenance=True, suppress_generation=True
            )

        send("fita", 1)
        send("Tenho 100", 2)
        send("g", 3)
        send("Prefiro não informar", 4)
        with store._connect() as db:
            assert memory.values(db, person) == {technique: "Fita", quantity: "100"}
            assert not any(f["ask"] for f in crm.context(db, person)["fields"])
        send("Não uso mais fita", 5)
        with store._connect() as db:
            assert memory.values(db, person) == {quantity: "100"}
        send("Uso queratina", 7)
        send("Uso microlink", 6)
        send("Amei o corte para a formatura", 8)
        with store._connect() as db:
            assert memory.values(db, person) == {technique: "Queratina", quantity: "100"}
            assert db.execute(
                "SELECT visit FROM care_memory WHERE customer=? AND kind='episode'", (person,)
            ).fetchone() == (done,)
            assert db.execute(
                "SELECT failed FROM memory_usage WHERE purpose='extract'"
            ).fetchone() == (0,)
            mid = latest(db, ref)
        args = dict(message="O que fiz naquela formatura?", facts={}, history=[])
        memory.enrich(store, mid, args)
        assert args["facts"]["care_context"]["visits"][0]["services"] == ["Corte"]
        with store._connect() as db:
            db.execute(
                """UPDATE agenda_records SET body=jsonb_set(body,'{status}','"cancelled"')
                WHERE kind='visits' AND id=?""",
                (done,),
            )
        args = dict(message="O que fiz naquela formatura?", facts={}, history=[])
        memory.enrich(store, mid, args)
        assert args["facts"]["care_context"]["clarify"]
        assert "visits" not in args["facts"]["care_context"]

        # Distinct inbound IDs do not protect a late event predating the erasure.
        item = next(m for m in read(c, person)["memories"] if m["title"] == "Quantidade")
        edit(c, person, item, "delete")
        send("Tenho 100 g", 9)
        with store._connect() as db:
            assert quantity not in memory.values(db, person)
            result, received = db.execute(
                """SELECT e.result, to_char(m.created_at::timestamptz AT TIME ZONE
                'America/Sao_Paulo','YYYY-MM-DD HH24:MI') FROM memory_events e
                JOIN messages m ON m.id=e.inbound WHERE e.inbound=?""",
                (latest(db, ref),),
            ).fetchone()
            assert result == "late"
        send("Tenho 120 g", None)
        with store._connect() as db:
            assert memory.values(db, person)[quantity] == "120"
            mid = latest(db, ref)
        args = dict(
            message="Tenho 120 g",
            facts={},
            history=[dict(role="user", content="Tenho 100 g")],
            timestamps=[received],
        )
        memory.enrich(store, mid, args)
        assert not args["history"]
        assert "120" in str(args["facts"]) and "100" not in str(args["facts"])


def test_agenda_base_upgrade_and_readback(tmp_path):
    import psycopg

    from rj_studio_ai.livia_pg import agenda, agenda_chat, cluster, driver, turn

    def baseline(db):
        turn.migrate_private(db)
        agenda.migrate(db)
        agenda_chat.migrate(db)

    def upgrade(db):
        baseline(db)
        crm.migrate(db)
        memory.migrate(db)

    folder = tmp_path / "migration"
    dsn = cluster.provision_db(folder, "migration", baseline)
    role = psycopg.sql.Identifier(cluster.credentials(folder, "migration")[0])
    try:
        with psycopg.connect(dsn) as db:
            assert not db.execute("SELECT to_regclass('public.care_memory')").fetchone()[0]
            db.execute("""INSERT INTO agenda_records(kind,id,body) VALUES
                ('customers','person','{"name":"Bia Lima","version":2}'),
                ('visits','visit','{"customer":"person","status":"done","version":4}')""")
            prior = db.execute("SELECT * FROM agenda_records ORDER BY seq").fetchall()
        for migrate in (upgrade, upgrade, baseline):
            assert cluster.provision_db(folder, "migration", migrate) == dsn
            with psycopg.connect(dsn) as db:
                assert driver.current_schema(db)
                assert db.execute("SELECT * FROM agenda_records ORDER BY seq").fetchall() == prior
                assert not db.execute("SELECT 1 FROM care_memory").fetchone()
                if SEMANTIC:
                    assert db.execute(
                        "SELECT extversion FROM pg_extension WHERE extname='vector'"
                    ).fetchone()
    finally:
        with cluster.owner() as db:
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(role))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(role))
