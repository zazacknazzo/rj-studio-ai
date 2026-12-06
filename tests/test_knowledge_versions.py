from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from rj_studio_ai.knowledge_versions import (
    KnowledgeConflict,
    KnowledgeDocument,
    KnowledgeVersions,
    LiveKnowledge,
    tally_proposals,
)
from rj_studio_ai.operational_intelligence import narrow_price_fact

BASELINE = Path(__file__).parents[1] / "knowledge/rj_studio.yaml"


@pytest.fixture
def versions(tmp_path):
    return KnowledgeVersions(tmp_path / "intelligence.db", BASELINE)


def test_baseline_is_preserved_and_changed_approved_fact_loses_approval(versions):
    original = versions.get()
    assert len(original["document"]["facts"]) == 22
    doc = deepcopy(original["document"])
    fact = next(f for f in doc["facts"] if f["id"] == "precos-progressiva")
    fact["statement"] = "Progressiva: R$ 999,00."
    draft = versions.save(doc, base=original["id"], actor="operador")
    changed = next(f for f in draft["document"]["facts"] if f["id"] == fact["id"])
    assert changed["status"] == "pending" and changed["approved_by"] is None
    assert versions.get()["document"] == original["document"]
    assert "999" in versions.diff(draft["id"])


def test_publication_changes_live_pipeline_snapshot_and_rollback_retains_history(versions):
    old = versions.get()
    doc = deepcopy(old["document"])
    doc["personality"]["tone"] = "elegante"
    fact = next(f for f in doc["facts"] if f["id"] == "preco-botox-capilar")
    fact["statement"] = "Botox capilar: R$ 190,00."
    draft = versions.save(doc, base=old["id"], actor="operador")
    live = LiveKnowledge(versions)
    assert "180" in next(f.statement for f in live.load() if f.id == fact["id"])
    # Re-saving a draft preserves a reviewable ancestry to the active baseline.
    draft = versions.save(draft["document"], base=draft["id"], actor="operador")
    published = versions.publish(
        draft["id"], revision=old["revision"], actor="Responsável", approve_ids=[fact["id"]]
    )
    assert "190" in next(f.statement for f in live.load() if f.id == fact["id"])
    assert published["document"]["personality"]["tone"] == "elegante"
    rolled = versions.publish(
        old["id"], revision=published["revision"], actor="Responsável", rollback=True
    )
    assert rolled["document"] == old["document"]
    assert len(versions.list()) >= 4


def test_conflicts_and_stale_revision_cannot_publish(versions):
    active = versions.get()
    doc = deepcopy(active["document"])
    doc["conflicts"] = [
        {
            "id": "preco",
            "description": "Duas fontes para o mesmo preço",
            "resolved": False,
            "resolution": "",
        }
    ]
    draft = versions.save(doc, base=active["id"], actor="operador")
    with pytest.raises(KnowledgeConflict, match="unresolved"):
        versions.publish(draft["id"], revision=active["revision"], actor="Responsável")
    other = versions.save(active["document"], base=active["id"], actor="operador")
    versions.publish(other["id"], revision=active["revision"], actor="Responsável")
    with pytest.raises(KnowledgeConflict, match="revision"):
        versions.publish(other["id"], revision=active["revision"], actor="Responsável")


def test_price_is_never_availability_evidence(versions):
    doc = versions.get()["document"]
    doc["services"] = [
        {
            "id": "progressiva",
            "name": "Progressiva",
            "state": "available",
            "availability_fact_id": "precos-progressiva",
            "price_fact_ids": ["precos-progressiva"],
        }
    ]
    with pytest.raises(ValidationError, match="separate_approved"):
        KnowledgeDocument.model_validate(doc)
    doc["services"][0]["state"] = "pending"
    KnowledgeDocument.model_validate(doc)


def test_technical_approval_needs_professional_validation(versions):
    active = versions.get()
    doc = deepcopy(active["document"])
    doc["facts"].append(
        {
            "id": "cuidado-teste",
            "category": "policy",
            "topic": "cuidado teste",
            "status": "pending",
            "fact_type": "technical",
            "statement": "Orientação de teste.",
            "source": "Revisão profissional de teste",
            "reviewed_at": "2026-12-02",
            "approved_by": None,
            "validated_by": [],
        }
    )
    draft = versions.save(doc, base=active["id"], actor="operador")
    with pytest.raises(ValidationError, match="validated_by"):
        versions.publish(
            draft["id"],
            revision=active["revision"],
            actor="Responsável",
            approve_ids=["cuidado-teste"],
        )
    assert versions.get()["id"] == active["id"]


def test_tally_confirms_are_proposals_and_conflicts_are_retained(versions):
    before = versions.get()
    export = {
        "questions": [{"id": "a", "label": "Progressiva alisamento"}],
        "submissions": [
            {"id": "synthetic", "responses": [{"questionId": "a", "answer": "confirmo"}]},
            {"id": "synthetic2", "responses": [{"questionId": "a", "answer": "Preço R$ 999"}]},
        ],
    }
    proposals = tally_proposals(export, before["document"])
    assert proposals[0]["kind"] == "confirmation"
    assert proposals[1]["conflicts"]
    assert all(p["status"] == "pending" and p["requires_review"] for p in proposals)
    assert versions.get() == before


