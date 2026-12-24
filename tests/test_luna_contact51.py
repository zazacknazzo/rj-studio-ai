"""The contact authority is stricter than an author's semantic proposal."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("psycopg")

from rj_studio_ai.livia_pg import crm_leads, crm_turn

NOW = datetime(2026, 12, 23, 12, tzinfo=ZoneInfo("America/Sao_Paulo"))
SERVICES = [dict(id="brush", name="Escova"), dict(id="cut", name="Corte")]


def proposal(kind, quote, **extra):
    return (
        dict(kind=kind, quote=quote, service="brush", when=None, condition=None, subject="self")
        | extra
    )


@pytest.mark.parametrize(
    "text,patch",
    [
        ("Me chama não.", {}),
        ("Me chama amanhã. Pensando bem, não me ligue.", {}),
        ("Me chama amanhã. Não.", {}),
        ("Se baixar, me chama.", {}),
        ("Me chama só se der certo.", {}),
        ("Me chama amanhã.", {"when": "sexta"}),
        ("Me chama amanhã.", {"condition": "amanhã"}),
        ("Me chama sobre o corte.", {}),
        ("Meu irmão me chama amanhã.", {}),
        ("Me chama dia 31/02.", {}),
    ],
)
def test_partial_evidence_cannot_authorize(text, patch):
    event = proposal("callback", "Me chama", **patch)
    assert not crm_turn._request(event, text, NOW, SERVICES, "brush")


@pytest.mark.parametrize(
    "text,when,due",
    [
        ("Me chama amanhã.", "amanhã", "2026-12-24"),
        ("Me liga sexta.", None, "2026-12-25"),
        ("Me chama hoje!", None, "2026-12-23"),
        ("Me chama", None, "2026-12-23"),
        ("Me chama depois de amanhã.", None, "2026-12-25"),
    ],
)
def test_date_is_resolved_locally(text, when, due):
    assert (
        crm_turn._request(proposal("callback", text, when=when), text, NOW, SERVICES, "brush")
        == due
    )


@pytest.mark.parametrize(
    "text,kind",
    [
        ("Vou falar com vocês depois.", "temporary"),
        ("Volto a falar com vocês.", None),
        ("Me chama não, deixo pra outra hora.", None),
        ("Desisti da escova.", None),
        ("Não quero mais a escova.", None),
        ("Talvez eu queira escova.", "uncertain"),
    ],
)
def test_omission_is_not_consent(text, kind):
    events = [proposal(kind, text)] if kind else []
    result = crm_turn._resolve(None, "a", SERVICES, {"brush": {}}, text, events, NOW, {}, True)
    assert "brush" in result["hold"]
    later = crm_turn._resolve(
        None, "a", SERVICES, {"brush": {}}, "Obrigada!", [], NOW, result, True
    )
    assert later["hold"] == result["hold"]


def test_manual_work_is_not_overwritten(monkeypatch):
    original = dict(stage="requested", version=4, automatic=False, action="Minha anotação")

    def forbidden(*args):
        pytest.fail("human edit lost")

    monkeypatch.setattr(crm_leads, "put", forbidden)
    for kind, text in [
        ("withdraw", "Desisti da escova."),
        ("refuse", "Não me liga pra escova."),
        ("objection", "Achei caro."),
        ("callback", "Me chama amanhã."),
    ]:
        result = crm_turn._resolve(
            None, "a", SERVICES, {"brush": original}, text, [proposal(kind, text)], NOW, {}, True
        )
        if kind in ("refuse", "withdraw"):
            assert "brush" in result["blocked"]
    assert original["version"] == 4 and original["action"] == "Minha anotação"


def test_real_contact_scope_is_independent_of_commercial_withdrawal(monkeypatch):
    writes = []
    monkeypatch.setattr(crm_leads, "put", lambda db, item: writes.append(item))
    body = "Quero corte e escova. Me chama sobre o corte amanhã."
    events = [
        proposal("interest", body[6:11], service="cut"),
        proposal("interest", "escova"),
        proposal("callback", "Me chama sobre o corte amanhã", service="cut"),
    ]
    crm_turn._resolve(None, "a", SERVICES, {}, body, events, NOW, {}, True)
    assert {lead["service"]: lead["stage"] for lead in writes} == {
        "cut": "requested",
        "brush": "interest",
    }


@pytest.mark.parametrize("day,count", [("amanhã", 1), ("sexta", 2)])
def test_human_acknowledgement_of_the_same_callback(day, count):
    from rj_studio_ai.livia_pg import tasks

    stamp = int(NOW.timestamp() * 1000)
    lead = dict(
        id="key",
        version=1,
        service="brush",
        name="Escova",
        priority="Pedido",
        action="Retornar amanhã",
        stage="requested",
        callbackAt=stamp,
        due="2026-12-24",
    )
    messages = [
        dict(author="Cliente", text="Me chama amanhã sobre a escova.", at=stamp),
        dict(author="Equipe", text=f"Vou te chamar {day} sobre a escova.", at=stamp + 1),
    ]
    person = dict(id="person", leads=[lead])
    chat = dict(id="c", messages=messages, pending=False, processing=False)
    rows = list(tasks._signals(person, chat, NOW, dict(hold=[], blocked=[])))
    assert len(rows) == count


@pytest.mark.parametrize("approved", [True, False])
@pytest.mark.parametrize(
    "body,refusal,withdrawal,stage",
    [
        (
            "pensando bem deixa comigo que eu procuro vocês",
            "eu procuro vocês",
            "deixa comigo",
            "quoted",
        ),
        ("Não me ligue sobre o corte.", "Não me ligue", "Não me ligue sobre o corte.", "quoted"),
        ("Não me ligue sobre o corte.", "Não me ligue", "corte", "quoted"),
        ("Tira o corte. Eu aviso.", "Eu aviso", "Tira o corte", "lost"),
    ],
)
def test_callback_and_interest_require_independent_evidence(
    monkeypatch, body, refusal, withdrawal, stage, approved
):
    writes = []
    monkeypatch.setattr(crm_leads, "put", lambda db, item: writes.append(item))
    opening = "tenho interesse em corte. pode me chamar amanhã?"
    events = [
        proposal("interest", "tenho interesse em corte", service="cut"),
        proposal("callback", "pode me chamar amanhã?", service="cut", when="amanhã"),
    ]
    prior = crm_turn._resolve(None, "a", SERVICES, {}, opening, events, NOW, {}, True)
    original = writes.pop()
    assert original["stage"] == "requested" and original["due"] == "2026-12-24"
    quoted = dict(original, cents=9000, version=2)
    policy = crm_turn._resolve(
        None,
        "a",
        SERVICES,
        {"cut": quoted},
        body,
        [
            proposal("refuse", refusal, service=None),
            proposal("withdraw", withdrawal, service="cut"),
        ],
        NOW,
        prior,
        approved,
    )
    assert "cut" in policy["blocked"]
    (lead,) = writes
    assert lead["id"] == original["id"] and lead["version"] == 3
    assert lead["stage"] == stage and lead["cents"] == 9000
    assert lead["due"] is None and not lead["action"]
