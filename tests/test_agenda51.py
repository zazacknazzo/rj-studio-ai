"""Authorization #51 at the provider, Worker, panel and receipt boundaries."""

import json
import os
import secrets
from datetime import date, timedelta
from uuid import uuid4

import httpx
import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_fluency49 import setup
from test_agenda_pg import client
from test_luna_desk49 import api, configure
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as pg_salon

from rj_studio_ai.livia_pg import agenda_chat as chat
from rj_studio_ai.livia_pg import agenda_chat_double as double
from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = pg_salon
pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")
worker = pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local workerd only")


@pytest.mark.parametrize(
    "query, expected, window",
    [
        ("Tem corte amanhã depois de 15h?", 24, {"earliest": 915}),
        ("Tem corte amanhã depois das 15h?", 24, {"earliest": 915}),
        ("Tem corte depois de amanhã às 15h?", 25, {}),
        ("Tem corte amanhã a partir das 15h?", 24, {"earliest": 900}),
        ("Amanhã, depois das 3 da tarde", 24, {"earliest": 915}),
        ("Amanhã, tenho de sair até as 15h", 24, {"departure": 900}),
        ("Chego amanhã antes de 15h", 24, {"arrival": 899}),
        ("Amanhã após 14h e terminar até às 15h", 24, {"earliest": 855, "departure": 900}),
    ],
)
def test_dates_and_clock_limits(query, expected, window):
    text, limits = chat._window(chat._normalize_time(chat._plain(query)))
    assert limits == window
    assert chat._day(text, date(2026, 12, 23)) == f"2026-12-{expected}"


def authorization(quote, **changes):
    return (
        dict(kind="book", service=None, subject="self", condition=None, when=None, quote=quote)
        | changes
    )


@pytest.mark.parametrize(
    "change",
    [
        {"kind": "reschedule"},
        {"kind": "query"},
        {"subject": "unknown"},
        {"subject": "other"},
        {"quote": "14h"},
        {"condition": "se tiver"},
        {"service": "cut"},
        {"when": "15h"},
    ],
)
def test_inconclusive_or_partial_evidence(change):
    body = "Pode reservar às 14h"
    candidate = chat.Candidate(
        dict(action="book"),
        {},
        dict(items=[dict(service="cut"), dict(service="brush")]),
        None,
        "customer",
        1,
        1,
        None,
    )
    event = authorization(body)
    assert candidate.agrees([event], body)
    assert not candidate.agrees([], body)
    assert not candidate.agrees([event | change], body)
    assert not candidate.agrees([event, event | change], body)


