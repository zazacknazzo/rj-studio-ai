"""One editorial revision for personality and knowledge, apart from chat controls."""

from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal

from fastapi import HTTPException
from pydantic import Field, model_validator

from rj_studio_ai.knowledge_versions import ConversationExample, KnowledgeDocument, canonical
from rj_studio_ai.livia_local.state import Profile
from rj_studio_ai.salon_knowledge import _terms

from .catalog import Form, Service, unique


class Dialogue(ConversationExample):
    continuation: list[ConversationExample] = Field(
        default_factory=list, max_length=12, exclude_if=lambda turns: not turns
    )


class Voice(Form):
    response_mode: Literal["constrained", "llm"] = "llm"
    price_style: Literal["catalog", "conversational"] = "conversational"
    tone: Literal["acolhedor", "elegante", "direto", "adaptavel"] = "adaptavel"
    length: Literal["curta", "adaptavel", "detalhada"] = "adaptavel"
    emojis: Literal["nenhum", "poucos", "adaptavel"] = "nenhum"
    strategy: str = Field(default="", max_length=1800)
    expressions: str = Field(default="", max_length=600)
    examples: list[Dialogue] = Field(default_factory=list, max_length=12)


class Item(Form):
    category: Literal["price", "service", "hours", "policy", "other"]
    topic: str = Field(min_length=1, max_length=100, pattern=r"^[^\r\n]+$")
    statement: str = Field(min_length=1, max_length=500)


MAX_SERVICES = 300


class Document(Form):
    personality: Voice = Field(default_factory=Voice)
    items: list[Item] = Field(default_factory=list, max_length=100)

    # Absent in historical editions. An explicit empty catalogue is meaningful.
    services: list[Service] | None = Field(default=None, max_length=MAX_SERVICES)

    @model_validator(mode="after")
    def validate_topics(self):
        unique(self.services or [])
        seen = set()
        for i in self.items:
            key = (i.category, i.topic.casefold())
            if not _terms(i.topic) or key in seen:
                raise ValueError("Título repetido ou muito curto")
            seen.add(key)
        return self

    def compile(self, at):
        facts = []
        for item in self.items:
            # In catalogue editions these are review proposals only, even during
            # migration. Never feed unstructured duplicates into the runtime.
            if self.services is not None and item.category in {"price", "service"}:
                continue
            category = item.category
            ref = sha256(canonical(item.model_dump()).encode()).hexdigest()[:16]
            title = item.topic
            if category == "hours":
                title += " · horário horários abre abrem atendem"
            facts.append(
                dict(
                    id=f"pilot-{category}-{ref}",
                    category="identity" if category == "other" else category,
                    topic=title,
                    status="approved",
                    fact_type="operational_commercial",
                    statement=item.statement,
                    source="Publicação da empresa",
                    reviewed_at=at[:10],
                    approved_by="Operação",
                )
            )
        return KnowledgeDocument.model_validate(
            dict(
                personality=self.personality.model_dump(
                    exclude={"examples": {"__all__": {"continuation"}}}
                ),
                facts=facts,
            )
        )


class Change(Form):
    action: Literal["save", "publish", "restore", "preview"]
    revision: int = Field(ge=1)
    version: int | None = None
    document: Document | None = None


def migrate_studio(db):
    # Pure reception and appointment tests do not require the PostgreSQL driver.
    from .driver import migrate

    migrate(db)
    db.execute("""
        CREATE TABLE IF NOT EXISTS company_budget (
            singleton int PRIMARY KEY CHECK(singleton=1), revision bigint NOT NULL,
            brl int CHECK(brl BETWEEN 1 AND 50)
        );
        INSERT INTO company_budget VALUES(1,1,NULL) ON CONFLICT DO NOTHING;
        CREATE TABLE IF NOT EXISTS integration_plan (
            singleton int PRIMARY KEY CHECK(singleton=1), revision bigint NOT NULL,
            model int NOT NULL, whatsapp int NOT NULL, audio int NOT NULL
        );
        INSERT INTO integration_plan VALUES(1,1,0,0,0) ON CONFLICT DO NOTHING;
        CREATE TABLE IF NOT EXISTS publications (
            version bigint PRIMARY KEY, at text NOT NULL, document text NOT NULL,
            actor text NOT NULL
        );
        CREATE TABLE IF NOT EXISTS editorial (
            singleton int PRIMARY KEY CHECK(singleton=1), revision bigint NOT NULL,
            active bigint NOT NULL REFERENCES publications(version), draft text NOT NULL
        )
    """)


