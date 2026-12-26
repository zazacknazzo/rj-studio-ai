"""Price coverage at the two-Luna boundary. The scripted auditor approves even lies."""

import json

import pytest

from rj_studio_ai.livia_pg.luna import run_turn


def service(name, kind="fixed", **price):
    return dict(
        id=name.lower(), name=name, availability="available", price=dict(kind=kind, **price)
    )


FACTS = {
    "service:corte": service("Corte", cents=9000),
    "service:escova": service("Escova", cents=6500),
    "service:cor": service("Cor", "minimum", cents=12000),
    "service:mega": service("Mega", "range", cents=30000, max_cents=45000),
    "service:luzes": service("Luzes", "evaluation"),
    "service:unhas": service(
        "Unhas",
        "variant",
        variants=[
            dict(id="gel", name="Gel", cents=8500),
            dict(id="fibra", name="Fibra", cents=8500),
        ],
    ),
}


def turn(body, groups, refs, *, msg="Quanto fica o corte?", facts=FACTS, intake=True):
    def call(stage, wire):
        if stage in ("generation", "correction"):
            if not intake:
                return body, None
            return json.dumps(
                dict(valores="total", calculo=groups, pedido=None, message=body)
            ), None
        claims = []
        if refs:
            claims.append(
                dict(
                    category="preço",
                    excerpt=body,
                    references=refs,
                    reason="Aprovação programada",
                    status="supported",
                )
            )
        return json.dumps(dict(company="Lab", version="1", approved=True, claims=claims)), None

    return run_turn(
        company="Lab",
        version="1",
        facts=facts,
        history=[],
        voice={},
        message=msg,
        call=call,
        intake=intake,
    )


@pytest.mark.parametrize(
    "price,groups,refs,expected",
    [
        ("90", [["corte"]], ["service:corte", "price_proof"], "approved"),
        ("99", [["corte"]], ["service:corte", "price_proof"], "review"),
        ("99", [], ["service:corte"], "review"),
        ("99", [], [], "review"),
        ("99", [], ["service:escova"], "review"),
        ("65", [["escova"]], ["service:escova"], "review"),
        ("90", [["corte"]], ["service:escova"], "review"),
    ],
)
def test_empty_or_wrong_proof(price, groups, refs, expected):
    row = turn(f"O corte custa R$ {price}.", groups, refs)
    assert row["status"] == expected, (row["status"], row["final"])
    assert len(row["stages"]) == (2 if expected == "approved" else 4)
    if expected == "review":
        assert row["final"] is None


@pytest.mark.parametrize(
    "body",
    [
        "O corte custa R$90,00.",
        "O corte é R$90. Quer sugerir 1 dia e 2 horários?",
        "Dá noventa reais. Quer que eu confira os horários?",
        "Fica 90 reais.",
        "Pra você, o corte sai por R$ 90 🙂",
        "Noventa reais.",
        "O corte custa noventa.",
        "R$ 90!",
    ],
)
@pytest.mark.parametrize("intake", [True, False])
def test_price_language(body, intake):
    row = turn(body, [["corte"]], ["service:corte"], intake=intake)
    assert row["final"] == body
    assert row["quote"][0]["total"] == 9000


@pytest.mark.parametrize(
    "body",
    [
        "O corte custa noventa e nove reais.",
        "O corte fica noventa reais e vinte centavos.",
        "O corte custa noventa e nove.",
        "O corte custa 99.",
        "O corte é 99.",
        "O corte custa R$ 90,009.",
        "Sai por R$ 99.",
        "Fica R$ 99.",
        "R$99",
        "R$90 ou R$99.",
        "O corte custa R$90 a 99.",
        "Dois cortes por R$ 90.",
        "O corte custa R$ 90 com 10% de desconto.",
    ],
)
def test_price_can_never_be_justified_by_a_customer_budget(body):
    row = turn(body, [], [], msg="Só tenho R$ 99. Quanto custa o corte?")
    assert not row["final"]


@pytest.mark.parametrize(
    "body,ids,allowed",
    [
        ("A cor começa em R$120.", ["cor"], True),
        ("A cor custa R$120.", ["cor"], False),
        ("Mega de R$300 a R$450.", ["mega"], True),
        ("Mega de R$300 a R$460.", ["mega"], False),
        ("Mega de R$300.", ["mega"], False),
        ("Mega, entre trezentos e quatrocentos e cinquenta reais.", ["mega"], True),
        ("Unhas em gel sai por R$85.", ["gel"], True),
        ("Unhas em fibra sai por R$85.", ["gel"], False),
        ("O corte e a escova ficam R$155.", ["corte", "escova"], True),
        ("Os dois cortes ficam R$180.", ["corte", "corte"], True),
        ("Os dois cortes ficam R$90.", ["corte"], False),
        ("O corte fica R$ 90 com 10% de desconto.", ["corte"], False),
        ("O preço das luzes depende de avaliação.", [], True),
        ("Luzes custam R$ 100.", ["luzes"], False),
    ],
)
def test_qualified_prices(body, ids, allowed):
    row = turn(
        body,
        [ids] if ids else [],
        ["price_proof"] if ids and ids != ["luzes"] else ["service:luzes"],
        msg="E esses?",
    )
    assert (row["final"] == body) is allowed