@pg
def test_boundaries_protect_the_entire_visit(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    root = tmp_path / "times"
    with client(root) as c:
        desk = setup(root, c, secrets.token_urlsafe(18))
        today = date.fromisoformat(desk.agenda()["today"])

        def slots(text):
            desk.send(text)
            with desk.store._connect() as db:
                (state,) = db.execute(
                    "SELECT state FROM agenda_dialog ORDER BY inbound DESC LIMIT 1"
                ).fetchone()
            starts = [(option["day"], option["items"][0]["start"]) for option in state["choices"]]
            assert not desk.agenda()["visits"]
            return starts

        tomorrow = (today + timedelta(days=1)).isoformat()
        other = (today + timedelta(days=2)).isoformat()
        assert (
            slots("Tem corte amanhã depois de 15h?")
            == slots("Tem corte amanhã depois das 15h?")
            == [(tomorrow, 915), (tomorrow, 930), (tomorrow, 945)]
        )
        assert slots("Corte depois de amanhã às 15h") == [(other, 900)]
        assert slots("Corte amanhã a partir das 14h30 e tenho de sair até as 15h") == [
            (tomorrow, 870)
        ]
        assert slots("Corte amanhã a partir das 14h30 e chegar até as 15h") == [
            (tomorrow, 870),
            (tomorrow, 885),
            (tomorrow, 900),
        ]
        assert not slots("Escova e corte amanhã depois de 13h30 e sair até as 15h")
        assert slots("Escova e corte amanhã a partir das 13h30 e sair até as 15h") == [
            (tomorrow, 810)
        ]


@pg
@worker
@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_signed_decision_after_interpretation(salon, monkeypatch):
    lab = salon
    configure(lab)
    api(
        lab,
        "agenda",
        op="staff",
        key=uuid4().hex,
        name="Cecília Maia",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service="svc-a", minutes=30)],
    )
    preference = True
    interpretation = "book"
    repair = True
    calls = []

    def receipts():
        with lab.state.store._connect() as db:
            return db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone()[0]

    def exchange(request):
        nonlocal repair
        wire = json.loads(request.content)
        stage = wire["text"]["format"]["name"]
        if stage == "factual_audit":
            data = json.loads(wire["input"][0]["content"])
            evidence = data["evidence"]
            proof = evidence["sources"]["agenda_proof"]
            assert "saved" not in proof and proof["kind"] != "candidate"
            calls.append(("audit", proof["kind"], receipts()))
            ok = True
            if proof["kind"] == "receipt" and repair:
                repair = ok = False
            result = dict(
                company=evidence["company"],
                version=evidence["version"],
                approved=ok,
                claims=[
                    dict(
                        excerpt=1,
                        category="agenda",
                        references=["agenda_proof"],
                        status="supported" if ok else "contradicted",
                        reason="Rever comprovante",
                    )
                ],
            )
        else:
            assert stage == "conversation"
            raw = wire["instructions"].split("Base para consulta privada\n")[1].split("\n")[0]
            proof = json.loads(raw)["sources"]["agenda_proof"]
            assert "saved" not in proof and "person" not in proof and "command" not in proof
            calls.append(("author", proof["kind"], receipts()))
            text = double.answer(proof)
            events = []
            if proof["kind"] == "options" and preference:
                text = text.replace("Quer reservar esse horário?", "É o horário que você prefere?")
            if proof["kind"] == "candidate":
                events = [authorization(wire["input"][-1]["content"], kind=interpretation)]
            result = dict(message=text, events=events)
        response = Simulator.response(json.dumps(result)).json()
        response["usage"].update(input_tokens=500, output_tokens=40, total_tokens=540)
        return httpx.Response(200, json=response)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer

    def send(text):
        uid = uuid4().hex
        for _ in range(2):
            assert post(lab, A, uid, text) == 204
        before = len(lab.sent)
        drain(lab, 1)
        assert len(lab.sent) == before + 1, (calls, api(lab)["chats"])
        assert lab.sent[-1]["to"] == A
        return lab.sent[-1]["text"]["body"]

    monkeypatch.setenv("LIVIA_INTERPRETATION", "observe")
    send("Sou Rebeca Alves")
    offer = "Tem corte amanhã às 14h?"
    send(offer)
    assert "confirmado" not in send("Pode reservar às 14h")
    assert receipts() == 0
    assert any(c[1] == "candidate" for c in calls)
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    send(offer)
    assert "14h" in send("Sim")
    assert calls[-2][1] == "options" and receipts() == 0
    assert "confirmado" not in send("Prefiro às 14h")
    assert calls[-2][1] == "options"
    assert receipts() == 0
    assert "confirmado" not in send("Pode reservar às 14h se for até R$ 90")
    assert receipts() == 0
    preference = False
    send(offer)
    interpretation = "uncertain"
    assert "confirmado" not in send("Pode reservar às 14h")
    assert calls[-4:] == [
        ("author", "candidate", 0),
        ("audit", "clarify", 0),
        ("author", "clarify", 0),
        ("audit", "clarify", 0),
    ]
    interpretation = "book"
    send(offer)
    assert "confirmado" in send("Prefiro às 14h")
    assert calls[-4:] == [
        ("author", "candidate", 0),
        ("audit", "receipt", 1),
        ("author", "receipt", 1),
        ("audit", "receipt", 1),
    ]
    (visit,) = api(lab, "agenda")["visits"]
    assert visit["start"] == 840 and visit["version"] == 1
    assert "confirmado" in send("Prefiro às 14h")
    assert receipts() == 1 and api(lab, "agenda")["visits"] == [visit]


@pg
def test_combined_scope_recheck_and_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    root = tmp_path / "combo"
    password = secrets.token_urlsafe(18)
    with client(root) as c:
        d = setup(root, c, password)
        ref, _ = d.send("Me chamo Aline Costa")
        d.send("Escova e corte amanhã às 13h", ref)
        d.send("Pode reservar às 14h", ref)
        assert not d.agenda()["visits"]
        d.send("Pode reservar às 13h", ref)
        (visit,) = d.agenda()["visits"]
        d.send("Quero remarcar só o corte para amanhã às 16h", ref)
        d.send("Pode remarcar às 16h", ref)
        assert d.agenda()["visits"] == [visit]
        d.send("Quero remarcar para amanhã às 16h", ref)
        d.send("Pode remarcar às 16h", ref)
        (moved,) = d.agenda()["visits"]
        assert moved["id"] == visit["id"] and moved["version"] == 2
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        assert "16h00" in d.send("Pode remarcar às 16h", ref)[1]
        assert d.agenda()["visits"] == [moved]
        d.send("Quero cancelar", ref)
        assert "Cancelamento" in d.send("Pode cancelar", ref)[1]
        assert d.agenda()["visits"][0]["version"] == 3


