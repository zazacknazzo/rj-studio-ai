"""Publish a fictional salon on a new capture-only panel. No model calls.

Run in a disposable PostgreSQL lab with LIVIA_PG_TEST=1 and PYTHONPATH=src:tests.
Use --sample central, a or b. The samples change names, IDs and publication order.
"""

import argparse
import os
import secrets
from uuid import uuid4

# Slots in these fixture tables denote the same six services across publications.
_SAMPLES = {
    "central": (
        ("unha-m", "unha-p", "tesoura", "escova", "luzes", "hidrata"),
        ("Manicure", "Pedicure", "Corte", "Escova", "Luzes", "Hidratação"),
        ("Lia Paiva", "Nara Freitas"),
        (0, 1, 2, 3, 4, 5),
    ),
    "a": (
        ("n49", "v27", "p83", "b16", "x51", "g28"),
        (
            "Manicure clássica",
            "Pedicure tradicional",
            "Corte de cabelo",
            "Escova modelada",
            "Mechas iluminadas",
            "Hidratação profunda",
        ),
        ("Mirela Cruz", "Cecília Prado"),
        (4, 1, 5, 3, 0, 2),
    ),
    "b": (
        ("f63", "k32", "d48", "z79", "q18", "w95"),
        (
            "Cuidados das mãos",
            "Cuidados dos pés",
            "Corte personalizado",
            "Finalização com escova",
            "Iluminação com mechas",
            "Banho de hidratação",
        ),
        ("Olívia Nunes", "Rosa Mendes"),
        (3, 2, 0, 4, 5, 1),
    ),
}


def publication(sample):
    """Build the same commercial terms with independent reference sets and no aliases."""
    ids, names, staff, order = _SAMPLES[sample]

    def item(pos, minutes, price, **terms):
        return dict(
            id=ids[pos],
            name=names[pos],
            status="active",
            availability="consult" if price["kind"] == "evaluation" else "available",
            duration="fixed" if minutes else "variable",
            minutes=minutes,
            price=price,
            **terms,
        )

    lengths = [
        dict(id=ids[3] + "-1", name="Até os ombros", cents=6000),
        dict(id=ids[3] + "-2", name="Abaixo dos ombros", cents=8500),
    ]
    services = [
        item(0, 30, dict(kind="fixed", cents=4000), inclusions="Esmaltação comum das mãos."),
        item(1, 45, dict(kind="fixed", cents=5000), inclusions="Esmaltação comum dos pés."),
        item(
            2,
            45,
            dict(kind="fixed", cents=9500),
            inclusions="Lavagem.",
            exclusions="Escova.",
            guidance="É possível combinar o comprimento com a profissional antes de cortar.",
        ),
        item(3, None, dict(kind="variant", variants=lengths), inclusions="Lavagem."),
        item(
            4,
            None,
            dict(kind="evaluation"),
            conditions="Valor e duração definidos na avaliação presencial.",
            guidance="A profissional considera a cor atual, o histórico químico e o tom desejado.",
        ),
        item(
            5,
            30,
            dict(kind="minimum", cents=7500),
            conditions="O valor final depende do volume de cabelo.",
            exclusions="Escova.",
        ),
    ]
    team = [
        (staff[0], [(ids[0], 30), (ids[1], 45)]),
        (
            staff[1],
            [
                (ids[2], 45),
                (ids[3] + ":" + lengths[0]["id"], 45),
                (ids[3] + ":" + lengths[1]["id"], 60),
                (ids[5], 30),
            ],
        ),
    ]
    return [services[i] for i in order], team


def configure(root, c, password, sample="central"):
    from rehearsal49 import OPERATOR
    from test_agenda_chat import Reception
    from test_agenda_pg import post
    from test_memory_pg import field
    from test_pg_catalog import VOICE

    from rj_studio_ai.livia_pg import agenda, cluster

    services, team = publication(sample)
    if cluster.LOCAL["host"] != "127.0.0.1" or c.app.state.pumps:
        raise ValueError("Use um laboratório local vazio.")
    desk = Reception(c)
    desk.login(*(root / "admin.txt").read_text().splitlines())
    desk.post(
        "admin/company", name="RJ Studio · demonstração", limit=200, paused=False, summary=True
    )
    (key,) = c.app.state.pumps
    store = c.app.state.pumps[key].store
    if not store.agenda_demo or store.interactive or store.channel != "simulation-" + key:
        raise ValueError("Use somente captura local sem provedor.")
    desk.post(
        "admin/user", email=OPERATOR, password=password, role="operator", company=key, active=True
    )
    agenda.manager(store, OPERATOR)
    desk.login(OPERATOR, password)
    hours = dict(category="hours", topic="Funcionamento", statement="Todos os dias das 8h às 19h.")
    desk.post(
        "config",
        action="publish",
        revision=1,
        document=dict(personality=VOICE, items=[hours], services=services),
    )
    for name, skills in team:
        post(
            c,
            "staff",
            name=name,
            start=480,
            end=1140,
            days=list(range(1, 8)),
            skills=[dict(service=ref, minutes=duration) for ref, duration in skills],
        )
    field(desk, "Técnica", "choice", options=["Fita", "Microlink", "Queratina"])
    field(desk, "Quantidade", "number")
    return key


def main():
    from rehearsal49 import OPERATOR, open_panel
    from test_agenda_chat import Reception

    from rj_studio_ai.livia_pg import cluster

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", default="central", choices=_SAMPLES)
    args = parser.parse_args()
    if os.getenv("LIVIA_PG_TEST") != "1" or cluster.LOCAL["host"] != "127.0.0.1":
        parser.error("Use apenas PostgreSQL descartável em loopback.")
    root = cluster.ROOT / ("catalog52-" + uuid4().hex)
    password = secrets.token_urlsafe(20)
    with open_panel(root) as c:
        key = configure(root, c, password, args.sample)
    with open_panel(root) as c:
        desk = Reception(c)
        desk.login(OPERATOR, password)
        state = desk.agenda()
        store = c.app.state.pumps[key].store
        print(
            args.sample, len(store.profile.snapshot()["catalog"]), len(state["staff"]), store.used
        )


if __name__ == "__main__":
    main()
