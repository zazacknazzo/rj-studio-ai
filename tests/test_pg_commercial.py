"""Integration from a published profile through a single mocked HTTP call to capture."""

import os
from datetime import UTC, datetime, timedelta

import pytest
from test_commercial import PARTS, PAYLOAD, PLAN
from test_pg_segments import inbound, visible

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.fixture
def commercial_lab(tmp_path):
    from rj_studio_ai.livia_local.company_store import Settings
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.laboratory import migrate_lab
    from rj_studio_ai.livia_pg.store import PgStore

    dsn = provision_db(tmp_path, "pilot", migrate_lab)
    store = PgStore(
        dsn,
        tmp_path / "pilot",
        "pilot",
        "simulation-pilot",
        Settings(tone="adaptavel", closing=18, limit=10),
    )
    try:
        yield store
    finally:
        store.close()
        with owner() as db:
            name = psycopg.sql.Identifier(credentials(tmp_path, "pilot")[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(name))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(name))


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_published_turn_to_capture(commercial_lab, limit):
    from rj_studio_ai.livia_pg.laboratory import Pilot, lab_pump
    from rj_studio_ai.livia_pg.studio import Change, Document, Voice

    store = commercial_lab
    assert not Pilot().commercial and Pilot().segment_limit == 1
    with pytest.raises(ValueError):
        Pilot(segment_limit=2)
    calls = []

    def propose(data):
        calls.append(data)
        assert "commercial" in data["text"]["format"]["schema"]["properties"]
        ref = store.profile.document.facts[0].id
        assert ref in data["input"][0]["content"][0]["text"]
        return dict(PAYLOAD, commercial=dict(PLAN, references=[ref]))

    pump = lab_pump(store, "Aurora", create=True, policy=Pilot(True, limit), propose=propose)
    doc = Document(
        personality=Voice(response_mode="llm"),
        items=[
            dict(
                category="price",
                topic="entrega",
                statement="Entrega a partir de R$ 17,00, sujeita a avaliação.",
            )
        ],
    )
    store.profile.change("synthetic", Change(action="publish", revision=1, document=doc))
    store.running = True
    ident = inbound(store, "Quanto custa a entrega?")
    store.list_pending_generations(now=datetime.now(UTC) + timedelta(seconds=8))
    assert pump.processing.run_once()
    assert len(calls) == store.used == 1 and visible(store) == []
    assert pump.delivery.run_once().state == "accepted"
    assert visible(store) == ([PARTS[0]] if limit > 1 else [" ".join(PARTS)])
    store.capture_next_segment(now=datetime.now(UTC) + timedelta(seconds=3))
    assert visible(store) == (PARTS if limit > 1 else [" ".join(PARTS)])
    assert store.get_delivery_for_inbound(ident).state == "accepted"
    assert store.used == 1