@pytest.mark.parametrize(
    "body, ok",
    [
        ("Tenho corte amanhã às 14h com a Helena.", True),
        ("Corte amanhã às 14h com Helena Lima\nÉ o horário que você prefere?", True),
        ("Corte com a Helena Lima amanhã às 14h fica R$ 90.", True),
        ("A Helena consegue fazer seu corte amanhã às 14h.", True),
        ("Posso reservar o corte amanhã às 14h com a Helena?", True),
        ("Tenho corte amanhã às 14h com a Helena Costa.", False),
        ("Tenho corte amanhã às 14h com helena costa.", False),
        ("Corte amanhã às 14h com Helena Lima ou Priscila.", False),
        ("Amanhã às 14h tem corte com a Helena e com a Mara.", False),
        ("Amanhã às 14h tem corte com Mara ou Helena.", False),
        ("Amanhã às 14h ou 15h tem corte com Helena Lima.", False),
        ("Tenho corte amanhã às 14h com a Helena e a Bruna.", False),
    ],
)
def test_staff_boundaries_and_rephrasing(body, ok):
    proof = dict(
        kind="options",
        today="2026-12-23",
        service="Corte",
        options=[dict(day="2026-12-24", stages=[dict(at="14h00", professional="Helena Lima")])],
    )
    assert chat.supported(proof, body, [dict(references=["agenda_proof"])]) is ok


def test_yes_requires_an_operation_and_one_option():
    action = dict(op="visit", items=[dict(service="cut", start=840)])
    for prompt, binding in (
        ("Posso reservar o corte às 14h?", True),
        ("Quer que eu reserve às 14h?", True),
        ("Qual horário você prefere?", False),
        ("Quer pensar antes de reservar?", False),
        ("Posso verificar se dá pra reservar?", False),
        ("Posso remarcar o corte às 14h?", False),
        ("Quer reservar ou prefere pensar?", False),
        ("Quer reservar depois?", False),
        ("Posso reservar para sua mãe?", False),
    ):
        view = dict(staff=[], asked_to_book=chat._binding_question(prompt, {"service": "Corte"}))
        assert view["asked_to_book"] is binding
        assert bool(chat._matching_choices("sim", [action], view)) is binding
        assert not chat._matching_choices("sim", [action, action], view)
        assert not chat._matching_choices("sim", [action], view, interrupted=True)


def test_direct_offer_binds_the_current_question_and_catalog():
    proof = dict(
        kind="options",
        exact=True,
        service="Escova",
        today="2026-12-24",
        options=[dict(day="2026-12-25", stages=[dict(at="16h00", professional="Mara Rosa")])],
    )
    sources = {
        "customer": "queria uma escova pro casamento amanhã. tem 16h?",
        "service:esc": dict(name="Escova", synonyms="modelagem, penteado"),
        "service:cut": dict(name="Corte", synonyms="aparar, penteado"),
    }
    claims = [dict(references=["agenda_proof"])]
    reply = (
        "Tem sim! Amanhã, sexta-feira, 25/12, às 16h, com a Mara Rosa. "
        "Quer que eu reserve pra você?"
    )

    def error(answer=reply, *, question=sources["customer"], **patch):
        return chat.proof_error(
            proof | patch, answer, claims, sources=dict(sources, customer=question)
        )

    assert error() is None
    assert error(reply.replace("Mara Rosa", "Mara")) is None
    assert error(question="Tem modelagem amanhã às 16h?") is None
    assert error(question="Tem amanhã às 16h?")
    assert error(question="Tem penteado amanhã às 16h?")
    assert error(question="Tem corte ou escova amanhã às 16h?")
    assert error(question="Corte amanhã às 16h?")
    assert error(ambiguous=True)
    assert error(moving=True)
    assert error(exact=False)
    for alternate in ("Corte", "Aparar", "Penteado", "Escova e Corte"):
        assert error(reply.replace("Tem sim!", alternate + "."))
    assert error(reply.replace("Mara Rosa", "Mara Melo"))
    assert error(reply.replace("16h", "17h"))
    assert error(reply.replace("sexta-feira", "quinta-feira"))
    assert error(reply.replace("25/12", "26/12"))
    assert chat.proof_error(proof, reply, claims)