@pytest.mark.parametrize(
    "body",
    [
        "Com o seu limite de R$ 99, como você quer priorizar?",
        "Na outra empresa te passaram R$ 99, entendi.",
    ],
)
def test_customer_comparison_is_not_an_offer(body):
    row = turn(body, [], ["customer"], msg="O outro salão cobra R$99 e é o meu limite.")
    assert row["final"] == body and not row.get("quote")


def test_distinguish_discounted_option_and_its_actual_condition():
    facts = {
        "service:corte": service(
            "Corte",
            "variant",
            variants=[
                dict(id="normal", name="Cartão", cents=9000),
                dict(id="pix", name="Pix", cents=8100, conditions="10% de desconto no Pix"),
            ],
        )
    }
    for body, ok in [
        ("No Pix o corte fica R$ 81, com 10% de desconto.", True),
        ("No Pix o corte fica R$81 com dez por cento de desconto.", True),
        ("O corte custa R$81 no Pix.", True),
        ("O corte custa R$81 no cartão.", False),
        ("O corte custa R$81.", False),
        ("No cartão o corte fica R$ 81, com 10% de desconto.", False),
        ("No Pix o corte fica R$ 81, com 20% de desconto.", False),
    ]:
        row = turn(body, [["pix"]], ["service:corte"], facts=facts)
        assert (row["final"] == body) is ok

    for body, ok in [
        ("R$81 no Pix ou R$90 no cartão.", True),
        ("R$81 no cartão ou R$90 no Pix.", False),
        ("No cartão sai R$90 e no Pix R$81.", True),
        ("O corte fica R$81 no Pix ou R$90 no cartão.", True),
    ]:
        row = turn(body, [["pix"], ["normal"]], ["price_proof"], facts=facts)
        assert (row["final"] == body) is ok


@pytest.mark.parametrize(
    "body, ok",
    [
        ("O corte fica R$90 e a escova R$65.", True),
        ("O corte fica R$65 e a escova R$90.", False),
        ("R$ 90 o corte e R$ 65 a escova.", True),
        ("R$ 65 o corte e R$ 90 a escova.", False),
    ],
)
def test_each_component_has_a_subject(body, ok):
    row = turn(body, [["corte"], ["escova"]], ["service:corte", "service:escova"])
    assert (row["final"] == body) is ok


@pytest.mark.parametrize(
    "body,groups",
    [
        ("O corte e a escova juntos ficam R$ 90.", [["corte"]]),
        ("Corte e escova? Os dois ficam R$ 90.", [["corte"]]),
        ("R$ 65 pelo corte. R$ 90 pela escova.", [["corte"], ["escova"]]),
        ("O corte sai de graça.", []),
        ("99!", []),
        ("O corte, 99.", []),
        ("99 o corte.", []),
        ("Corte noventa e nove.", []),
        ("O corte fica só 99.", []),
        ("Você paga 99.", []),
        ("O corte sai R$90 mais 9 de taxa.", [["corte"]]),
        ("O corte é R$90. Em até 10x sem juros.", [["corte"]]),
        ("Te faço o corte por 99.", []),
        ("Corte 99,00.", []),
        ("O corte fica R$ 90 com dez por cento de desconto.", [["corte"]]),
        ("O corte custa R$ 90 para duas pessoas.", [["corte"]]),
        ("Corte R$90,00, luzes por 99.", [["corte"]]),
        ("Corte fixo a partir de R$90.", [["corte"]]),
        ("O corte sai por R$ 90 e a escova é cortesia.", [["corte"]]),
    ],
)
def test_adversarial_review(body, groups):
    row = turn(body, groups, ["price_proof"] if groups else [])
    assert row["status"] == "review"


@pytest.mark.parametrize(
    "body",
    [
        "O corte demora 40 minutos e a escova, 30.",
        "A gente pode conversar por 5 min?",
        "Não consigo garantir 100% do resultado.",
        "Você prefere sair às 14:30 ou às 15:00?",
        "Uma opção é manter seu comprimento e tirar só as pontas.",
        "Você prefere um período ou dois horários exatos?",
    ],
)
def test_non_monetary_numbers_are_not_offers(body):
    assert turn(body, [], [])["final"] == body


