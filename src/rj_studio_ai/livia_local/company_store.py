"""One durable namespace per authenticated synthetic channel."""

import json
import os
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.automation_operations import apply_operation, automation_state
from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.knowledge_versions import KnowledgeDocument, canonical
from rj_studio_ai.persistence import PersistenceUnavailable
from rj_studio_ai.providers.base import OutboundOutcomeUnknown, ProviderAcceptance

from .pipeline import ResponsesDouble
from .state import LocalStore, Profile

# Deliberately impossible phone prefix. The client only selects an opaque conversation.
CONTACTS = tuple(f"+00000000{i:03d}" for i in range(1, 13))


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    tone: str
    closing: int = Field(ge=10, le=22)
    limit: int = Field(ge=1, le=10000)
    summary: bool = False


class CompanyProfile(Profile):
    def __init__(self, key, settings):
        super().__init__()
        self.name = "ambiente Empresa " + key
        data = self.document.model_dump(mode="json")
        data["personality"]["tone"] = settings.tone
        data["facts"][0]["statement"] = (
            f"Atendemos de segunda a sexta, das 9h às {settings.closing}h."
        )
        self.document = KnowledgeDocument.model_validate(data)
        self.version = int(sha256(canonical(data).encode()).hexdigest()[:12], 16)

    def snapshot(self):
        return dict(super().snapshot(), id=self.version)