def test_ambiguous_comparison_allows_only_private_clarification():
    from types import SimpleNamespace

    from rj_studio_ai.livia_pg import memory_extract

    turn = SimpleNamespace(
        today="2026-12-24",
        previous=dict(selected={"op": "visit"}),
        view=dict(services=[dict(name="Corte")]),
    )
    query = "e se eu quiser uma versão + clarinha dela?"
    assert memory_extract.ambiguous(query)
    assert chat.CaptureTurn.consult(turn, query) == dict(
        kind="conversation", clarify="ambiguous_reference"
    )
    assert chat.CaptureTurn.consult(turn, "Reserva o corte dela amanhã às 16h") is None
    assert chat.CaptureTurn.consult(turn, "Pra minha irmã quero uma versão mais clara dela") is None
    assert chat.CaptureTurn.consult(turn, "Pode reservar o horário dela") is None


@pg
def test_booking_repeats_the_service_before_identification(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    root = tmp_path / "repeat"
    with client(root) as c:
        d = setup(root, c, secrets.token_urlsafe(18))
        ref, offer = d.send("tem corte amanhã às 15h?")
        assert "Helena Lima" in offer and "15h" in offer
        _, question = d.send("sim, pode marcar o corte pra mim nesse horário", ref)
        assert "nome" in question and not d.agenda()["visits"]
        _, receipt = d.send("meu nome é Marina Duarte", ref)
        assert "confirmado" in receipt
        (visit,) = d.agenda()["visits"]
        assert visit["start"] == 900 and visit["items"][0]["service"] == "svc-a"
        assert d.agenda()["customers"][0]["name"] == "Marina Duarte"


def test_quoted_service_must_match_the_whole_offer():
    text = "sim, pode marcar o corte pra mim nesse horario"
    view = dict(
        staff=[],
        services=[
            dict(name="Corte", id="cut", aliases=["aparar"]),
            dict(name="Escova", id="brush"),
        ],
    )
    cut = dict(op="visit", items=[dict(service="cut")])
    brush = dict(op="visit", items=[dict(service="brush")])
    combo = dict(op="visit", items=cut["items"] + brush["items"])
    assert chat._matching_choices(text, [cut], view) == [cut]
    assert not chat._matching_choices(text, [brush], view)
    assert not chat._matching_choices(text, [combo], view)
    assert not chat._matching_choices(text + " se der", [cut], view)
    assert not chat._matching_choices(text.replace("pra mim", "pra minha mãe"), [cut], view)
    assert not chat._matching_choices(text.replace("corte", "corte e escova"), [cut], view)


@pytest.mark.parametrize(
    "period", ["outro mês", "outra hora", "outro dia", "a próxima semana", "mais tarde"]
)
def test_deferral_is_not_a_beneficiary(period):
    from rj_studio_ai.livia_pg import memory_extract

    services = [dict(name="Corte"), dict(name="Escova")]
    body = chat._plain(f"deixo o corte pra {period}. fico só com a escova")
    assert not chat._third_party(body, services) and not memory_extract.ambiguous(body)
    for mixed in (
        body + " pra outra pessoa",
        body + " para minha filha",
        "quero corte pra outra pessoa",
    ):
        assert chat._third_party(mixed, services) and memory_extract.ambiguous(mixed)


@pg
def test_received_request_precedes_validation_and_is_not_a_task(tmp_path, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    root = tmp_path / "contact"
    with client(root) as c:
        d = setup(root, c, secrets.token_urlsafe(18))
        ref, _ = d.send("Quero fazer escova. Me chama amanhã por favor")
        with d.store._connect() as db:
            mid, proof = db.execute(
                """SELECT inbound,details::jsonb->'evidence'->'agenda_proof'
                FROM private_turns ORDER BY inbound DESC LIMIT 1"""
            ).fetchone()
            assert proof == dict(kind="callback", received=True, recorded=False)
            assert chat.callback_proof(db, ref, mid)["recorded"]

        def returns():
            return [
                t
                for t in d.state()["queue"]["items"]
                if t["kind"] == "return" and t["status"] == "open"
            ]

        assert len(returns()) == 1
        d.send("Não me chama mais", ref)
        assert not returns()
        with d.store._connect() as db:
            assert not chat.callback_proof(db, ref, mid)["recorded"]
