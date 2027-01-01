"""Large fictional salon used by sizing tests and the offline volume drill."""

from uuid import uuid4


def catalogue(web, token, count=150, facts=20, characters=130, extras=True):
    current = web.request("business", token)
    services = [
        dict(
            id=f"service-n-{i}",
            name=f"Corte de cabelo {i:03d}",
            category="Cabelos e finalização",
            duration="fixed",
            minutes=45,
            synonyms=f"corte modelo {i:03d},corte salão {i:03d}",
            description="Inclui lavagem e secagem." if extras else "",
            status="active",
            availability="available",
            price=dict(kind="fixed", cents=8500 + i),
        )
        for i in range(count)
    ]
    payload = dict(
        operation=uuid4().hex,
        revision=current["revision"],
        publication=current["publication"],
        details=dict(
            assistant="Lívia",
            autonomy="confirm",
            summary="Cuidados com cabelos.",
            hours="Todos os dias das 9h às 18h.",
            address="Rua do Salão 245",
            fallback="Chame a equipe para verificar.",
        ),
        document=dict(
            services=services,
            personality=dict(
                examples=[
                    dict(
                        customer=f"Olá, queria entender o atendimento {n}.",
                        response="Posso te ajudar. Para qual dia você quer ver os horários?",
                    )
                    for n in range(5)
                ]
            ),
            items=[
                dict(
                    category="policy",
                    topic=f"Cuidados e horários {i:03d}",
                    statement=(
                        "Para atendimentos aos sábados, consulte os horários disponíveis. " * 12
                    )[:characters],
                )
                for i in range(facts)
            ],
        ),
    )
    web.request("business", token, payload)
    return services


def hire(web, user, services, n):
    for i in range(n):
        data = dict(
            op="staff",
            key=uuid4().hex,
            name=f"Profissional {i + 1}",
            start=540,
            end=1080,
            days=list(range(1, 8)),
            skills=[dict(service=s["id"], minutes=s["minutes"]) for s in services],
        )
        web.request("agenda", user, data)
