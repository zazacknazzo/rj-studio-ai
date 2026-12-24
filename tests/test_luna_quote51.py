"""Cotações no canal YCloud simulado. PostgreSQL isolado, Worker local, nenhum serviço externo."""

import json
import os
from uuid import uuid4

import httpx
import pytest

pytest.importorskip("psycopg")
from test_luna_desk49 import api
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as base

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.livia_pg.studio import Change, Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="local PG and workerd only",
)


def configure(lab, body="O corte custa R$ 90."):
    profile = lab.state.store.pg.profile
    service = dict(
        id="corte",
        name="Corte",
        availability="available",
        status="active",
        duration="fixed",
        minutes=30,
        price=dict(kind="fixed", cents=9000),
    )
    profile.change(
        "synthetic",
        Change(action="publish", revision=profile.revision, document=Document(services=[service])),
    )
    calls = []

    def exchange(request):
        wire = json.loads(request.content)
        calls.append(wire)
        schema = wire.get("text", {}).get("format", {}).get("name")
        if schema == "factual_audit":
            data = json.loads(wire["input"][0]["content"])
            evidence = data["evidence"]
            refs = ["service:corte"]
            if "agenda_proof" in evidence["sources"]:
                refs.append("agenda_proof")
            if "price_proof" in evidence["sources"]:
                refs.append("price_proof")
            result = json.dumps(
                dict(
                    company=evidence["company"],
                    version=evidence["version"],
                    approved=True,
                    claims=[
                        dict(
                            category="preço",
                            excerpt=body,
                            references=refs,
                            status="supported",
                            reason="Preço sintético",
                        )
                    ],
                )
            )
        elif schema:
            envelope = dict(message=body)
            fields = wire["text"]["format"]["schema"]["properties"]
            if "events" in fields:
                envelope["events"] = [
                    dict(
                        kind="query",
                        service="corte",
                        subject="self",
                        quote=wire["input"][-1]["content"],
                        when=None,
                        condition=None,
                    )
                ]
            if "calculo" in fields:
                envelope.update(valores="total", calculo=[["corte"]], pedido=None)
            result = json.dumps(envelope)
        else:
            result = body
        data = Simulator.response(result).json()
        data["usage"].update(input_tokens=500, output_tokens=25, total_tokens=525)
        return httpx.Response(200, json=data)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    return calls


