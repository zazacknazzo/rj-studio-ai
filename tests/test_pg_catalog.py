"""#42. Catalogue versions, no inference and no external transport."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from rj_studio_ai.livia_pg.catalog import Price

VOICE = json.loads(Path("knowledge/rj-studio-c.json").read_text())
SERVICE = {
    "id": "svc-a",
    "name": "Corte",
    "status": "active",
    "availability": "available",
    "guidance": "Pergunte pelo comprimento",
    "price": {
        "kind": "variant",
        "variants": [{"id": "var-a", "name": "Curto", "cents": 12501}],
    },
}
ITEMS = [
    dict(category="service", topic="Corte", statement="Texto anterior"),
    dict(category="price", topic="Corte", statement="Preço anterior"),
    dict(category="hours", topic="Horário", statement="Atendemos de manhã"),
]


@pytest.mark.parametrize(
    "invalid",
    [
        dict(kind="fixed", cents=0),
        dict(kind="minimum", cents=1.1),
        dict(kind="minimum", cents="50"),
        dict(kind="fixed", cents=True),
        dict(kind="range", cents=100, max_cents=99),
        dict(kind="range", max_cents=100),
        dict(kind="evaluation", cents=100),
        dict(kind="variant"),
        dict(kind="free", variants=SERVICE["price"]["variants"]),
        dict(kind="variant", variants=SERVICE["price"]["variants"] * 2),
    ],
)
def test_price_shape(invalid):
    with pytest.raises(ValidationError):
        Price(**invalid)


def test_catalogue_contract():
    pytest.importorskip("psycopg")
    from rj_studio_ai.livia_pg.studio import Document

    for value in [
        dict(kind="fixed", cents=10230),
        dict(kind="minimum", cents=5432),
        dict(kind="range", cents=100, max_cents=200),
        dict(kind="evaluation"),
        dict(kind="free"),
        SERVICE["price"],
    ]:
        assert Price.model_validate_json(Price(**value).model_dump_json()) == Price(**value)
    for invalid in [
        [SERVICE, dict(SERVICE, id="svc-b")],
        [SERVICE, dict(SERVICE, name="Diferente")],
        [dict(SERVICE, duration="fixed")],
        [dict(SERVICE, duration="variable", minutes=10)],
        [dict(SERVICE, availability=None)],
        [dict(SERVICE, price=None)],
    ]:
        with pytest.raises(ValidationError):
            Document(services=invalid)
    doc = Document(items=ITEMS, services=[SERVICE], personality=VOICE)
    assert doc.model_dump()["personality"] == VOICE
    assert [f.statement for f in doc.compile("2026-12-01").facts] == ["Atendemos de manhã"]
    assert len(Document(items=ITEMS).compile("2026-12-01").facts) == 3


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")
def test_catalog_publication_restart_and_concurrent_writers(tmp_path):
    psycopg = pytest.importorskip("psycopg")
    from rj_studio_ai.livia_local.company_store import Settings
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.store import PgStore
    from rj_studio_ai.livia_pg.studio import Change, Document, Published, migrate_studio

    settings = Settings(tone="adaptavel", closing=18, limit=10)
    stores = {}

    def boot(key, fresh):
        dsn = provision_db(tmp_path, key, migrate_studio)
        stores[key] = PgStore(dsn, tmp_path / key, key, "simulation-" + key, settings)
        return Published(stores[key], key, fresh)

    try:
        a, b = boot("aurora", True), boot("biruta", True)
        doc = Document(
            items=ITEMS,
            personality=VOICE,
            services=[
                SERVICE,
                dict(id="svc-b", name="Outra", status="archived"),
                dict(id="svc-c", name="Inativa"),
            ],
        )
        saved = a.change("op", Change(action="save", revision=1, document=doc))
        assert "catalog" not in a.snapshot() and saved["active"] == 1
        with pytest.raises(HTTPException) as stale:
            a.change("op", Change(action="publish", revision=2, document=Document()))
        assert stale.value.status_code == 409

        def publish(_):
            try:
                return a.change("op", Change(action="publish", revision=2, document=doc))["active"]
            except HTTPException as e:
                return e.status_code

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(publish, range(2))) == [2, 409]
        live = a.snapshot()
        assert live["dialogues"] == VOICE["examples"]
        assert live["guidance"] == {"svc-a": SERVICE["guidance"]}
        assert [s["id"] for s in live["catalog"]] == ["svc-a"]
        assert "guidance" not in live["catalog"][0]
        assert live["catalog"][0]["price"]["variants"][0]["cents"] == 12501
        assert "catalog" not in b.snapshot()
        stores["aurora"].close()
        a = boot("aurora", False)
        assert a.snapshot() == live
        a.change("op", Change(action="publish", revision=3, document=Document(services=[])))
        assert a.snapshot()["catalog"] == []
        result = a.change("op", Change(action="restore", revision=4, version=2))
        assert result["active"] == 4 and result["draft"] == doc.model_dump()
        assert a.snapshot() == dict(live, id=4)
    finally:
        for store in stores.values():
            store.close()
        with owner() as db:
            for key in stores:
                name = psycopg.sql.Identifier(credentials(tmp_path, key)[0])
                db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(name))
                db.execute(psycopg.sql.SQL("DROP ROLE {}").format(name))
