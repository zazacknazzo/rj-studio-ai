"""Offline-only adapter for the #31 acceptance suite. No gateway or outbound worker."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from threading import RLock
from types import SimpleNamespace
from uuid import uuid4

from rj_studio_ai.livia_pg.cluster import provision_db
from rj_studio_ai.livia_pg.driver import Transaction, open_store_session
from rj_studio_ai.livia_pg.ycloud import SealedChannel, migrate_channel, seal_query

SENDER = "test-sender"
ADDRESSES = tuple(f"test-{n:04}" for n in range(101, 136)) + ("other-0102",)


def seed(db, company):
    now = datetime.now(UTC)
    texts = [
        "E se fosse sábado de manhã, daria certo?",
        "Consigo falar com alguém da equipe?",
        "Obrigada por me avisar!",
        "Não recebi o retorno. Vocês podem verificar?",
        "Tem atendimento depois das 18h?",
        "Vocês têm a opção sem perfume?",
        "Ainda não ficou como eu esperava.",
        "Pode me ajudar a escolher?",
    ]
    reasons = [
        "appointment_change_requested",
        "explicit_human_request",
        None,
        "generation_unavailable",
        None,
        "unavailable_knowledge",
        "relevant_complaint",
        "unmapped",
    ]
    for i, address in enumerate((*ADDRESSES, "excluded-0000")):
        at = (now - timedelta(minutes=i * 4 + 2)).isoformat()
        cid = db.execute(
            "INSERT INTO conversations(provider,customer_address,created_at,updated_at) "
            "VALUES('ycloud',?,?,?) RETURNING id",
            (address, at, at),
        ).fetchone()[0]

        def incoming(text, when, contact=cid):
            return db.execute(
                "INSERT INTO messages(conversation_id,provider,provider_message_id,direction,"
                "body,created_at,recipient_address) VALUES (?,'ycloud',?,'inbound',?,?,?) "
                "RETURNING id",
                (contact, uuid4().hex, text, when, SENDER),
            ).fetchone()[0]

        if not i:
            for n in range(115):
                incoming(
                    f"{company} · Referência {n + 1} para revisão.",
                    (now - timedelta(days=3, minutes=115 - n // 3)).isoformat(),
                )
            first = incoming(
                "Oi! Queria mudar o dia da minha visita.", (now - timedelta(minutes=12)).isoformat()
            )
            when = (now - timedelta(minutes=11)).isoformat()
            out = db.execute(
                "INSERT INTO messages(conversation_id,provider,direction,body,"
                "created_at,in_reply_to_message_id) VALUES (?,'ycloud','outbound',?,?,?) "
                "RETURNING id",
                (cid, "Oi! Qual dia seria melhor pra você?", when, first),
            ).fetchone()[0]
            db.execute(
                "INSERT INTO outbound_deliveries(outbound_message_id,provider,"
                "provider_channel_id,recipient_address,state,created_at,updated_at,accepted_at,"
                "provider_message_id) VALUES (?,'ycloud',?,?,'delivered',?,?,?,?)",
                (out, SENDER, address, when, when, when, uuid4().hex),
            )
            when = (now - timedelta(minutes=9)).isoformat()
            db.execute(
                "INSERT INTO human_message_context(conversation_id,provider,"
                "provider_message_id,channel_id,body,occurred_at,received_at) "
                "VALUES (?,'ycloud',?,?,?,?,?)",
                (
                    cid,
                    uuid4().hex,
                    SENDER,
                    "A equipe também está por aqui se precisar.",
                    when,
                    when,
                ),
            )
            incoming("Pensei em sexta, mas tenho aula à tarde.", when)
        incoming(texts[i] if i < len(texts) else f"{company} · Consulta de teste {i}.", at)
        if i < len(reasons) and reasons[i]:
            db.execute(
                "INSERT INTO conversation_handoffs VALUES (?,1,?,?,?,NULL)",
                (cid, uuid4().hex, reasons[i], at),
            )
        if i == 2:
            db.execute(
                "INSERT INTO conversation_automation_controls VALUES (?,?,1,1,?,NULL)",
                (cid, SENDER, at),
            )


def migrate_fixture(db):
    migrate_channel(db)
    db.execute("""CREATE TABLE IF NOT EXISTS lab_receipts (
        operation text PRIMARY KEY, actor text NOT NULL, request_digest text NOT NULL,
        applied boolean NOT NULL, recorded_at timestamptz DEFAULT now())""")
    db.execute("""CREATE TABLE IF NOT EXISTS lab_review (
        conversation text PRIMARY KEY, review_key text NOT NULL)""")


class FixtureChannel:
    def __init__(self, root, company):
        self.settings = SimpleNamespace(
            ycloud_participants=ADDRESSES, ycloud_phone=SENDER, ycloud_operation_mode="continuous"
        )
        self.pg = SimpleNamespace(get=lambda: dict(id=1))
        self.journal = SimpleNamespace(
            lock=RLock(),
            refresh=lambda: None,
            control_revision=1,
            monthly_budget_status=lambda: None,
            permits_generation=lambda p: True,
        )
        self.db = open_store_session(provision_db(root, company, migrate_fixture), ycloud=True)
        self.tx = None
        self._query = seal_query(self.db)
        with self._connect() as db:
            if not db.execute("SELECT 1 FROM conversations").fetchone():
                seed(db, company)
        self.state = SimpleNamespace(store=self)

    def active(self):
        return True

    @contextmanager
    def _connect(self):
        with self.journal.lock:
            if self.tx is not None:
                yield self.tx
                return
            with self.db.transaction():
                self.db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self.journal.db_digest, _ = SealedChannel._seal(self)
                self.tx = Transaction(self.db)
                try:
                    yield self.tx
                finally:
                    self.tx = None

    def incoming(self, index, body):
        with self._connect() as db:
            db.execute(
                "INSERT INTO messages(conversation_id,provider,provider_message_id,"
                "direction,body,created_at,recipient_address) SELECT id,'ycloud',?,"
                "'inbound',?,?,? FROM conversations WHERE customer_address=?",
                (uuid4().hex, body, datetime.now(UTC).isoformat(), SENDER, ADDRESSES[index]),
            )


def login(client, email, password):
    response = client.post("/api/login", json=dict(email=email, password=password))
    client.headers["Authorization"] = "Bearer " + response.json()["token"]


def setup(client, root, password):
    login(client, *(root / "admin.txt").read_text().splitlines())
    if not client.get("/api/admin").json()["companies"]:
        for name in ("Aurora", "Norte"):
            assert (
                client.post(
                    "/api/admin/company", json=dict(name=name, paused=True, limit=10, summary=False)
                ).status_code
                == 200
            )
        for c in client.get("/api/admin").json()["companies"]:
            for role in ("operator", "reader", "bia"):
                email = role + "@" + c["name"].lower() + ".test"
                assert (
                    client.post(
                        "/api/admin/user",
                        json=dict(
                            email=email,
                            company=c["key"],
                            role="operator" if role == "bia" else role,
                            active=True,
                            password=password,
                        ),
                    ).status_code
                    == 200
                )


@contextmanager
def attach(app, folder):
    channels = {}
    try:
        for pump in app.state.pumps.values():
            name = pump.store.profile.name
            channel = channels[name] = FixtureChannel(folder, name)
            channel.pg.gate = SimpleNamespace(store=pump.store)
            channel.pg.profile = pump.store.profile
            pump.store.external_channel = channel
        yield channels
    finally:
        for pump in app.state.pumps.values():
            pump.store.external_channel = None
        for channel in channels.values():
            channel.db.close()