@pytest.mark.parametrize(
    "salon,question",
    [
        ("external", "Quanto fica o corte?"),
        ("internal", "Quanto fica o corte?"),
        ("internal", "Quero corte."),
    ],
    indirect=["salon"],
)
def test_channel_quote(salon, question, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    lab = salon
    calls = configure(lab)
    assert post(lab, A, "price", question) == 204
    drain(lab, 1)
    assert len(calls) == 2
    assert [m["text"]["body"] for m in lab.sent] == ["O corte custa R$ 90."]
    (card,) = api(lab)["queue"]["crm"]["customers"]
    (lead,) = card["leads"]
    with lab.state.store._connect() as db:
        assert db.execute("SELECT state FROM outbound_deliveries").fetchall() == [("accepted",)]
    assert not api(lab, "agenda")["visits"]
    assert (lead["stage"], lead["cents"]) == ("quoted", 9000)

    assert post(lab, A, "price", question) == 204
    drain(lab, 1)
    assert len(calls) == 2 and len(lab.sent) == 1
    store = lab.state.store
    with store._connect() as db:
        (delivery,) = db.execute("SELECT id FROM outbound_deliveries").fetchone()
        store.record_quote(db, delivery)
        assert db.execute(
            "SELECT count(*) FROM crm_receipts WHERE actor='system:quote'"
        ).fetchone() == (1,)
        (details,) = db.execute("SELECT details::jsonb FROM private_turns").fetchone()
        assert not {"audit", "reaudit", "original", "final", "correction"}.intersection(details)
        assert details["quote_binding"]["groups"][0]["total"] == 9000
    assert card == api(lab)["queue"]["crm"]["customers"][0]


@pytest.mark.parametrize("salon", ["external"], indirect=True)
@pytest.mark.parametrize("change", ["lead", "publication", "unknown", "edited", "wrong"])
def test_channel_quote_races(salon, monkeypatch, change):
    from test_ycloud_live import process_ready

    from rj_studio_ai.delivery import OutboundDeliveryRunner
    from rj_studio_ai.livia_pg import crm_leads

    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    lab = salon
    calls = configure(lab, "O corte custa R$ 99." if change == "wrong" else "O corte custa R$ 90.")
    store = lab.state.store
    assert post(lab, A, "price", "Quanto fica o corte?") == 204
    process_ready(lab.child)
    if change == "wrong":
        assert len(calls) == 4 and not lab.sent
        with store._connect() as db:
            assert not db.execute("SELECT id FROM outbound_deliveries").fetchall()
            assert not db.execute(
                "SELECT id FROM crm_leads WHERE body->>'stage'='quoted'"
            ).fetchall()
        return
    with store._connect() as db:
        (delivery, state) = db.execute("SELECT id,state FROM outbound_deliveries").fetchone()
        assert state == "pending"
        store.record_quote(db, delivery)
        (lead,) = db.execute("SELECT body FROM crm_leads").fetchone()
        assert (lead["stage"], lead["cents"]) == ("interest", None)
    if change == "edited":
        chat = api(lab)["chats"][0]
        api(
            lab,
            "real/inbox/action",
            conversation=chat["id"],
            cursor=chat["review"],
            action="take",
            confirmed=True,
            operation=uuid4().hex,
        )
        edited = "Eu vou conferir com a profissional."
        api(
            lab,
            "real/inbox/reply",
            conversation=chat["id"],
            cursor=api(lab)["chats"][0]["review"],
            text=edited,
            confirmed=True,
            operation=uuid4().hex,
        )
        drain(lab, 1)
        assert [m["text"]["body"] for m in lab.sent] == [edited]
        with store._connect() as db:
            store.record_quote(db, delivery)
            assert db.execute(
                "SELECT state FROM outbound_deliveries WHERE id=?", (delivery,)
            ).fetchone() == ("cancelled",)
            assert db.execute("SELECT body FROM crm_leads").fetchone() == (lead,)
        return
    finalize = store.finalize_delivery

    def complete(**kwargs):
        with store._connect() as db:
            if change == "lead":
                item = dict(lead, stage="lost", version=lead["version"] + 1)
                crm_leads.put(db, item)
                crm_leads.put(db, dict(lead, id="another"))
        if change == "publication":
            profile = store.pg.profile
            profile.change(
                "synthetic",
                Change(action="publish", revision=profile.revision, document=Document(services=[])),
            )
        return finalize(**kwargs)

    monkeypatch.setattr(store, "finalize_delivery", complete)
    lab.offline = change == "unknown"
    OutboundDeliveryRunner(store, lab.state.sender, 1, provider="ycloud").run_once()
    assert len(lab.sent) == 1
    with store._connect() as db:
        state = db.execute("SELECT state FROM outbound_deliveries").fetchone()[0]
        assert state == ("unknown" if lab.offline else "accepted")
        store.record_quote(db, delivery)
        assert not db.execute("SELECT id FROM crm_leads WHERE body->>'stage'='quoted'").fetchall()
        recorded = db.execute(
            "SELECT count(*) FROM crm_receipts WHERE actor='system:quote'"
        ).fetchone()[0]
        assert recorded == int(change in ("publication", "lead"))

    if lab.offline:
        from types import SimpleNamespace

        from rj_studio_ai.ycloud_reconciliation import reconcile_ycloud

        assert lab.ops.post("/ops/pause").status_code == 200
        evidence = dict(
            lab.sent[0], id="late", status="delivered", wabaId=store.settings.ycloud_waba_id
        )
        result = reconcile_ycloud(
            store,
            SimpleNamespace(message=lambda _: evidence),
            delivery_id=delivery,
            provider_message_id="late",
            expected_revision=store.journal.control_revision,
        )
        assert result["state"] == "delivered" and not result["resubmitted"]
        assert len(lab.sent) == 1
        with store._connect() as db:
            assert db.execute("SELECT body->>'stage',body->>'cents' FROM crm_leads").fetchall() == [
                ("quoted", "9000")
            ]
