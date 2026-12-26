"""#51, adversarial CRM and queue scenarios through signed YCloud + local Worker."""

import json
import os
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx
import pytest

pytest.importorskip("psycopg")
from test_luna_desk49 import api
from test_pg_catalog import SERVICE, VOICE
from test_pg_pilot import A, B, drain, post
from test_pg_pilot import salon as base

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.livia_pg.studio import Change, Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = base
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="isolated PG and workerd only",
)
BASE = os.getenv("LIVIA_BASELINE_51") == "6399d51"
ZONE = ZoneInfo("America/Sao_Paulo")
CATALOG = {"cut": ("Corte", 9000), "brush": ("Escova", 6500), "lights": ("Luzes", 32000)}
L = "Quero luzes. Me chama amanhã."
CE = "Quero corte e escova. Me chama amanhã."
E = "Quero escova. Me chama amanhã."
# Independent fixture for the author's structured proposals, active interests,
# callbacks after that turn. No conditional code based on customer wording.
FIRST = (L, "interest:lights callback:lights", "lights", "lights")
BOTH = (CE, "interest:cut interest:brush callback:cut callback:brush", "cut brush", "cut brush")
BRUSH = (E, "interest:brush callback:brush", "brush", "brush")
DECLINE = ("Não quero mais a escova.", "withdraw:brush", "cut", "cut")
PRICE = ("Quanto tá o corte?", "query:cut", "cut", "cut")
MATRIX = {
    "R01": [FIRST],
    "R02": [FIRST, ("Obrigada!", "", "lights", "lights")],
    "R03": [FIRST, ("Não precisa me chamar.", "refuse", "lights", "")],
    "R04": [FIRST, ("Me chama não, eu chamo vocês.", "refuse", "lights", "")],
    "R05": [("Quero luzes, mas não me chama, eu aviso.", "interest:lights refuse", "lights", "")],
    "R06": [("Quero luzes, mas me chama não, eu aviso.", "interest:lights refuse", "lights", "")],
    "R07": [
        FIRST,
        ("Deixa que eu chamo vocês, não precisa entrar em contato.", "refuse", "lights", ""),
    ],
    "R08": [("Quero luzes. Não preciso de retorno.", "interest:lights refuse", "lights", "")],
    "R09": [("Quero corte. Se eu decidir, eu chamo vocês.", "interest:cut", "cut", "")],
    "R10": [
        ("Quero corte. Me avisa amanhã, por favor.", "interest:cut callback:cut", "cut", "cut")
    ],
    "S01": [
        (
            "Quero luzes, escova não. Me chama amanhã.",
            "interest:lights withdraw:brush callback:lights",
            "lights",
            "lights",
        )
    ],
    "S02": [("Corte não, quero só escova.", "withdraw:cut interest:brush", "brush", "")],
    "S03": [BOTH, DECLINE],
    "S04": [BOTH, (DECLINE[0] + " " + PRICE[0], "withdraw:brush query:cut", "cut", "cut")],
    "S05": [BOTH, DECLINE, PRICE],
    "S06": [
        BRUSH,
        ("Desisti da escova, quero só o corte.", "withdraw:brush replace:cut", "cut", ""),
    ],
    "S07": [
        BRUSH,
        ("Desisti da escova.", "withdraw:brush", "", ""),
        ("Quero só o corte.", "interest:cut", "cut", ""),
    ],
    "S08": [
        BRUSH,
        ("Não quero mais escova, agora quero corte.", "withdraw:brush replace:cut", "cut", ""),
    ],
    "S09": [("Quero corte sem escova. Quanto custa?", "query:cut withdraw:brush", "cut", "")],
    "S10": [
        (
            "Quero luzes e corte, talvez escova.",
            "interest:lights interest:cut hypothesis:brush",
            "lights cut",
            "",
        )
    ],
}


def events(text, spec):
    proposals = []
    for pair in spec.split():
        kind, _, service = pair.partition(":")
        proposals.append(
            dict(
                kind=kind,
                service=service or None,
                quote=text,
                subject="self",
                condition=None,
                when="amanhã" if kind == "callback" and "amanhã" in text else None,
            )
        )
    return proposals


def configure(lab, monkeypatch, mode="apply"):
    monkeypatch.setenv("LIVIA_INTERPRETATION", mode)
    profile = lab.state.store.pg.profile
    services = [
        dict(
            SERVICE,
            id=key,
            name=name,
            duration="fixed",
            minutes=30,
            price=dict(kind="fixed", cents=cents),
        )
        for key, (name, cents) in CATALOG.items()
    ]
    profile.change(
        "synthetic",
        Change(
            action="publish",
            revision=profile.revision,
            document=Document(personality=VOICE, services=services),
        ),
    )
    lab.proposals = []
    lab.veto = False
    lab.calls = []

    def exchange(request):
        wire = json.loads(request.content)
        form = wire["text"]["format"]
        lab.calls.append(form["name"])
        if form["name"] == "factual_audit":
            data = json.loads(wire["input"][0]["content"])
            evidence = data["evidence"]
            reply = dict(
                company=evidence["company"],
                version=evidence["version"],
                approved=not lab.veto,
                claims=[
                    dict(
                        category="fato",
                        excerpt=1,
                        status="unsupported",
                        reason="Sem prova",
                        references=[],
                    )
                ]
                if lab.veto
                else [],
            )
        else:
            reply = dict(pedido=None, calculo=[], valores="sem_preco", message="Entendi.")
            if "events" in form["schema"]["properties"]:
                reply.update(events=lab.proposals)
        data = Simulator.response(json.dumps(reply)).json()
        data["usage"].update(input_tokens=500, output_tokens=25, total_tokens=525)
        return httpx.Response(200, json=data)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer


