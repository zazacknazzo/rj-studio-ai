"""Only a cited customer turn can supply a ceiling on an amount-free follow-up."""

import pytest
from test_luna_review52 import answer, reading, run, service, vote

from rj_studio_ai.livia_pg import dialogue

MENU = {
    "service:studio": service("studio", "Ensaio", 11235),
    "service:print": service("print", "Impressão", 2750),
}
GROUPS = [["studio", "print"], ["print"]]
QUESTION = "E se eu pedir a impressão junto? Posso ir dia 22 às 9h."
REPLY = "Faltam R$ 12,60. O ensaio com impressão sai por R$ 139,85."
SOURCE = "Minha reserva é de R$ 127,25."


def review(*, origins=("h0",), issue=None, **budget):
    return vote(
        "customer",
        "prices",
        *origins,
        claims=[("price", "prices"), *(("customer_amount", ref) for ref in origins)],
        budget=dict(
            reference="customer", limit_cents=12725, roles=["shortfall", "price_over"], basis=[0]
        )
        | budget,
        quoted=[0],
        issue=issue,
    )


def exchange(source, text, ballot):
    return run(
        reading(text, refs=["h0", "customer"], groups=GROUPS, quote_subject="self"),
        ballot,
        message=QUESTION,
        facts=MENU,
        history=[
            dict(role="user", content=source),
            dict(role="assistant", content="Qual formato você prefere?"),
        ],
        repair=answer(text),
        again=ballot,
    )


@pytest.mark.parametrize(
    "source,text,ballot",
    [
        (SOURCE, REPLY, review()),
        (
            "Consigo pagar cento e quarenta e oito.",
            "Dos R$ 148, restam R$ 8,15 com o ensaio e impressão por R$ 139,85.",
            review(limit_cents=14800, roles=["limit", "balance", "price_within"]),
        ),
    ],
)
def test_explicit_customer_claim_can_supply_the_ceiling_without_rewriting_the_vote(
    monkeypatch, source, text, ballot
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    row, calls = exchange(source, text, ballot)
    assert list(calls) == ["generation", "audit"]
    assert row["final"] == text and row["audit"]["budget"] == ballot["budget"]
    assert [q["total"] for q in row["quote"]] == [13985]


def test_origin_proof_never_overrides_an_audit_veto(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    row, calls = exchange(SOURCE, REPLY, review(issue="O valor pertence a outra pessoa."))
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert not row["final"] and not row.get("quote")


@pytest.mark.parametrize(
    "change",
    [
        dict(current="Mudei para R$ 100."),
        dict(current="Agora consigo 143."),
        dict(current="Agora é R$ 101,5."),
        dict(current="Agora tenho USD 24."),
        dict(current="Agora tenho trinta e cinco euros."),
        dict(later="Agora tenho R$ 77,8."),
        dict(later="Agora só tenho 14 dólares."),
        dict(later="Corrigindo, agora só tenho R$ 125."),
        dict(source="Tenho R$ 127,25 ou R$ 140."),
        dict(source="Eu pago a impressão."),
        dict(role="assistant"),
        dict(ballot=review(origins=())),
        dict(ballot=review(origins=("h0", "h1")), later=SOURCE),
        dict(ballot=review(origins=("h1",))),
        dict(ballot=review(reference="h1")),
        dict(ballot=review(limit_cents=12724), reply=REPLY.replace("12,60", "12,61")),
        dict(ballot=review(basis=[1])),
        dict(ballot=review(roles=["balance", "price_over"])),
        dict(ballot=review() | dict(unverified_money=True)),
        dict(reply=REPLY.replace("139,85", "139,86")),
        dict(reply=REPLY.replace("12,60", "12,59")),
    ],
)
def test_history_is_never_searched_by_amount_and_does_not_replace_arithmetic(change):
    prices = dialogue.calculate(GROUPS, MENU)
    evidence = dict(
        customer=change.get("current", QUESTION),
        h0=dict(role=change.get("role", "user"), content=change.get("source", SOURCE)),
        h1=dict(role="user", content=change.get("later", "Formato quadrado.")),
        calculations=prices,
    )
    ballot = change.get("ballot", review())
    assert dialogue.price_error(
        change.get("reply", REPLY), prices[:1], set(ballot["references"]), ballot, evidence
    )


@pytest.mark.parametrize(
    "text,answer",
    [
        ("E no dia 18/03/2027?", True),
        ("Pode ser 20/4 às 15h?", True),
        ("Agora tenho só um euro.", False),
        ("Agora consigo USD 50", False),
        ("Agora só consigo 110", False),
    ],
)
def test_date_is_not_a_budget_update_but_foreign_amounts_are_not_silent(text, answer):
    from rj_studio_ai.livia_pg.money import amount_free

    assert amount_free(text) is answer
