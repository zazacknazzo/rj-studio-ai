"""Immutable, explicitly published Salon Knowledge and personality snapshots."""

import difflib
import hashlib
import json
import os
import re
import sqlite3
import unicodedata
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from rj_studio_ai.salon_knowledge import (
    SalonKnowledgeCategory,
    SalonKnowledgeFact,
    SalonKnowledgeRepository,
    SalonKnowledgeStatus,
    _SalonKnowledgeDocument,
    _terms,
)


def utcnow():
    return datetime.now(UTC).isoformat()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class KnowledgeConflict(ValueError):
    pass


class ConversationExample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer: str = Field(min_length=1, max_length=600)
    response: str = Field(min_length=1, max_length=800)


class ReviewScores(BaseModel):
    """Optional human scores, never automatic training or trusted salon facts."""

    model_config = ConfigDict(extra="forbid")
    naturalness: int | None = Field(default=None, ge=1, le=5, strict=True)
    empathy: int | None = Field(default=None, ge=1, le=5, strict=True)
    consultative_diagnosis: int | None = Field(default=None, ge=1, le=5, strict=True)
    commercial_persuasion: int | None = Field(default=None, ge=1, le=5, strict=True)
    objections: int | None = Field(default=None, ge=1, le=5, strict=True)
    personalization: int | None = Field(default=None, ge=1, le=5, strict=True)
    contextual_continuity: int | None = Field(default=None, ge=1, le=5, strict=True)
    factual_accuracy: int | None = Field(default=None, ge=1, le=5, strict=True)
    next_step: int | None = Field(default=None, ge=1, le=5, strict=True)
    human_handoff: int | None = Field(default=None, ge=1, le=5, strict=True)


class Personality(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tone: Literal["acolhedor", "elegante", "direto", "adaptavel"] = "adaptavel"
    emojis: Literal["nenhum", "poucos", "adaptavel"] = "poucos"
    length: Literal["curta", "adaptavel", "detalhada"] = "adaptavel"
    price_style: Literal["catalog", "conversational"] = "catalog"
    response_mode: Literal["constrained", "llm"] = "constrained"
    strategy: str = Field(default="", max_length=1800)
    expressions: str = Field(default="", max_length=600)
    examples: list[ConversationExample] = Field(default_factory=list, max_length=12)

    def instructions(self):
        # These preferences never replace the institutional safety instructions.
        if self.response_mode == "llm":
            return (
                "Preferências editoriais aprovadas: "
                + canonical(self.model_dump())
                + "\nEscreva a resposta completa em reply_text, com suas próprias palavras. "
                "Cadastro e exemplos orientam, não são frases para copiar. Fale como parte "
                "do salão. Não anuncie espontaneamente ser IA; se perguntarem diretamente, "
                "seja honesta. Use o histórico, responda ao pedido atual e não repita uma "
                "pergunta que a cliente já respondeu. Se ela disser como assim, explique "
                "o que quis dizer e responda a dúvida original, em vez de repetir a pergunta. "
                "Preço em frase, sem dois-pontos nem catálogo de comprimentos; escolha o "
                "valor pertinente pelo contexto. Pergunte apenas o que realmente faltar. "
                "Sem CTA obrigatório, interrogatório ou contador de perguntas. Não peça "
                "foto para análise automática: essa capacidade não existe neste canal."
            )
        price_instructions = (
            "\nModo de preços conversacional aprovado: conduza a conversa, não apresente "
            "um catálogo. Não use dois-pontos nem liste todos os valores/tamanhos. "
            "Se falta comprimento ou variante necessária, pergunte esse detalhe antes "
            "de informar valores; não cite fact nem referência de preço enquanto faltar "
            "essa variante e não dê mínimo/máximo inventado. Use o que a cliente "
            "já contou, sem perguntar novamente. Com a opção definida, proponha em "
            "fact.wording uma frase natural com apenas o preço pertinente e todas as "
            "condições aprovadas. Acolhimento e próximo passo ficam em conversation. "
            "Você escolhe as palavras; os exemplos não são um script. Não acrescente "
            "pergunta ou CTA se a resposta já resolveu a dúvida."
            if self.price_style == "conversational"
            else ""
        )
        return (
            "Preferências editoriais aprovadas, subordinadas às regras de segurança e fatos: "
            + canonical(self.model_dump())
            + "\nExemplos orientam somente o estilo; valores, serviços e ações nos exemplos "
            "não são fatos. Adapte-se à cliente. Entenda o objetivo antes de recomendar. "
            "Responda ao conjunto das mensagens curtas; não repita perguntas respondidas. "
            "Não repita tabela inteira se a cliente já informou o comprimento ou variante. "
            "Faça uma pergunta útil por vez quando necessária. Acolha objeções, ajude a "
            "comparar opções aprovadas e sugira um próximo passo sem insistência. "
            "Ao encerrar, aceite a decisão. Não peça fotos: análise de imagens ainda não "
            "está disponível neste canal. Encaminhe à equipe quando a avaliação exigir foto."
            + price_instructions
        )


class ServiceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,79}$")
    name: str = Field(min_length=1, max_length=120)
    availability_fact_id: str | None = None
    price_fact_ids: list[str] = Field(default_factory=list, max_length=30)
    state: Literal["pending", "available", "unavailable"] = "pending"


