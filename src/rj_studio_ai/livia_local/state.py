"""Read model shared by the six screens, under the local writer lock."""

import sqlite3
import time
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from threading import RLock
from types import SimpleNamespace

from rj_studio_ai.automation_operations import automation_state
from rj_studio_ai.knowledge_versions import KnowledgeDocument, canonical
from rj_studio_ai.operational_intelligence import MessageBatchingMixin
from rj_studio_ai.persistence import SqliteConversationStore

REASONS = {
    "explicit_human_request": "Pediu atendimento humano",
    "relevant_complaint": "Reclamação",
    "payment_problem": "Problema com pagamento",
    "generation_unavailable": "Falha ao gerar resposta",
    "unavailable_knowledge": "Informação sem confirmação",
    "unsupported_critical_claim": "Informação sem confirmação",
    "legal_threat": "Revisão jurídica necessária",
}


class Profile:
    name = "ambiente de teste"

    def __init__(self):
        self.document = KnowledgeDocument.model_validate_json(
            Path(__file__).with_name("profile.json").read_bytes()
        )

    def snapshot(self):
        return {"id": 1, "document": self.document.model_dump(mode="json")}

    def reviews(self, status):
        tone = self.document.personality
        return {
            "conhecimento": [
                [f.topic, f.statement] for f in self.document.facts if f.status == "approved"
            ]
            or [["Conhecimento", "Sem fatos aprovados."]],
            "personalidade": [
                ["Tom de voz", tone.tone.capitalize()],
                ["Identificação", "Lívia, atendente virtual do " + self.name + "."],
                ["Como responder", tone.strategy or "Sem orientação adicional."],
                ["Extensão", tone.length.capitalize()],
                ["Emojis", tone.emojis.capitalize()],
                [
                    "Exemplos",
                    "Sem exemplos cadastrados."
                    if not tone.examples
                    else " ".join(e.response for e in tone.examples),
                ],
            ],
            "conexoes": [
                ["WhatsApp", "Canal real indisponível. Nenhuma conta vinculada."],
                ["Simulação local", status],
                ["Modelo simulado", "OpenAI Responses · determinístico e sem acesso externo."],
            ],
        }


def millis(iso):
    return int(datetime.fromisoformat(iso).timestamp() * 1000)


