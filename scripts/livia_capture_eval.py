"""Measure local time to accepted synthetic captures, with actual PG and wall-clock waits.

Run from a disposable worktree only. Select src AND tests of the same revision
on PYTHONPATH. Both versions use the same short, fixed cadence and mock provider.
"""

import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import httpx
from psycopg import sql
from replay_livia30 import CASES, CATALOG, turn
from test_openai_runtime import response_data

from rj_studio_ai.livia_local.company_store import CompanyCapture, Settings
from rj_studio_ai.livia_local.pipeline import Command, Pump, ResponsesDouble, receive
from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.livia_pg.store import PgStore
from rj_studio_ai.livia_pg.studio import Change, Document, Published, Voice, migrate_studio
from rj_studio_ai.persistence import DeliveryState


class Native(Published):
    def snapshot(self):
        return super().snapshot(allow_native=True)


class Replay(ResponsesDouble):
    def __init__(self, store):
        self.store = store

    def exchange(self, request):
        self.store.reserve()
        return httpx.Response(200, json=response_data(self.payload))


def run(store, candidate):
    model = Replay(store)
    if candidate:
        from rj_studio_ai.livia_pg.laboratory import Pilot, lab_pump

        pump = lab_pump(
            store,
            "Empresa de teste",
            create=True,
            policy=Pilot(True, 3),
            propose=lambda request: model.payload,
        )
    else:
        store.profile = Native(store, "Empresa de teste", True)
        pump = Pump(store, model=model, sender=CompanyCapture(store))
    doc = Document(
        personality=Voice(response_mode="llm", price_style="conversational"), items=list(CATALOG)
    )
    for version in range(1, 5):
        store.profile.change("lab", Change(action="publish", revision=version, document=doc))
    store.running = True
    rows = []
    for case in CASES:
        name, prior, burst = case[:3]
        _, model.payload, _, expected, *_ = turn(case)
        chat = None

        def add(text, chat):
            cmd = Command(operation=uuid4().hex, action="customer", id=chat, text=text)
            receive(store, cmd, datetime.now(UTC))
            with store._connect() as db:
                return db.execute(
                    "SELECT m.id,c.opaque_id FROM messages m JOIN conversation_operation_ids c "
                    "USING(conversation_id) WHERE m.provider_message_id=?",
                    (cmd.operation,),
                ).fetchone()

        # Seed only the approved synthetic history, outside the measured interval.
        for i in range(0, len(prior), 2):
            ident, chat = add(prior[i], chat)
            message = store.load_recoverable_inbound_message(inbound_message_id=ident)
            claim = store.claim_generation(message)
            assert store.complete_generation(
                inbound_message_id=ident,
                owner_token=claim.owner_token,
                reply_body=prior[i + 1],
                delivery_state=DeliveryState.PENDING,
            )
            assert pump.delivery.run_once().state == "accepted"
        before = store.used
        for i, body in enumerate(burst):
            if i:
                sleep(0.4)
                assert pump.processing.run_once() is None
            start = monotonic()
            ident, chat = add(body, chat)
        times = []
        while monotonic() - start < 12:
            pump.processing.run_once()
            if record := pump.delivery.run_once():
                assert record.state == "accepted"
                times.append(round(monotonic() - start, 3))
            if candidate and store.capture_next_segment() == "accepted":
                times.append(round(monotonic() - start, 3))
            if not store.has_work():
                break
            sleep(0.25)
        visible = [
            m["text"] for m in store.reviewed_chat(chat)["messages"] if m["author"] == "Lívia"
        ]
        assert visible[len(prior) // 2 :] == expected, (name, visible, expected)
        assert len(times) == len(expected) and store.used - before == 1
        rows.append(dict(case=name, accepted_s=times, calls=store.used - before))
    return rows


def main():
    if os.getenv("LIVIA_PG_TEST") != "1":
        raise SystemExit("Requires isolated LIVIA_PG_TEST=1")
    cluster.LOCAL.update(host="127.0.0.1", port=59330)
    cluster.ROOT = Path.cwd() / ".local"
    candidate = hasattr(PgStore, "capture_next_segment")
    migrate = migrate_studio
    if candidate:
        from rj_studio_ai.livia_pg.laboratory import migrate_lab

        migrate = migrate_lab
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        dsn = cluster.provision_db(root, "bench", migrate)
        store = PgStore(
            dsn,
            root / "bench",
            "bench",
            "simulation-bench",
            Settings(tone="adaptavel", closing=18, limit=100),
        )
        try:
            print(
                json.dumps(
                    dict(candidate=candidate, rows=run(store, candidate)),
                    ensure_ascii=False,
                    indent=2,
                )
            )
        finally:
            store.close()
            name = sql.Identifier(cluster.credentials(root, "bench")[0])
            with cluster.owner() as db:
                db.execute(sql.SQL("DROP DATABASE {}").format(name))
                db.execute(sql.SQL("DROP ROLE {}").format(name))


if __name__ == "__main__":
    main()