class SourceConflict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1200)
    resolved: bool = False
    resolution: str = Field(default="", max_length=1200)


class KnowledgeDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: list[SalonKnowledgeFact] = Field(max_length=600)
    personality: Personality = Field(default_factory=Personality)
    services: list[ServiceEntry] = Field(default_factory=list, max_length=150)
    conflicts: list[SourceConflict] = Field(default_factory=list, max_length=150)

    @model_validator(mode="after")
    def references(self):
        base = _SalonKnowledgeDocument(version=1, facts=tuple(self.facts))
        facts = {f.id: f for f in self.facts}
        if len(facts) != len(self.facts):
            raise ValueError("duplicate_fact_id")
        SalonKnowledgeRepository._validate_references(base.facts, facts)
        if len({s.id for s in self.services}) != len(self.services):
            raise ValueError("duplicate_service_id")
        for service in self.services:
            fact = facts.get(service.availability_fact_id)
            if service.state != "pending" and (
                fact is None
                or fact.category is not SalonKnowledgeCategory.SERVICE
                or fact.status is not SalonKnowledgeStatus.APPROVED
            ):
                raise ValueError("service_requires_separate_approved_availability_fact")
            if any(
                ref not in facts or facts[ref].category is not SalonKnowledgeCategory.PRICE
                for ref in service.price_fact_ids
            ):
                raise ValueError("service_price_reference_invalid")
        return self


