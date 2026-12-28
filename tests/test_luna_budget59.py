"""A customer's own ceiling can be written out while prices stay in BRL."""

import pytest
from test_luna_review52 import answer, reading, run, service, vote

from rj_studio_ai.livia_pg.money import currency_amounts, source_amounts

MENU = {
    "service:maia": service("maia", "Corte", 9200),
    "service:lua": service("lua", "Hidratação", 7650),
    "service:brisa": service("brisa", "Escova", 4800),
}
REQUEST = (
    "Pra mim, corte e hidratação. Reservei cento e oitenta e três pros dois. "
    "Minha irmã paga a escova dela à parte. Quanto fica pra cada uma?"
)
REPLY = (
    "Seu corte sai por R$ 92 e a hidratação por R$ 76,50. "
    "Cabe no seu limite, são R$ 168,50 no total e sobram R$ 14,50. "
    "A escova da sua irmã custa R$ 48."
)


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def exchange(*, message=REQUEST, text=REPLY, limit=18300, basis=0, ref="customer", history=()):
    check = vote(
        ref,
        "prices",
        claims=[("price", "prices"), ("customer_amount", ref)],
        quoted=[0, 1],
        budget=dict(
            reference=ref,
            limit_cents=limit,
            roles=["price", "price", "price_within", "balance", "price"],
            basis=[basis],
        ),
    )
    return run(
        reading(text, groups=[["maia", "lua"], ["brisa"]], quote_subject="mixed"),
        check,
        message=message,
        facts=MENU,
        history=list(history),
        timestamps=["2026-12-13 11:25"] * len(history),
        repair=answer(text),
        again=check,
    )


@pytest.mark.parametrize("unit", ["", " reais"])
def test_the_same_personal_balance_is_proven_with_or_without_a_written_unit(unit):
    row, calls = exchange(message=REQUEST.replace("três", "três" + unit))
    assert list(calls) == ["generation", "audit"]
    assert row["final"] == REPLY and row["quoted_for"] == "mixed"
    assert [q["total"] for q in row["quote"]] == [16850, 4800]
    assert [item["unit"] for item in row["quote"][0]["items"]] == [9200, 7650]
    assert not row["events"]


@pytest.mark.parametrize(
    "change",
    [
        dict(limit=18400, text=REPLY.replace("14,50", "15,50")),
        dict(text=REPLY.replace("14,50", "14,51")),
        dict(text=REPLY.replace("168,50", "168,49")),
        dict(text=REPLY.replace("76,50", "75,50")),
        dict(text=REPLY.replace("48", "49")),
        dict(basis=1),
        dict(message=REQUEST.replace("cento e oitenta e três", "um pouco")),
        dict(message=REQUEST.replace("três", "três mil")),
        dict(message=REQUEST.replace("três", "três dólares")),
        dict(message=REQUEST + " Ou talvez só cento e quarenta."),
    ],
)
def test_two_favorable_votes_cannot_replace_the_source_prices_or_arithmetic(change):
    row, calls = exchange(**change)
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert not row["final"] and not row.get("quote")


@pytest.mark.parametrize(
    "role,message,approved",
    [
        ("user", "Quanto fica pra cada uma?", True),
        ("assistant", "Quanto fica pra cada uma?", False),
        ("user", "Corrigindo, consigo só cento e sessenta.", False),
    ],
)
def test_only_a_current_customer_source_can_bind_the_ceiling(role, message, approved):
    row, _ = exchange(message=message, ref="h0", history=[dict(role=role, content=REQUEST)])
    assert bool(row["final"]) is approved
    assert bool(row.get("quote")) is approved


@pytest.mark.parametrize(
    "source,expected",
    [
        ("Queria ficar em TRÊS MIL E QUARENTA E TRÊS.", {304300}),
        ("Só tenho quinze.", {1500}),
        ("Posso gastar setenta ou oitenta.", {7000, 8000}),
        ("São duas pessoas. Separei duzentos.", {20000}),
        ("Cento e oitenta minutos.", set()),
        ("Trinta por  cento.", set()),
        ("Cinquenta milhões.", set()),
        ("Sessenta e trinta.", set()),
        ("−quarenta e seis", set()),
    ],
)
def test_bare_cardinals_are_source_evidence_only(source, expected):
    assert source_amounts(source) == expected
    assert currency_amounts(source) == []