def result(lab, client=A):
    state = api(lab)
    card = next(c for c in state["queue"]["crm"]["customers"] if c["phone"] == client)
    leads = {r["id"]: r["service"] for r in card["leads"] if r["stage"] != "lost"}
    rows = [
        r
        for r in state["queue"]["items"]
        if r["kind"] == "return" and r["status"] == "open" and r["customer"] == card["id"]
    ]
    return (
        card,
        set(leads.values()),
        {leads.get(r["source"].split(":")[1], "generic"): r["due"] for r in rows},
        rows,
    )


@pytest.mark.parametrize("salon", ["external"], indirect=True)
@pytest.mark.parametrize("case", MATRIX)
def test_signed_turns(case, salon, monkeypatch):
    lab = salon
    configure(lab, monkeypatch)
    due = None
    for n, (body, spec, want, returns) in enumerate(MATRIX[case]):
        lab.proposals = events(body, spec)
        uid = uuid4().hex
        for _ in range(2):
            assert post(lab, A, uid, body) == 204
        if due is None:
            source = lab.events[(A, uid, body)]["whatsappInboundMessage"]["sendTime"]
            due = (
                datetime.fromisoformat(source).astimezone(ZONE).date() + timedelta(days=1)
            ).isoformat()
        if not BASE:
            assert not result(lab)[3]
        drain(lab, 1)
        card, active, calls, rows = result(lab)
        print(f"{case}.{n + 1} {sorted(active)} {calls}")
        assert len(lab.sent) == n + 1 and lab.sent[-1]["to"] == A
        assert len(lab.calls) == 2 * (n + 1)
        with lab.state.store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM messages WHERE direction='inbound'"
            ).fetchone() == (n + 1,)
            assert db.execute(
                "SELECT count(*) FROM agenda_records WHERE kind='visits'"
            ).fetchone() == (0,)
            assert db.execute(
                "SELECT count(*) FROM crm_leads WHERE customer<>?", (card["id"],)
            ).fetchone() == (0,)
        if not BASE:
            assert active == set(want.split())
            assert len(rows) == len(returns.split())
            assert calls == dict.fromkeys(returns.split(), due)
            assert all(r["history"] and r["customer"] == card["id"] for r in rows)


@pytest.mark.parametrize("salon", ["external"], indirect=True)
def test_interleaving_no_old_decisions_or_reopening_after_failure(salon, monkeypatch):
    from rj_studio_ai.livia_pg import crm

    lab = salon
    configure(lab, monkeypatch)
    lab.proposals = events(E, BRUSH[1])
    assert post(lab, A, "brush", E) == 204
    drain(lab, 1)
    first, _, calls, rows = result(lab)
    assert len(calls) == 1
    original = rows[0]
    with lab.state.store._connect() as db:
        first_id = db.execute("SELECT inbound FROM crm_turns").fetchone()[0]
        crm.resolve(lab.state.store.pg.desk, db, first_id, lab.proposals, approved=True)
    assert result(lab)[0] == first
    # Missing withdrawal from a faulty author is not fresh contact authority.
    lab.proposals = []
    assert post(lab, A, "withdraw", DECLINE[0]) == 204
    drain(lab, 1)
    assert not result(lab)[3]
    assert post(lab, A, "thanks", "Valeu!") == 204
    drain(lab, 1)
    assert not result(lab)[3]
    review = next(r for r in api(lab)["queue"]["items"] if r["id"] == original["id"])
    assert review["kind"] == "review" and review["due"] == original["due"]
    # A different recipient can consent to a contact, then withdraw it under veto.
    lab.proposals = events(L, FIRST[1])
    assert post(lab, B, "other", L) == 204
    drain(lab, 1)
    assert set(result(lab, B)[2]) == {"lights"}
    assert not result(lab)[3]
    lab.veto = True
    refusal = "Eu aviso quando quiser, não me liga."
    lab.proposals = events(refusal, "refuse")
    assert post(lab, B, "declined", refusal) == 204
    assert not result(lab, B)[3]
    before = len(lab.sent)
    drain(lab, 1)
    assert len(lab.sent) == before
    assert not result(lab, B)[3]
    with lab.state.store._connect() as db:
        policy = db.execute(
            "SELECT result FROM crm_turns ORDER BY inbound DESC LIMIT 1"
        ).fetchone()[0]
        assert "lights" in policy["blocked"]
    monkeypatch.setenv("LIVIA_INTERPRETATION", "off")
    assert not result(lab, B)[3] and not result(lab)[3]