class KnowledgeVersions:
    def __init__(self, path: Path, baseline: Path | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.connect() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS versions (
                    id INTEGER PRIMARY KEY, parent INTEGER REFERENCES versions(id),
                    document TEXT NOT NULL, digest TEXT NOT NULL, created_at TEXT NOT NULL,
                    actor TEXT NOT NULL, note TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS publications (
                    id INTEGER PRIMARY KEY, version INTEGER NOT NULL REFERENCES versions(id),
                    previous INTEGER REFERENCES versions(id), actor TEXT NOT NULL,
                    created_at TEXT NOT NULL, action TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS active (
                    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                    version INTEGER NOT NULL REFERENCES versions(id), revision INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS imports (
                    digest TEXT PRIMARY KEY, created_at TEXT NOT NULL, source TEXT NOT NULL,
                    proposals TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY, scope TEXT NOT NULL, message_id INTEGER NOT NULL,
                    rating TEXT NOT NULL, ideal TEXT NOT NULL, note TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reply_traces (
                    scope TEXT NOT NULL, inbound_id INTEGER NOT NULL, data TEXT NOT NULL,
                    PRIMARY KEY(scope,inbound_id)
                );
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            # Backend and console share this database and may boot together.
            # Serialize inspect/ALTER and baseline creation as one short unit.
            c.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in c.execute("PRAGMA table_info(feedback)")}
            for column in ("evidence", "scores"):
                if column not in columns:
                    c.execute(
                        f"ALTER TABLE feedback ADD COLUMN {column} TEXT NOT NULL DEFAULT '{{}}'"
                    )
            if baseline is not None and c.execute("SELECT 1 FROM active").fetchone() is None:
                raw = yaml.safe_load(baseline.read_text())
                doc = KnowledgeDocument(facts=raw["facts"]).model_dump(mode="json")
                v = self._insert(c, doc, None, "baseline", "22 fatos preservados da baseline")
                c.execute("INSERT INTO active VALUES(1,?,1)", (v,))
                c.execute(
                    "INSERT INTO publications(version,previous,actor,created_at,action) "
                    "VALUES(?,NULL,'baseline',?,'baseline')",
                    (v, utcnow()),
                )
        os.chmod(self.path, 0o600)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=5)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=5000")
        c.execute("PRAGMA synchronous=FULL")
        try:
            with c:
                yield c
        finally:
            c.close()

    @staticmethod
    def _insert(c, document, parent, actor, note):
        encoded = canonical(document)
        return c.execute(
            "INSERT INTO versions(parent,document,digest,created_at,actor,note) "
            "VALUES(?,?,?,?,?,?)",
            (parent, encoded, hashlib.sha256(encoded.encode()).hexdigest(), utcnow(), actor, note),
        ).lastrowid

    def get(self, version=None):
        with self.connect() as c:
            active = c.execute("SELECT version,revision FROM active").fetchone()
            if active is None:
                raise KnowledgeConflict("knowledge_baseline_missing")
            v = c.execute("SELECT * FROM versions WHERE id=?", (version or active[0],)).fetchone()
            if v is None:
                raise KnowledgeConflict("knowledge_version_missing")
            result = dict(v)
            result["document"] = json.loads(result["document"])
            result.update(active_version=active[0], revision=active[1])
            result["published"] = bool(
                c.execute("SELECT 1 FROM publications WHERE version=?", (v["id"],)).fetchone()
            )
            return result

    def list(self):
        with self.connect() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT v.id,v.parent,v.created_at,v.actor,v.note,v.digest, "
                    "EXISTS(SELECT 1 FROM publications p WHERE p.version=v.id) AS published "
                    "FROM versions v ORDER BY v.id DESC LIMIT 100"
                )
            ]

    def save(self, document, *, base, actor, note=""):
        parent = self.get(base)
        raw = json.loads(canonical(document))
        previous = {f["id"]: f for f in parent["document"]["facts"]}
        for fact in raw["facts"]:
            # A caller cannot retain/invent approval by editing a source or a number.
            if fact != previous.get(fact["id"]):
                fact.update(status="pending", approved_by=None)
        # An edited availability fact invalidates the catalog's published claim too.
        approved = {f["id"] for f in raw["facts"] if f["status"] == "approved"}
        for service in raw.get("services", []):
            if service.get("availability_fact_id") not in approved:
                service["state"] = "pending"
        doc = KnowledgeDocument.model_validate(raw).model_dump(mode="json")
        with self.connect() as c:
            v = self._insert(c, doc, base, actor, note[:400])
        return self.get(v)

    def publish(self, version, *, revision, actor, approve_ids=(), rollback=False):
        if not isinstance(actor, str) or not 2 <= len(actor.strip()) <= 80:
            raise KnowledgeConflict("approval_actor_required")
        snapshot = self.get(version)
        base_snapshot = snapshot
        while not base_snapshot["published"] and base_snapshot["parent"] is not None:
            base_snapshot = self.get(base_snapshot["parent"])
        doc = snapshot["document"]
        if any(not item["resolved"] or not item["resolution"].strip() for item in doc["conflicts"]):
            raise KnowledgeConflict("unresolved_source_conflicts")
        if rollback and not snapshot["published"]:
            raise KnowledgeConflict("rollback_requires_published_version")
        refs = {f["id"] for f in doc["facts"]}
        if not set(approve_ids) <= refs or (rollback and approve_ids):
            raise KnowledgeConflict("approval_reference_invalid")
        changed = False
        for fact in doc["facts"]:
            if fact["id"] in approve_ids and fact["status"] != "approved":
                fact.update(
                    status="approved", approved_by=actor, reviewed_at=date.today().isoformat()
                )
                changed = True
        validated = KnowledgeDocument.model_validate(doc).model_dump(mode="json")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            active = c.execute("SELECT version,revision FROM active").fetchone()
            if active[1] != revision:
                raise KnowledgeConflict("knowledge_revision_conflict")
            if not rollback and base_snapshot["id"] != active[0]:
                raise KnowledgeConflict("draft_parent_is_no_longer_active")
            if changed:
                version = self._insert(c, validated, version, actor, "Aprovação explícita de fatos")
            c.execute(
                "UPDATE active SET version=?,revision=revision+1 WHERE singleton=1", (version,)
            )
            c.execute(
                "INSERT INTO publications(version,previous,actor,created_at,action) "
                "VALUES(?,?,?,?,?)",
                (version, active[0], actor, utcnow(), "rollback" if rollback else "publish"),
            )
        return self.get(version)

    def diff(self, version, *, against=None):
        snapshot = self.get(version)
        active = self.get(against)
        return "\n".join(
            difflib.unified_diff(
                json.dumps(active["document"], ensure_ascii=False, indent=2).splitlines(),
                json.dumps(snapshot["document"], ensure_ascii=False, indent=2).splitlines(),
                fromfile=f"base-v{active['id']}",
                tofile=f"comparada-v{version}",
                lineterm="",
            )
        )

    def setting(self, key, default=None):
        with self.connect() as c:
            r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return json.loads(r[0]) if r else default

    def set_setting(self, key, value):
        with self.connect() as c:
            c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, canonical(value)))

    def trace(self, scope, inbound_id, data):
        with self.connect() as c:
            c.execute(
                "INSERT OR REPLACE INTO reply_traces VALUES(?,?,?)",
                (scope, inbound_id, canonical(data)),
            )

    def feedback(self, scope, message_id, rating, ideal="", note="", *, evidence=None, scores=None):
        if rating not in {"good", "bad", "correction"}:
            raise ValueError("feedback_rating_invalid")
        if len(ideal) > 1600 or len(note) > 800:
            raise ValueError("feedback_too_large")
        scores = ReviewScores.model_validate(scores or {}).model_dump(exclude_none=True)
        with self.connect() as c:
            c.execute(
                "INSERT INTO feedback(scope,message_id,rating,ideal,note,created_at,"
                "evidence,scores) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (
                    scope,
                    message_id,
                    rating,
                    ideal,
                    note,
                    utcnow(),
                    canonical(evidence or {}),
                    canonical(scores),
                ),
            )

    def reviews(self, scope, *, corrections_only=False):
        with self.connect() as c:
            return [
                {
                    **dict(r),
                    "evidence": json.loads(r["evidence"]),
                    "scores": json.loads(r["scores"]),
                }
                for r in c.execute(
                    "SELECT id,message_id,rating,ideal,note,created_at,evidence,scores "
                    "FROM feedback "
                    "WHERE scope=? "
                    + ("AND ideal<>'' " if corrections_only else "")
                    + "ORDER BY id",
                    (scope,),
                )
            ]

    def regressions(self, scope):
        return self.reviews(scope, corrections_only=True)

    def purge_review_evidence(self, scope, *, before, apply=False):
        """Explicitly redact copied raw context; never a startup/worker side effect.

        Ideal answers and operator notes are retained and can contain personal
        data. This is deliberately not advertised as a complete privacy purge.
        """
        if not isinstance(before, datetime) or before.tzinfo is None:
            raise ValueError("timezone_aware_cutoff_required")
        cutoff = before.astimezone(UTC).isoformat()
        with self.connect() as c:
            if apply:
                c.execute("BEGIN IMMEDIATE")
            rows = c.execute(
                "SELECT id,evidence FROM feedback WHERE scope=? AND created_at<?",
                (scope, cutoff),
            ).fetchall()
            pending = []
            for row in rows:
                evidence = json.loads(row["evidence"])
                if not evidence or evidence.get("context_redacted"):
                    continue
                pending.append(
                    (
                        canonical(
                            {
                                **evidence,
                                "input": None,
                                "response": None,
                                "observed_history": [],
                                "context_redacted": True,
                                "context_redacted_at": utcnow(),
                            }
                        ),
                        row["id"],
                    )
                )
            if apply:
                c.executemany("UPDATE feedback SET evidence=? WHERE id=?", pending)
        return {"matched": len(pending), "redacted": len(pending) if apply else 0, "applied": apply}


