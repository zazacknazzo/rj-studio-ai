"""Independent #51 review of contact eligibility after cross-turn revisions."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("psycopg")
from rj_studio_ai.livia_pg import crm_leads, crm_turn, tasks

NOW = datetime(2026, 12, 24, 12, tzinfo=ZoneInfo("America/Sao_Paulo"))
SERVICES = [dict(id="brush", name="Escova"), dict(id="cut", name="Corte")]


@pytest.fixture
def returns(monkeypatch):
    """Exercise the full resolver and queue projection with in-memory lead storage."""
    current, history, policy = {}, [], {}

    def put(db, lead):
        if lead["stage"] == "lost":
            current.pop(lead["service"], None)
        else:
            current[lead["service"]] = lead

    monkeypatch.setattr(crm_leads, "put", put)

    def turn(text, events=None):
        nonlocal policy
        stamp = NOW + timedelta(minutes=len(history))
        history.append(
            dict(
                text=text,
                author="Cliente" if events is not None else "Equipe",
                at=int(stamp.timestamp() * 1000),
                delivery="accepted",
            )
        )
        if events is not None:
            proposals = []
            for kind, service in events:
                proposals.append(
                    dict(
                        kind=kind,
                        service=service,
                        subject="self",
                        quote=text,
                        when=None,
                        condition=None,
                    )
                )
            policy = crm_turn._resolve(
                None, "customer", SERVICES, current, text, proposals, stamp, policy, True
            )
        person = dict(
            id="customer",
            kind="customer",
            conversation="chat",
            leads=[crm_leads.public(item, {}) for item in current.values()],
        )
        chat = dict(id="chat", messages=history, pending=False, processing=False)
        return [
            (item["action"], item["due"])
            for item in tasks._signals(person, chat, stamp, policy)
            if item["kind"] == "return"
        ]

    return turn


@pytest.mark.parametrize(
    "text, events",
    [
        ("Não quero retorno sobre a escova.", [("refuse", "brush")]),
        ("Desisti da escova, quero o corte.", [("withdraw", "brush"), ("replace", "cut")]),
    ],
)
def test_human_promise_does_not_override_later_restriction(returns, text, events):
    returns("Quero escova.", [("interest", "brush")])
    assert returns("Vou te chamar amanhã sobre a escova.") == [
        ("Conferir o combinado", "2026-12-25")
    ]
    assert not returns(text, events)


def test_negative_message_is_not_a_promise(returns):
    returns("Quero escova.", [("interest", "brush")])
    assert not returns("Não vou te chamar amanhã, combinado.")


def test_generic_request_can_intersect_a_specific_refusal(returns):
    assert returns("Me chama amanhã.", [("callback", None)])
    returns("Quero escova.", [("interest", "brush")])
    assert not returns("Não me ligue sobre a escova.", [("refuse", "brush")])


def test_incomplete_replacement_suspends_the_old_callback(returns):
    assert returns("Quero escova. Me chama amanhã.", [("interest", "brush"), ("callback", "brush")])
    assert not returns("Agora só corte, esquece o restante.", [("replace", "cut")])


@pytest.mark.parametrize(
    "phrase", ["Me chama na semana que vem.", "Me chama assim que a vaga abrir."]
)
def test_missing_date_or_condition_never_defaults_to_today(returns, phrase):
    assert not returns("Quero escova. " + phrase, [("interest", "brush"), ("callback", "brush")])


def test_split_deadline(returns):
    assert returns(
        "Quero escova. Me chama. Amanhã.", [("interest", "brush"), ("callback", "brush")]
    ) == [("Retornar sobre Escova", "2026-12-25")]


@pytest.mark.parametrize("broad_refusal", [True, False])
def test_other_requested_service_survives_only_a_scoped_change(returns, broad_refusal):
    assert (
        len(
            returns(
                "Quero escova e corte. Me chama amanhã.",
                [
                    ("interest", "brush"),
                    ("interest", "cut"),
                    ("callback", "brush"),
                    ("callback", "cut"),
                ],
            )
        )
        == 2
    )
    if broad_refusal:
        assert not returns("Escova não. Nem quero mais retorno.", [("withdraw", "brush")])
    else:
        assert returns(
            "Escova não. Quanto fica o corte?", [("withdraw", "brush"), ("query", "cut")]
        ) == [("Retornar sobre Corte", "2026-12-25")]


def test_suppressed_turn_preserves_the_task_only_for_review():
    person = dict(
        id="a",
        conversation="r",
        leads=[
            dict(
                id="first",
                version=2,
                service="cut",
                name="Corte",
                stage="requested",
                due="2026-12-25",
                action="Retornar amanhã",
                priority="Pediu retorno",
                callbackAt=int(NOW.timestamp() * 1000),
            )
        ],
    )
    after = "então tira o corte. pode deixar que eu volto a falar com vcs"
    chat = dict(
        id="r",
        messages=[dict(author="Cliente", text=after, at=int(NOW.timestamp() * 1000) + 1)],
        pending=True,
        processing=False,
    )
    policy = crm_turn.policy({"r": ("a", None)}, person)
    review, pending = tasks._signals(person, chat, NOW, policy)
    assert review["kind"] == "review" and review["due"] == "2026-12-25"
    assert pending["kind"] == "chat" and pending["action"] == "Conferir se cabe resposta"