class LocalStore(MessageBatchingMixin, SqliteConversationStore):
    marker = b"LVS2"
    channel = "local-only"
    operator = "local-operator"
    batching_provider = "synthetic"

    def __init__(self, directory):
        path = directory / "synthetic.sqlite"
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Refuse unrelated databases before Alembic or recovery touches them.
        if path.exists():
            with path.open("rb") as stream:
                if stream.read(72)[68:] != self.marker:
                    raise ValueError("Banco sem identidade local")
        else:
            path.touch(mode=0o600, exist_ok=False)
            with closing(sqlite3.connect(path)) as db:
                db.execute(f"PRAGMA application_id={int.from_bytes(self.marker, 'big')}")
        super().__init__(path)
        self.journal = SimpleNamespace(lock=RLock())
        self.profile = Profile()
        self.pause_file = directory / "PAUSA"
        self.running = False
        self.initialize()
        with self._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS local_resolutions "
                "(operation TEXT PRIMARY KEY, episode TEXT NOT NULL)"
            )

    def list_pending_generations(self, **kwargs):
        with self.journal.lock:
            return super().list_pending_generations(**kwargs)

    def admission(self):
        with self._connect() as db:
            row = db.execute(
                "SELECT opaque_id, COALESCE(revision,0) "
                "FROM conversation_operation_ids LEFT JOIN conversation_automation_controls "
                "USING(conversation_id)"
            ).fetchone()
            return sha256(canonical([row, self.available()]).encode()).hexdigest()

    def customer(self, opaque):
        return "test-customer"

    def has_work(self):
        with self._connect() as db:
            return (
                db.execute(
                    "SELECT 1 FROM message_processing WHERE state IN ('processing','retryable') "
                    "UNION ALL SELECT 1 FROM outbound_deliveries "
                    "WHERE state IN ('pending','sending','retryable') LIMIT 1"
                ).fetchone()
                is not None
            )

    def delivery_enabled(self):
        return self.available()

    def available(self):
        return self.running and not self.pause_file.exists()

    def reviewed_chat(self, opaque):
        with self.journal.lock, self._connect() as db:
            row = db.execute(
                "SELECT conversation_id FROM conversation_operation_ids WHERE opaque_id=?",
                (opaque,),
            ).fetchone()
            return self._chat(db, row[0], opaque, self.available()) if row else None

    def view(self):
        with self.journal.lock, self._connect() as db:
            ready = self.available()
            status = (
                "Simulação ativa"
                if ready
                else "Simulação pausada"
                if self.running
                else "Executor indisponível"
            )
            chats = [
                self._chat(db, number, opaque, ready)
                for number, opaque in db.execute(
                    "SELECT conversation_id,opaque_id FROM conversation_operation_ids"
                )
            ]
            active = sum(c["control"] == "auto" for c in chats)
            counts = dict(
                active=active, paused=len(chats) - active, pending=sum(c["pending"] for c in chats)
            )
            return dict(
                observedAt=time.time_ns() // 1000000,
                admission=self.admission(),
                chats=chats,
                counts=counts,
                ready=ready,
                status=status,
                reviews=self.profile.reviews(status),
            )

    def _chat(self, db, number, opaque, ready):
        control = automation_state(db, opaque)
        paused = control["paused"]
        blocked = control["unresolved_delivery"] or control["in_flight_possible"]
        pending = control["handoff_active"]
        issue = None
        row = db.execute(
            "SELECT reason_code,activated_at,h.owner_token FROM conversation_handoffs h "
            "LEFT JOIN conversation_automation_controls c USING(conversation_id) "
            "WHERE conversation_id=? AND (h.active=1 OR c.resumed_at IS NULL "
            "OR h.released_at>c.resumed_at)",
            (number,),
        ).fetchone()
        if row and (paused or pending):
            issue = dict(
                reason=REASONS.get(row[0], "Revisão pela equipe · " + row[0]),
                since=millis(row[1]),
                resolved=not pending,
                next="Confira o histórico antes de resolver.",
            )
        history = db.execute(
            """
            SELECT m.created_at, CASE m.direction WHEN 'inbound' THEN 'Cliente'
                ELSE 'Lívia' END, m.body, m.provider_message_id
            FROM messages m LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id
            WHERE m.conversation_id=? AND (m.direction='inbound' OR d.state='accepted')
            UNION ALL SELECT received_at,'Você',body,provider_message_id
            FROM human_message_context WHERE conversation_id=? ORDER BY 1
        """,
            (number, number),
        ).fetchall()
        if segments := getattr(self, "accepted_segments", None):
            history.extend(
                (at, "Lívia", body, receipt)
                for at, body, receipt, _ in segments(db, number)
            )
            history.sort(key=lambda entry: entry[0])
        messages = [
            dict(at=millis(at), author=author, text=text) for at, author, text, _ in history
        ]
        revision = sha256(canonical([control, history, ready, row]).encode()).hexdigest()
        action = "take" if not paused else "resolve" if pending else "release"
        if paused and (blocked or (not pending and not ready)):
            action = None
        return dict(
            id=opaque,
            name="Cliente de teste",
            messages=messages,
            processing=bool(
                db.execute(
                    "SELECT 1 FROM messages m JOIN message_processing p "
                    "ON p.inbound_message_id=m.id "
                    "WHERE m.conversation_id=? AND p.state IN ('retryable','processing') LIMIT 1",
                    (number,),
                ).fetchone()
            )
            and ready
            and not blocked,
            issue=issue,
            pending=pending,
            action=action,
            review=revision,
            manual=paused and not blocked,
            control="human"
            if paused
            else "waiting"
            if pending
            else "blocked"
            if blocked or not ready
            else "auto",
        )