def _published_terms(text):
    # Preserve short accented aliases without indexing every two-letter preposition.
    words = re.findall(r"\b[^\W\d_]{2}\b", unicodedata.normalize("NFC", text.casefold()))
    return _terms(text) | {word for word in words if not word.isascii()}


class SnapshotKnowledge(SalonKnowledgeRepository):
    def __init__(self, facts, *, link_prices=False):
        self._link_prices = link_prices
        self._approved_facts = tuple(
            sorted(
                (SalonKnowledgeFact.model_validate(f) for f in facts if f["status"] == "approved"),
                key=lambda f: f.id,
            )
        )

    def load(self):
        return self._approved_facts

    def select(self, query, *, max_tokens):
        # Put explicit service/topic evidence ahead of broad length/hair tags so
        # a price table cannot exhaust the budget before availability evidence.
        generic = {
            "quero",
            "preciso",
            "gostaria",
            "fazer",
            "cabelo",
            "longo",
            "curto",
            "medio",
            "extra",
            "saber",
            "valor",
            "quanto",
            "custa",
            "tem",
            "voces",
            "meu",
            "minha",
        }
        terms = _published_terms if self._link_prices else _terms
        if self._link_prices:
            # A price follow-up must not match the location tag in "onde fica".
            query = re.sub(r"\bquanto\s+(?:que\s+)?ficam?\b", "quanto", query, flags=re.I)
        frequency = Counter(term for f in self._approved_facts for term in terms(f.topic))
        current = terms(query.split("\n", 1)[0]) - generic
        current = {t for t in current if frequency[t]}
        core = current or {t for t in terms(query) - generic if frequency[t]}
        if core and self._link_prices:
            # An alias can exist only on the service. Require a unique service
            # match and a term shared exclusively with one approved price row.
            services = [
                f
                for f in self._approved_facts
                if f.category is SalonKnowledgeCategory.SERVICE and core & terms(f.topic)
            ]
            if len(services) == 1:
                pairs = {t for t in terms(services[0].topic) if frequency[t] == 2}
                links = [
                    pairs & terms(f.topic)
                    for f in self._approved_facts
                    if f.category is SalonKnowledgeCategory.PRICE and pairs & terms(f.topic)
                ]
                if len(links) == 1 and len(links[0]) >= 2:
                    core = core | links[0]
                    query += "\n" + " ".join(sorted(links[0]))
        candidates = [f for f in self._approved_facts if not core or terms(f.topic) & core]
        ranked = sorted(
            candidates,
            key=lambda f: (
                -sum(1 / frequency[t] for t in terms(f.topic) & (core or terms(query))),
                0 if f.category is SalonKnowledgeCategory.SERVICE else 1,
                f.id,
            ),
        )
        repository = SalonKnowledgeRepository.__new__(SalonKnowledgeRepository)
        # Policies still participate in reference closure, independent of ranking.
        repository._approved_facts = tuple(ranked) + tuple(
            f
            for f in self._approved_facts
            if f not in ranked and f.category is SalonKnowledgeCategory.POLICY
        )
        return repository._select_matching(query, max_tokens, terms)


