"""The same async Responses adapter, owned completion, visible history and capture."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx

from rj_studio_ai.livia_local.pipeline import Command, Pump, ResponsesDouble, receive
from rj_studio_ai.livia_local.state import LocalStore, Profile


class NativeProfile(Profile):
    def snapshot(self):
        snapshot = super().snapshot()
        snapshot["business"] = self.name
        snapshot["document"]["personality"]["response_mode"] = "llm"
        return snapshot


class ClosingDouble(ResponsesDouble):
    calls = 0

    def exchange(self, request):
        self.calls += 1
        data = json.loads(request.content)
        assert "commercial" in data["text"]["format"]["schema"]["properties"]
        response = (
            super()
            .exchange(
                httpx.Request("POST", "https://offline.invalid", json=dict(data, instructions=""))
            )
            .json()
        )
        response["output"][0]["content"][0]["text"] = json.dumps(
            dict(
                intents=["other"],
                uncertainty="low",
                handoff=False,
                handoff_reason=None,
                next_action="answer_only",
                reply_text="Claro, fique à vontade.",
                segments=[],
                commercial=dict(
                    subject=None,
                    objective="end",
                    references=[],
                    missing=[],
                    objection=None,
                    next_step=None,
                ),
            )
        )
        return httpx.Response(200, json=response)


def test_owned_reaction_is_terminal_without_delivery(tmp_path):
    store = LocalStore(tmp_path / "capture")
    assert store.commercial is False
    store.profile = NativeProfile()
    store.commercial = store.running = True
    pump = Pump(store, model=ClosingDouble())
    for i, body in enumerate(("Vou pensar", "👍")):
        now = datetime.now(UTC)
        command = Command(operation=uuid4().hex, action="customer", text=body)
        receive(store, command, now)
        pending = store.list_pending_generations(now=now + timedelta(seconds=10))
        assert len(pending) == 1
        message = store.load_recoverable_inbound_message(
            inbound_message_id=pending[0].inbound_message_id
        )
        claim = store.claim_generation(message)
        assert not store.finish_reaction(claim.inbound_message_id, "wrong", 1)
        reply = pump.processing.responder.process_persisted(message, preclaimed=claim)
        if i == 0:
            assert reply.body == "Claro, fique à vontade."
            assert pump.delivery.run_once().state == "accepted"
        else:
            assert reply is None
            assert pump.delivery.run_once() is None
            assert pump.processing.responder.process_persisted(message) is None
    assert pump.model.calls == 2
    with store._connect() as db:
        assert db.execute("SELECT COUNT(*) FROM outbound_deliveries").fetchone()[0] == 1
        assert [r[0] for r in db.execute("SELECT body FROM messages ORDER BY id")] == [
            "Vou pensar",
            "Claro, fique à vontade.",
            "👍",
        ]