class CompanyStore(LocalStore):
    marker = b"LVS3"
    permit = None

    def __init__(self, folder, key, channel, settings):
        self.channel = channel
        self.operator = f"{key}-operator"
        self.settings = settings
        path = folder / "synthetic.sqlite"
        fresh = not path.exists()
        self.witness = folder.parent / f"witness-{key}"
        self.nonce = None
        if fresh and self.witness.exists():
            raise PersistenceUnavailable("Banco ausente")
        if not fresh:
            with closing(sqlite3.connect(path)) as db:
                self.nonce = self.read_witness()
                self.verify(db)
        super().__init__(folder)
        self.profile = CompanyProfile(key, settings)
        with self._connect() as db:
            if fresh:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "CREATE TABLE local_company(channel TEXT PRIMARY KEY, paused INTEGER, "
                    "revision INTEGER, used INTEGER, nonce TEXT NOT NULL)"
                )
                db.execute("INSERT INTO local_company VALUES (?,0,0,0,'')", (channel,))
                db.execute("CREATE TABLE local_pauses(chat TEXT PRIMARY KEY, revision INTEGER)")
                self.advance(db)
            self.paused, self.revision, self.used = db.execute(
                "SELECT paused,revision,used FROM local_company"
            ).fetchone()

        if self.used >= settings.limit:
            with self._connect() as db:
                self.suppress_waiting(db)

    @staticmethod
    def suppress_waiting(db):
        # Never revive unstarted turns on a later increase of the local limit.
        db.execute(
            "UPDATE message_processing SET state='suppressed',updated_at=? "
            "WHERE state='retryable' AND attempt_count=0",
            (datetime.now(UTC).isoformat(),),
        )

    def read_witness(self):
        try:
            value = self.witness.read_text()
        except (OSError, UnicodeError):
            raise PersistenceUnavailable("Sem testemunha local") from None
        if len(value) != 32:
            raise PersistenceUnavailable("Testemunha inválida")
        return value

    def verify(self, db):
        if self.read_witness() != self.nonce or db.execute(
            "SELECT channel,nonce FROM local_company"
        ).fetchall() != [(self.channel, self.nonce)]:
            raise PersistenceUnavailable("Restauração ou escopo inconsistente")

    def advance(self, db):
        # Write ahead of commit. A crash in this gap quarantines this store.
        nonce = uuid4().hex
        db.execute("UPDATE local_company SET nonce=?", (nonce,))
        with tempfile.NamedTemporaryFile(dir=self.witness.parent, delete=False) as temp:
            temp.write(nonce.encode())
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, self.witness)
        parent = os.open(self.witness.parent, os.O_RDONLY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
        self.nonce = nonce

    @contextmanager
    def _connect(self, timeout_seconds=None):
        with self.journal.lock, super()._connect(timeout_seconds) as db:
            guarded = self.nonce is not None
            if guarded:
                self.verify(db)
            yield db
            if guarded and db.in_transaction and db.total_changes:
                self.verify(db)
                try:
                    self.advance(db)
                except OSError:
                    raise PersistenceUnavailable("Falha de escrita local") from None

    def delivery_enabled(self):
        return super().available() and not self.paused

    def available(self):
        return self.delivery_enabled() and self.used < self.settings.limit

    def reserve(self):
        with self.journal.lock:
            if not self.available():
                raise httpx.ConnectError("Geração bloqueada")
            with self._connect() as db:
                if (
                    db.execute(
                        "UPDATE local_company SET used=used+1 WHERE used=? AND used<? AND paused=0",
                        (self.used, self.settings.limit),
                    ).rowcount
                    != 1
                ):
                    raise httpx.ConnectError("Limite local")
                if self.used + 1 == self.settings.limit:
                    self.suppress_waiting(db)
            self.used += 1

    def admission(self):
        with self._connect() as db:
            rows = db.execute(
                "SELECT opaque_id, COALESCE(revision,0) FROM conversation_operation_ids "
                "LEFT JOIN conversation_automation_controls "
                "USING(conversation_id) ORDER BY opaque_id"
            ).fetchall()
            return sha256(
                canonical([self.channel, self.revision, rows, self.available()]).encode()
            ).hexdigest()

    def _contact_number(self, address):
        return CONTACTS.index(address) + 1 if address in CONTACTS else None

    def _can_start(self, count):
        return count < len(CONTACTS)

    def _new_contact(self, known):
        return next((address for address in CONTACTS if address not in known), None)

    def customer(self, opaque):
        with self._connect() as db:
            if opaque is None:
                known = {r[0] for r in db.execute("SELECT customer_address FROM conversations")}
                if address := self._new_contact(known):
                    return address
            else:
                row = db.execute(
                    "SELECT customer_address FROM conversations c "
                    "JOIN conversation_operation_ids ids ON c.id=ids.conversation_id "
                    "WHERE opaque_id=?",
                    (opaque,),
                ).fetchone()
                if row and self._contact_number(row[0]):
                    return row[0]
        raise ValueError("Conversa inválida")

    def _chat(self, db, number, opaque, ready):
        result = super()._chat(db, number, opaque, ready)
        address = db.execute(
            "SELECT customer_address FROM conversations WHERE id=?", (number,)
        ).fetchone()[0]
        result["name"] = "Cliente " + str(self._contact_number(address))
        result["review"] = sha256(
            canonical([self.channel, opaque, self.revision, result["review"]]).encode()
        ).hexdigest()
        return result

    def view(self):
        with self.journal.lock:
            result = super().view()
            if self.running and self.used >= self.settings.limit and not self.paused:
                result["status"] = "Limite de geração atingido"
            connections = result["reviews"]["conexoes"]
            connections[1][1] = result["status"]
            connections.append(
                ["Gerações utilizadas", f"{self.used} de {self.settings.limit} tentativas"]
            )
            result.update(canStart=self._can_start(len(result["chats"])), paused=bool(self.paused))
            return result

    def pause(self, paused, admission):
        with self.journal.lock:
            if paused == self.paused or admission != self.admission():
                raise ValueError("Revisão antiga")
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                now = datetime.now(UTC).isoformat()
                if paused:
                    rows = db.execute(
                        "SELECT opaque_id,NULL FROM conversation_operation_ids"
                    ).fetchall()
                else:
                    rows = db.execute("SELECT chat,revision FROM local_pauses").fetchall()
                for opaque, revision in rows:
                    state = automation_state(db, opaque)
                    if paused and state["paused"]:
                        continue
                    if not paused and (
                        state["revision"] != revision
                        or state["handoff_active"]
                        or state["unresolved_delivery"]
                        or state["in_flight_possible"]
                    ):
                        continue
                    result = apply_operation(
                        db,
                        opaque,
                        "pause" if paused else "resume",
                        uuid4().hex,
                        state["revision"],
                        self.operator,
                        now,
                    )
                    if paused:
                        db.execute(
                            "INSERT INTO local_pauses VALUES (?,?)", (opaque, result["revision"])
                        )
                if not paused:
                    db.execute("DELETE FROM local_pauses")
                db.execute("UPDATE local_company SET paused=?,revision=revision+1", (paused,))
            self.paused = paused
            self.revision += 1

    def authorize_delivery_submission(self, **kwargs):
        with self.journal.lock:
            self.permit = None
            row = self.get_delivery(kwargs["delivery_id"])
            message = kwargs.get("message")
            if (
                not self.delivery_enabled()
                or not row
                or row.provider != self.batching_provider
                or row.provider_channel_id != self.channel
                or not self._contact_number(row.recipient_address)
                or message
                != OutboundMessage(
                    self.channel, row.recipient_address, row.body, submission_key=row.submission_key
                )
            ):
                return False
            if not super().authorize_delivery_submission(**kwargs):
                return False
            self.permit = (message, self.nonce)
            return True


class MeteredModel(ResponsesDouble):
    def __init__(self, store):
        self.store = store

    def exchange(self, request):
        self.store.reserve()
        return super().exchange(request)


class CompanyCapture:
    def __init__(self, store):
        self.store = store

    def send(self, message, *, timeout_seconds):
        with self.store.journal.lock:
            permit, self.store.permit = self.store.permit, None
            if (
                permit is None
                or permit[0] is not message
                or permit[1] != self.store.nonce
                or not self.store.delivery_enabled()
            ):
                raise OutboundOutcomeUnknown()
            try:
                with self.store._connect():
                    pass
            except (PersistenceUnavailable, sqlite3.Error):
                raise OutboundOutcomeUnknown() from None
            receipt = f"capture-{self.store.channel}-{uuid4().hex}"
            if len(permit) == 3 and permit[2] is not None:
                self.store._capture_receipts[permit[2]] = receipt
            return ProviderAcceptance(receipt)


def configuration():
    return json.loads(Path(__file__).with_name("companies.json").read_text())