def test_price_detail_keeps_exact_approved_amount_and_ambiguous_query_keeps_table(versions):
    fact = next(f for f in LiveKnowledge(versions).load() if f.id == "precos-progressiva")
    detail = narrow_price_fact(fact, "Meu cabelo é longo")
    assert detail.statement == "Escova progressiva: longo, R$ 250,00."
    assert detail.id == fact.id and detail.source == fact.source
    assert narrow_price_fact(fact, "Curto ou longo?") == fact
    assert narrow_price_fact(fact, "Não é longo") == fact
    assert "270,00" in narrow_price_fact(fact, "extra longo").statement


def test_compare_two_historical_personalities_does_not_change_publication(versions):
    baseline = versions.get()
    doc = deepcopy(baseline["document"])
    doc["personality"]["tone"] = "elegante"
    first = versions.save(doc, base=baseline["id"], actor="operador")
    doc["personality"]["tone"] = "direto"
    second = versions.save(doc, base=first["id"], actor="operador")
    comparison = versions.diff(second["id"], against=first["id"])
    assert '-    "tone": "elegante"' in comparison
    assert '+    "tone": "direto"' in comparison
    assert versions.get() == baseline


def test_review_migration_preserves_existing_feedback_and_private_scope(tmp_path):
    import sqlite3

    path = tmp_path / "old-intelligence.db"
    with sqlite3.connect(path) as c:
        c.execute(
            "CREATE TABLE feedback(id INTEGER PRIMARY KEY, scope TEXT NOT NULL, "
            "message_id INTEGER NOT NULL, rating TEXT NOT NULL, ideal TEXT NOT NULL, "
            "note TEXT NOT NULL, created_at TEXT NOT NULL)"
        )
        c.execute("INSERT INTO feedback VALUES(1,'old',2,'correction','ideal','note','date')")
    versions = KnowledgeVersions(path, BASELINE)
    old = versions.regressions("old")[0]
    assert old["ideal"] == "ideal" and old["evidence"] == old["scores"] == {}
    assert versions.regressions("other") == []
    evidence = {"response": "Resposta sintética", "trace": {"personality_version": 1}}
    versions.feedback("new", 2, "good", evidence=evidence, scores={"empathy": 5})
    assert versions.regressions("new") == []
    assert versions.reviews("new")[0]["evidence"] == evidence
    assert versions.reviews("new")[0]["scores"] == {"empathy": 5}
    assert len(versions.reviews("old")) == 1


@pytest.mark.parametrize(
    "scores", [{"empathy": 0}, {"factual_accuracy": 6}, {"empathy": True}, {"arbitrary": 3}]
)
def test_review_rejects_invalid_or_undeclared_scores_without_writing(versions, scores):
    with pytest.raises(ValidationError):
        versions.feedback("synthetic", 2, "good", scores=scores)
    assert versions.reviews("synthetic") == []


def test_review_context_redaction_is_explicit_scoped_and_preserves_scores_and_versions(versions):
    from datetime import UTC, datetime

    evidence = {
        "input": "Synthetic customer",
        "response": "Synthetic response",
        "observed_history": [{"body": "Synthetic history"}],
        "trace": {"personality_version": 1},
        "reply_to": 1,
    }
    for scope in ("selected", "other"):
        versions.feedback(
            scope,
            2,
            "correction",
            "Keep ideal",
            "Keep note",
            evidence=evidence,
            scores={"empathy": 4},
        )
    cutoff = datetime(2099, 1, 1, tzinfo=UTC)
    assert versions.purge_review_evidence("selected", before=cutoff)["redacted"] == 0
    assert versions.reviews("selected")[0]["evidence"] == evidence
    assert versions.purge_review_evidence("selected", before=cutoff, apply=True)["redacted"] == 1
    review = versions.reviews("selected")[0]
    assert review["evidence"]["input"] is review["evidence"]["response"] is None
    assert review["evidence"]["observed_history"] == []
    assert review["evidence"]["trace"] == {"personality_version": 1}
    assert review["ideal"] == "Keep ideal" and review["note"] == "Keep note"
    assert review["scores"] == {"empathy": 4}
    assert versions.reviews("other")[0]["evidence"] == evidence
    assert versions.purge_review_evidence("selected", before=cutoff, apply=True)["matched"] == 0


def test_backend_and_console_can_initialize_the_same_legacy_database_together(tmp_path):
    import sqlite3
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = tmp_path / "shared-intelligence.db"
    with sqlite3.connect(path) as c:
        c.execute(
            "CREATE TABLE feedback(id INTEGER PRIMARY KEY, scope TEXT NOT NULL, "
            "message_id INTEGER NOT NULL, rating TEXT NOT NULL, ideal TEXT NOT NULL, "
            "note TEXT NOT NULL, created_at TEXT NOT NULL)"
        )
    barrier = Barrier(2)

    def boot():
        barrier.wait(timeout=10)
        return KnowledgeVersions(path, BASELINE).get()

    with ThreadPoolExecutor(max_workers=2) as pool:
        snapshots = list(pool.map(lambda _: boot(), range(2)))
    assert snapshots[0] == snapshots[1]
    versions = KnowledgeVersions(path)
    assert len(versions.list()) == 1
    assert len(versions.get()["document"]["facts"]) == 22
    versions.feedback("synthetic", 2, "good", scores={"empathy": 5})
    assert versions.reviews("synthetic")[0]["scores"] == {"empathy": 5}
