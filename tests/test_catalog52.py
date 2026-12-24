"""The two compared trees receive equivalent facts and no hidden language hints."""

import os
import secrets
from pathlib import Path

import pytest


@pytest.fixture
def fixture(monkeypatch):
    monkeypatch.syspath_prepend(str(Path("checks/livia").resolve()))
    import catalog52

    return catalog52


def test_distinct_publications(fixture):
    from rj_studio_ai.livia_pg.catalog import Service

    ids, names, sequences = set(), set(), set()
    for sample in ("central", "a", "b"):
        raw, staff = fixture.publication(sample)
        services = [Service.model_validate(row) for row in raw]
        assert len(services) == 6 and len(staff) == 2
        assert not any(s.synonyms for s in services)
        refs = {s.id for s in services} | {v.id for s in services for v in s.price.variants}
        labels = {s.name for s in services} | {person for person, _ in staff}
        assert not ids.intersection(refs) and not names.intersection(labels)
        ids.update(refs)
        names.update(labels)
        sequences.add(tuple((s.price.kind, s.price.cents) for s in services))
        assert sorted(s.price.cents for s in services if s.price.kind == "fixed") == [
            4000,
            5000,
            9500,
        ]
        assert {s.price.kind for s in services} == {"fixed", "minimum", "variant", "evaluation"}
    assert len(sequences) == 3


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PostgreSQL only")
@pytest.mark.parametrize("sample", ["central", "a", "b"])
def test_reopen_private_publication(fixture, sample, tmp_path):
    pg = pytest.importorskip("psycopg")
    from rehearsal49 import OPERATOR, open_panel
    from test_agenda_chat import Reception
    from test_pg_catalog import VOICE

    from rj_studio_ai.livia_pg import cluster

    root = tmp_path / sample
    password = secrets.token_urlsafe(20)
    with open_panel(root) as c:
        company = fixture.configure(root, c, password, sample)
    try:
        with open_panel(root) as c:
            desk = Reception(c)
            desk.login(OPERATOR, password)
            store = c.app.state.pumps[company].store
            facts = store.profile.snapshot()
            state = desk.agenda()
            assert facts["dialogues"] == VOICE["examples"]
            assert facts["document"]["personality"]["strategy"] == VOICE["strategy"]
            assert facts["guidance"]
            assert all(not service["synonyms"] for service in facts["catalog"])
            assert len(facts["catalog"]) == 6
            assert len(state["staff"]) == 2 and not state["visits"]
            skills = [s for member in state["staff"] for s in member["skills"]]
            assert {s["service"] for s in skills} == {s["id"] for s in state["services"]}
            assert sorted(s["minutes"] for s in skills) == [30, 30, 45, 45, 45, 60]
            assert not store.interactive and store.used == 0
    finally:
        with cluster.owner() as db:
            for key in ("control", company):
                ref = pg.sql.Identifier(cluster.credentials(root, key)[0])
                db.execute(pg.sql.SQL("DROP DATABASE {}").format(ref))
                db.execute(pg.sql.SQL("DROP ROLE {}").format(ref))