def test_free_is_published_and_value_first_is_allowed():
    body = "O corte é cortesia."
    row = turn(body, [], ["service:corte"], facts={"service:corte": service("Corte", "free")})
    assert row["final"] == body and row["quote"][0]["total"] == 0
    body = "R$ 90 pelo corte. R$ 65 pela escova."
    assert turn(body, [["corte"], ["escova"]], ["price_proof"])["final"] == body
    body = "O corte fica R$ 90 para cada uma."
    assert turn(body, [["corte"]], ["service:corte"])["final"] == body


@pytest.mark.parametrize(
    "body",
    [
        "Consigo em 10x sem juros.",
        "Tem 10% de desconto.",
        "O corte custa R$90 e pode ser em 10x sem juros.",
    ],
)
def test_numeric_payment_terms_require_an_approved_source(body):
    base = ["service:corte"]
    groups = [["corte"]] if "R$" in body else []
    assert turn(body, groups, base)["status"] == "review"
    policy = dict(
        status="approved", category="policy", statement="Em 10x sem juros. Tem 10% de desconto."
    )
    facts = FACTS | {"policy-test": policy}
    row = turn(body, groups, base + ["policy-test"], facts=facts)
    assert row["final"] == body
    if not groups:
        assert not row.get("quote")


@pytest.mark.parametrize("reject_first", [False, True])
def test_budget_recommendations_bind_only_the_offers_to_the_catalog(reject_first):
    first = (
        "Com R$100, eu escolheria a escova por R$65 pra você sair com o cabelo arrumado "
        "pra entrevista e ainda ficar dentro do seu limite. Se o corte for o que mais "
        "importa, ele custa R$90. Qual dos dois te ajudaria mais hoje?"
    )
    second = (
        "Com R$100, eu faria só a escova, que custa R$65, e deixaria o corte pra outra ocasião. "
        "Se o corte for mais importante pra você, ele custa R$90. "
        "O que você queria priorizar pra entrevista?"
    )

    def call(stage, wire):
        if stage in ("generation", "correction"):
            return first if stage == "generation" else second, None
        refs = ["service:escova"]
        if stage == "audit":
            refs.append("customer")
        claims = [
            dict(
                category="preço", excerpt=i, references=keys, reason="Catálogo", status="supported"
            )
            for i, keys in enumerate([refs, ["service:corte"]], 1)
        ]
        approved = not (reject_first and stage == "audit")
        if not approved:
            claims.append(
                dict(
                    category="resultado",
                    excerpt=1,
                    references=["service:escova"],
                    reason="Sem garantia de resultado.",
                    status="unsupported",
                )
            )
        return json.dumps(dict(company="Lab", version="1", claims=claims, approved=approved)), None

    row = run_turn(
        company="Lab",
        version="1",
        facts=FACTS
        | dict(
            agenda_proof=dict(
                kind="ask_time", service="Corte + Escova", needs_day=False, needs_time=True
            )
        ),
        voice={},
        history=[
            dict(role="user", content="Queria corte e escova."),
            dict(role="assistant", content="Os dois ficam R$155."),
        ],
        message="ih. consigo gastar só 100 hoje e tenho uma entrevista, o que vc faria?",
        call=call,
        intake=False,
    )
    assert row["final"] == (second if reject_first else first)
    assert sorted(g["total"] for g in row["quote"]) == [6500, 9000]
    assert len(row["stages"]) == (4 if reject_first else 2)


@pytest.mark.parametrize(
    "question,body,ok",
    [
        ("Tenho R$100.", "Com R$100, eu faria a escova por R$65.", True),
        ("Tenho 100.", "Com R$100, eu faria a escova por R$65.", True),
        ("Tenho 80.", "Com R$100, eu faria a escova por R$65.", False),
        ("Tenho 100 minutos.", "Com R$100, eu faria a escova por R$65.", False),
        ("Tenho 100.", "Com R$100, eu faria a escova por R$99.", False),
        ("Tenho 100.", "Com R$100 de taxa, eu faria a escova por R$65.", False),
        ("Tenho 100.", "A escova custa R$100. Ou R$65.", False),
        ("Tenho 100.", "R$100. A escova custa R$65.", False),
        ("Tenho 100.", "Com R$100, eu faria a escova.", False),
    ],
)
@pytest.mark.parametrize("intake", [True, False])
def test_inferred_budget_cannot_substitute_for_a_price(question, body, ok, intake):
    row = turn(body, [["escova"]], ["service:escova"], msg=question, intake=intake)
    assert (row["final"] == body) is ok
    if ok:
        assert [g["total"] for g in row["quote"]] == [6500]