class Published(Profile):
    def __init__(self, store, name, create):
        self.store = store
        self.name = name
        with store._connect() as db:
            if create:
                empty = canonical(Document().model_dump())
                db.execute(
                    "INSERT INTO publications VALUES(1,?,?,'system')",
                    (datetime.now(UTC).isoformat(), empty),
                )
                db.execute("INSERT INTO editorial VALUES(1,1,1,?)", (empty,))
            state = self.read(db)
            self.apply(state)

    def apply(self, state):
        active = next(v for v in state["versions"] if v["version"] == state["active"])
        self.draft = Document.model_validate(state["draft"])
        self.edition = Document.model_validate(active["document"])
        self.document = self.edition.compile(active["at"])
        self.version = active["version"]
        self.revision = state["revision"]

    def snapshot(self):
        with self.store.journal.lock:
            document = self.document.model_dump(mode="json")
            # Old renderer flags are historical metadata, never a generation route.
            document["personality"].update(response_mode="llm", price_style="conversational")
            profile = dict(id=self.version, document=document, business=self.name)
            if self.edition.services is not None:
                offered = [s for s in self.edition.services if s.status == "active"]
                profile.update(
                    catalog=[s.model_dump(exclude={"guidance", "status"}) for s in offered],
                    guidance={s.id: s.guidance for s in offered if s.guidance},
                    dialogues=[e.model_dump() for e in self.edition.personality.examples],
                )
            return profile

    def read(self, db):
        rev, active, draft = db.execute("SELECT revision,active,draft FROM editorial").fetchone()
        versions = [
            dict(version=n, at=at, document=Document.model_validate_json(doc).model_dump())
            for n, at, doc in db.execute(
                "SELECT version,at,document FROM publications ORDER BY version"
            )
        ]
        return dict(
            revision=rev,
            active=active,
            draft=Document.model_validate_json(draft).model_dump(),
            versions=versions,
        )

    def change(self, actor, form):
        with self.store.journal.lock:
            with self.store._connect() as db:
                state = self.read(db)
                if form.revision != state["revision"]:
                    raise HTTPException(409)
                if form.action == "restore":
                    old = next((v for v in state["versions"] if v["version"] == form.version), None)
                    if old is None or form.document is not None:
                        raise HTTPException(422)
                    doc = Document.model_validate(old["document"])
                else:
                    if form.document is None or form.version is not None:
                        raise HTTPException(422)
                    doc = form.document
                at = datetime.now(UTC).isoformat()
                if (
                    form.action != "restore"
                    and state["draft"]["services"] is not None
                    and doc.services is None
                ):
                    # A client predating the catalogue must never erase it by omission.
                    raise HTTPException(409)
                compiled = doc.compile(at)
                if form.action == "preview":
                    intro = {
                        "direto": "Posso ajudar?",
                        "elegante": "Olá, como posso ajudar?",
                        "acolhedor": "Oi! Como posso te ajudar?",
                        "adaptavel": "Como posso ajudar?",
                    }
                    facts = compiled.facts
                    sample = facts[0].statement if facts else intro[doc.personality.tone]
                    return {"preview": "Exemplo ilustrativo · " + sample}
                text = canonical(doc.model_dump())
                active = state["active"]
                if form.action != "save":
                    active = state["versions"][-1]["version"] + 1
                    db.execute(
                        "INSERT INTO publications VALUES(?,?,?,?)", (active, at, text, actor)
                    )
                if (
                    db.execute(
                        "UPDATE editorial SET revision=revision+1,active=?,draft=? "
                        "WHERE revision=?",
                        (active, text, form.revision),
                    ).rowcount
                    != 1
                ):
                    raise HTTPException(409)
                result = self.read(db)
            self.apply(result)
            return result


class IntegrationSettings(Form):
    model: bool
    whatsapp: bool
    audio: bool
    revision: int = Field(ge=1)


def integrations(store, form=None):
    with store._connect() as db:
        if (
            form is not None
            and db.execute(
                "UPDATE integration_plan SET model=?,whatsapp=?,audio=?,revision=revision+1 "
                "WHERE revision=?",
                (form.model, form.whatsapp, form.audio, form.revision),
            ).rowcount
            != 1
        ):
            raise HTTPException(409)
        model, whatsapp, audio, revision = db.execute(
            "SELECT model,whatsapp,audio,revision FROM integration_plan"
        ).fetchone()
        return dict(
            model=bool(model), whatsapp=bool(whatsapp), audio=bool(audio), revision=revision
        )


class Budget(Form):
    revision: int = Field(ge=1)
    brl: int = Field(ge=1, le=50)


def budget(store, form=None):
    with store._connect() as db:
        if (
            form is not None
            and db.execute(
                "UPDATE company_budget SET brl=?,revision=revision+1 WHERE revision=?",
                (form.brl, form.revision),
            ).rowcount
            != 1
        ):
            raise HTTPException(409)
        brl, rev = db.execute("SELECT brl,revision FROM company_budget").fetchone()
        return dict(brl=brl, revision=rev)