class LiveKnowledge(SalonKnowledgeRepository):
    def __init__(self, versions):
        self.versions = versions

    def snapshot(self):
        return self.versions.get()

    def load(self):
        return SnapshotKnowledge(self.snapshot()["document"]["facts"]).load()

    def is_loaded(self):
        return True

    def select(self, query, *, max_tokens):
        return SnapshotKnowledge(self.snapshot()["document"]["facts"]).select(
            query, max_tokens=max_tokens
        )


def tally_proposals(payload, current, mapping=None):
    """Accept connector exports and webhook exports. Never promotes an answer."""
    data = payload.get("data", payload)
    if data.get("formId", "8NQPEk") != "8NQPEk":
        raise ValueError("unexpected_tally_form")
    labels = {q["id"]: q.get("label") or q["id"] for q in data.get("questions", [])}
    submissions = data.get("submissions")
    if submissions is None and isinstance(data.get("fields"), list):
        labels = {f["key"]: f.get("label") or f["key"] for f in data["fields"]}
        submissions = [
            {
                "id": data["submissionId"],
                "responses": [
                    {"questionId": f["key"], "answer": f.get("value")} for f in data["fields"]
                ],
            }
        ]
    if not isinstance(submissions, list) or len(submissions) > 100:
        raise ValueError("tally_export_invalid")
    proposals = []
    for submission in submissions:
        for response in submission.get("responses", []):
            q = response["questionId"]
            answer = response.get("answer")
            if answer in (None, "", []):
                continue
            text = "; ".join(str(x) for x in answer) if isinstance(answer, list) else str(answer)
            if len(text) > 12000:
                raise ValueError("tally_answer_too_large")
            label = labels.get(q, q)
            confirmation = bool(re.fullmatch(r"\s*(?:confirmo|sim isso mesmo)[.!\s]*", text, re.I))
            terms = set(re.findall(r"\w{4,}", label.casefold()))
            related = [f for f in current["facts"] if terms & set(f["topic"].casefold().split())]
            proposals.append(
                {
                    "id": f"tally-{submission['id']}-{q}",
                    "question": label,
                    "answer": text,
                    "source": (
                        f"https://tally.so/r/8NQPEk · resposta {submission['id']} · campo {q}"
                    ),
                    "kind": "confirmation" if confirmation else "proposal",
                    "status": "pending",
                    "related_fact_ids": [f["id"] for f in related],
                    "requires_review": True,
                    "candidate_services": (mapping or {})
                    .get("service_confirmations", {})
                    .get(label, [])
                    if confirmation
                    else [],
                    "submitted_at": submission.get("submittedAt"),
                    "conflicts": [
                        {"fact_id": f["id"], "previous": f["statement"]}
                        for f in related
                        if not confirmation
                        and re.search(r"\d", text)
                        and re.findall(r"\d+", text) != re.findall(r"\d+", f["statement"])
                    ],
                }
            )
    return proposals


def stage_tally_services(versions, proposals, *, actor="operador-local"):
    active = versions.get()
    doc = active["document"]
    existing = {f["id"] for f in doc["facts"]}
    for proposal in proposals:
        for service in proposal.get("candidate_services", []):
            if service["id"] in existing:
                continue
            doc["facts"].append(
                {
                    "id": service["id"],
                    "category": "service",
                    "topic": service["topic"],
                    "statement": "O RJ Studio oferece " + service["name"] + ".",
                    "fact_type": "operational_commercial",
                    "status": "pending",
                    "approved_by": None,
                    "source": proposal["source"]
                    + " · confirmação explícita da pergunta de serviços; proposta para revisão",
                    "reviewed_at": (proposal.get("submitted_at") or utcnow())[:10],
                    "validated_by": [],
                    "requires_human_consultation": False,
                    "mandatory_policy_ids": [],
                }
            )
            existing.add(service["id"])
    return versions.save(
        doc,
        base=active["id"],
        actor=actor,
        note="Disponibilidade proposta a partir das confirmações do Tally; aprovação pendente",
    )
