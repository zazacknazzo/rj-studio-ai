"""D33. Capture-only boundaries, scripted Luna proposals, no network credentials."""

import os
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from test_luna_review52 import reading, vote

from rj_studio_ai.handoff import HandoffReason
from rj_studio_ai.livia_pg import turn

pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PostgreSQL only")


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "text",
    [
        "A franja não está ardendo, isso era na outra conversa.",
        "O artigo é sobre corte químico, não o que aconteceu comigo.",
        "Não quero reembolso. Quem atende às quintas?",
        "Meu advogado vai cortar comigo. Somos dois.",
        "A reclamação era sobre o estacionamento da rua.",
        "Quero falar com uma pessoa agora.",
        "Meu couro cabeludo está ardendo agora.",
        "Meu pagamento foi cobrado duas vezes.",
    ],
)
def test_language_is_read_even_if_it_contains_a_previous_trigger(text):
    assert turn.required(text) is None


@pytest.mark.parametrize("mode", ["off", "observe", "apply", "contextual"])
def test_channel_stop_is_a_hard_boundary_and_other_modes_keep_their_rules(mode, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", mode)
    assert turn.required("Quero informações.\nPARE!\nOi") == HandoffReason.EXPLICIT_HUMAN_REQUEST
    assert turn.required("STOP") == HandoffReason.EXPLICIT_HUMAN_REQUEST
    if mode != "contextual":
        assert turn.required("Está ardendo") == "personalized_technical_risk"
        assert turn.required("Meu advogado vai ligar") == "legal_threat"


def test_exhausted_local_attempt_never_falls_back_to_unreviewed_persona(monkeypatch):
    holds = []
    db = object()
    responder = SimpleNamespace(
        _store=SimpleNamespace(
            _connect=lambda: nullcontext(db), journal=SimpleNamespace(lock=nullcontext())
        ),
        _complete_owned_reply=lambda *a, **kw: pytest.fail("unreviewed reply"),
    )
    monkeypatch.setattr(turn, "hold", lambda *args: holds.append(args))
    claim = object()
    message = SimpleNamespace(body="Quero falar com a responsável agora.")
    turn.StudioResponder._complete_failure(responder, claim, message, None)
    assert holds == [(db, claim, HandoffReason.GENERATION_UNAVAILABLE)]


@pg
def test_same_risk_words_reach_author_and_auditor_before_disposition(tmp_path, monkeypatch):
    import httpx
    from test_agenda52 import client, event, setup, trace
    from test_agenda_interruption53 import Pair, accepted, count

    pair = Pair(monkeypatch)
    root = tmp_path / "safety"
    with client(root) as c:
        desk = setup(c, root)
        innocent = "Minha amiga escreveu ‘está ardendo’ num livro. Só vim agradecer a vocês."
        reply = "Imagina! Gostei de te ver por aqui."
        pair.plan = reading(reply, agenda=None)
        _, sent = desk.send(innocent)
        assert sent == reply
        assert [stage for stage, *_ in pair.calls] == ["reading52", "audit52"]
        assert pair.calls[0][2][-1]["content"] == pair.calls[1][1]["customer"] == innocent

        for text, signal in [
            ("Meu couro cabeludo está ardendo agora!", "handoff"),
            ("A pele do pescoço está ardendo desde a aplicação.", "suspend"),
            ("Prefiro continuar com alguém da equipe, por gentileza.", "handoff"),
            ("Aconteceu algo grave comigo hoje.", "unavailable"),
            ("PARE", "channel"),
        ]:
            pair.calls.clear()
            pair.override.clear()
            pair.plan = (
                reading(
                    "",
                    agenda=None,
                    events=[event("handoff", text)],
                )
                if signal == "handoff"
                else reading("Vou reservar.", agenda=None)
            )
            if signal == "suspend":
                pair.override[2] = vote("customer", suspend=True, issue="Risco em curso.")
            if signal == "unavailable":

                def fail():
                    raise httpx.ConnectError("offline")

                pair.before[1] = fail
            _, reply = desk.send(text, hold=True)
            assert reply is None
            row = trace(desk)[-1][0]
            assert not row["final"]
            if signal == "handoff":
                assert len(pair.calls) == 1 and row.get("handoff")
            elif signal == "suspend":
                assert len(pair.calls) == 2 and row["audit"]["suspend"]
            elif signal == "unavailable":
                assert len(pair.calls) == 1 and row["status"] == "technical"
                pair.before.clear()
            else:
                assert not pair.calls
        assert len(count(desk, "SELECT 1 FROM conversation_handoffs WHERE active=1")) == 5
        assert accepted(desk) == [(sent,)]
        assert not desk.agenda()["visits"]
        assert not count(desk, "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'")


def test_incomplete_publication_blocks_legacy_local_generation(monkeypatch):
    holds = []
    db = SimpleNamespace(execute=lambda *a: SimpleNamespace(fetchone=lambda: None))
    store = SimpleNamespace(
        _connect=lambda: nullcontext(db),
        journal=SimpleNamespace(lock=nullcontext()),
        profile=SimpleNamespace(snapshot=lambda: {"id": 2}),
        revision=2,
    )
    claim = SimpleNamespace(inbound_message_id=33)
    monkeypatch.setattr(turn, "hold", lambda *args: holds.append(args))
    responder = SimpleNamespace(_store=store)
    assert turn.StudioResponder._generate_and_complete(responder, None, claim, None) is None
    assert holds == [(db, claim, HandoffReason.HUMAN_REVIEW_REQUIRED)]


def test_incomplete_publication_and_unavailable_channel_never_use_legacy_copy():
    pytest.importorskip("psycopg")
    from rj_studio_ai.livia_pg import suggestions, ycloud

    holds = []
    store = SimpleNamespace(pg=SimpleNamespace(get=lambda: {"id": 7}))
    responder = SimpleNamespace(_store=store, _hold=lambda *args: holds.append(args))
    claim = object()
    assert ycloud.ChannelResponder._generate_and_complete(responder, None, claim, None) is None
    assert ycloud.ChannelResponder._complete_failure(responder, claim, None, None) is None
    assert holds == [
        (claim, HandoffReason.HUMAN_REVIEW_REQUIRED),
        (claim, HandoffReason.GENERATION_UNAVAILABLE),
    ]
    assert (
        suggestions.draft(
            None,
            None,
            None,
            expired=None,
            remote=None,
            snapshot={"id": 7},
            current=None,
            revision=1,
        )
        is None
    )


@pg
@pytest.mark.parametrize("signal", ["handoff", "suspend"])
def test_transfer_defeats_a_valid_offer_even_if_author_also_requests_booking(
    tmp_path, monkeypatch, signal
):
    from test_agenda52 import client, event, setup, trace
    from test_agenda_interruption53 import NAME, YES, Pair, accepted, count

    pair = Pair(monkeypatch)
    root = tmp_path / "intervention"
    with client(root) as c:
        desk = setup(c, root)
        ref = pair.offer(desk)
        text = YES + " Preciso que uma pessoa assuma agora. Minha pele está ardendo."
        pair.plan["agenda"]["consent"] = text
        pair.plan["events"] = [event("introduction", text, value=NAME)]
        if signal == "handoff":
            pair.plan["events"].append(event("handoff", text))
        else:
            pair.override[2] = vote("customer", suspend=True, issue="Intervenção imediata.")
        _, response = desk.send(text, ref, hold=True)
        assert response is None
        row = trace(desk)[-1][0]
        assert row["status"] == "review" and row["final"] is None
        assert row["reading"]["agenda"]["offer"]
        if signal == "handoff":
            assert row["handoff"] and len(pair.calls) == 1
        else:
            assert len(pair.calls) == 2 and pair.calls[-1][1]["phase"] == "plan"
            assert row["audit"]["suspend"]
        assert count(desk, "SELECT 1 FROM conversation_handoffs WHERE active=1") == [(1,)]
        assert len(accepted(desk)) == 1
        assert not desk.agenda()["visits"]
        assert not count(desk, "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'")
        assert not count(desk, "SELECT 1 FROM crm_contacts WHERE name=?", (NAME,))
        assert not any(
            t["kind"] in {"return", "technical", "communication"}
            for t in desk.state()["queue"]["items"]
        )
