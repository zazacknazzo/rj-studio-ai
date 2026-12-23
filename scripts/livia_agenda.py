"""Dedicated synthetic installation, never start the carrier or a paid model."""

import json
import os
import secrets
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import uvicorn
from fastapi.testclient import TestClient

from rj_studio_ai.livia_pg import agenda, app, cluster

ROOT = Path.home() / "Library/Application Support/Livia-Agenda-46/agenda-46"
PORT = 4246
MENU = [
    ("corte", "Corte", 30, 95),
    ("pedicure", "Pedicure", 45, 55),
    ("progressiva", "Progressiva", 150, 290),
    ("escova", "Escova", 45, 85),
    ("hidratacao", "Hidratação", 60, 125),
    ("manicure", "Manicure", 45, 48),
    ("esmalte", "Esmaltação", 15, 22),
    ("gel", "Banho de gel", 90, 125),
    ("cor", "Coloração", 90, 180),
    ("luzes", "Mechas", 120, 320),
    ("design", "Design de sobrancelhas", 30, 48),
    ("cilios", "Lifting de cílios", 60, 130),
    ("make", "Maquiagem", 75, 190),
    ("buco", "Buço", 15, 25),
    ("barba", "Barba", 30, 52),
    ("penteado", "Penteado", 60, 135),
]
PEOPLE = [
    ("Helena Lima", "Cabeleireira", "corte progressiva hidratacao escova cor luzes", 720),
    ("Bruna Rocha", "Manicure", "pedicure manicure esmalte gel", 735),
    ("Caio Alves", "Cabeleireiro", "corte escova cor barba penteado luzes hidratacao", 690),
    ("Nina Dias", "Nail designer", "manicure pedicure esmalte gel", 720),
    ("Laura Costa", "Esteticista", "design cilios make buco", 750),
]
NAMES = [
    "Bianca Ribeiro",
    "Carolina Martins",
    "Fernanda Campos",
    "Luísa Azevedo",
    "Renata Dias",
    "Isabela Vieira",
    "Luciana Pires",
    "Rafaela Mendes",
    "Elisa Castro",
    "Ana Beatriz de Oliveira Nascimento",
    "Julia França",
    "Gabriela Prado",
    "Cíntia Moura",
    "Pedro Moraes",
    "Aline Carvalho",
    "Lara Lima",
    "Camila Freire",
    "Joana Batista",
    "Paula Torres",
    "Brenda Costa",
    "Sabrina Pinto",
    "Letícia Fonseca",
    "Amanda Paiva",
    "Denise Alves",
    "Lia Batista",
    "Diana Cunha",
    "Marcela Sales",
    "Gabriela Prado",
    "Roberta Dias",
    "Lígia Alves",
    "Lorena Castro",
    "Júlia Melo",
    "Bárbara Martins",
    "Giovana Prado",
    "Eduarda Vaz",
    "Clarice Lima",
    "Taís Rosa",
    "Sofia Silva",
    "Nara Gama",
    "Bia Fontes",
    "Clara Cruz",
    "Maria Clara",
    "Ana Souza",
    "Marina Duarte",
    "Beatriz Ribeiro",
]
# Leave Helena free 13:00–16:00 and Bruna 14:00–14:45 for the acceptance walkthrough.
BOOKINGS = [
    "480:corte 525:cor 630:escova 960:hidratacao 1050:corte",
    "495:manicure 540:esmalte 570:pedicure 645:gel 795:manicure 900:pedicure 990:gel",
    "480:hidratacao 555:corte 615:penteado 765:escova 840:cor 975:barba 1035:corte",
    "480:gel 600:manicure 660:pedicure 810:esmalte 855:gel 975:pedicure 1050:manicure",
    "510:design 540:buco 585:cilios 675:make 840:design 915:make 1005:cilios",
]


def seed(client, post):
    def add(op, **kw):
        return post("agenda", op=op, key=uuid4().hex, **kw)["result"]["id"]

    staff = []
    for name, title, skills, lunch in PEOPLE:
        staff.append(
            add(
                "staff",
                name=name,
                title=title,
                start=480,
                end=1140,
                days=[1, 2, 3, 4, 5, 6],
                breaks=[dict(start=lunch, end=lunch + 60)],
                skills=[
                    dict(service=k, minutes=mins) for k, _, mins, _ in MENU if k in skills.split()
                ],
            )
        )
    post(
        "agenda",
        op="pairs",
        key=uuid4().hex,
        version=1,
        pairs=[["progressiva", "pedicure"], ["corte", "esmalte"]],
    )
    customers = [
        add(
            "customer",
            name=n,
            phone=f"(00) 90000-{idx:04}",
            preferences="Prefere horários depois do almoço." if idx % 3 == 0 else "",
        )
        for idx, n in enumerate(NAMES)
    ]
    state = client.get("/api/agenda").json()
    today = date.fromisoformat(state["today"])
    day = today + timedelta(days=1)
    if day.weekday() == 6:
        day += timedelta(days=1)
    (ROOT / "day").write_text(day.isoformat())

    def visit(d, c, st, *parts):
        add(
            "visit",
            day=d.isoformat(),
            customer=customers[c],
            status=st,
            items=[dict(staff=staff[i], service=s, start=t) for i, s, t in parts],
            note="",
        )

    n = 0
    for i, row in enumerate(BOOKINGS):
        for booking in row.split():
            stamp, s = booking.split(":")
            t = int(stamp)
            status = [
                "confirmed",
                "booked",
                "pending",
                "confirmed",
                "confirmed",
                "booked",
                "confirmed",
            ][n % 7]
            visit(day, n, status, (i, s, t))
            if today.weekday() != 6 and t > state["now"] + 15:
                visit(today, n, status, (i, s, t))
            n += 1
    visit(day, 36, "confirmed", (0, "corte", 1080), (1, "esmalte", 1095))
    add("block", day=day.isoformat(), staff=staff[3], start=570, end=600, reason="Pausa")
    add("block", day=day.isoformat(), staff=staff[4], start=870, end=915, reason="Reunião")

    visit(day + timedelta(days=7), 43, "confirmed", (0, "progressiva", 810), (1, "pedicure", 840))
    for j in (1, 2, 3, 4, 5, 6):
        d = day + timedelta(days=j)
        if d.weekday() != 6:
            visit(d, 38, "confirmed", (0, "progressiva", 810), (1, "pedicure", 840))
            visit(d, j, "pending", (2, "corte", 600))
    for handle in ("leitura", "helena", "recepcao"):
        add(
            "grant",
            email=handle + "@livia.local",
            reception=handle == "recepcao",
            home=staff[0] if handle == "helena" else None,
            rights=[
                dict(
                    staff=k,
                    read=True,
                    write=handle != "leitura",
                    block=handle == "helena",
                    fit=False,
                )
                for k in (staff[:1] if handle == "helena" else staff)
            ],
        )


def initialize():
    with TestClient(
        app.create_app(ROOT, agenda_demo=True), base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}
    ) as c:

        def post(path, **values):
            response = c.post("/api/" + path, json=values)
            if not response.is_success:
                raise RuntimeError(path, response.status_code, response.json().get("detail"))
            return response.json()

        def login(email, password):
            c.headers["Authorization"] = (
                "Bearer " + post("login", email=email, password=password)["token"]
            )

        login(*(ROOT / "admin.txt").read_text().splitlines())
        post("admin/company", name="RJ Studio · Teste", limit=10000, paused=False, summary=True)
        key = next(iter(c.app.state.pumps))
        for handle in ("gerencia", "leitura", "helena", "recepcao"):
            email = handle + "@livia.local"
            password = secrets.token_urlsafe(24)
            post(
                "admin/user",
                email=email,
                password=password,
                role="reader" if handle == "leitura" else "operator",
                active=True,
                company=key,
            )
            (ROOT / (handle + ".txt")).write_text(email + "\n" + password + "\n")
        agenda.manager(c.app.state.pumps[key].store, "gerencia@livia.local")
        login(*(ROOT / "gerencia.txt").read_text().splitlines())
        services = [
            dict(
                id=k,
                name=name,
                duration="fixed",
                minutes=m,
                status="active",
                availability="available",
                price=dict(kind="fixed", cents=v * 100),
            )
            for k, name, m, v in MENU
        ]
        voice = json.loads(Path("knowledge/rj-studio-c.json").read_text())
        post(
            "config",
            action="publish",
            revision=1,
            document=dict(personality=voice, items=[], services=services),
        )
        seed(c, post)
        (ROOT / "ready").touch()


if __name__ == "__main__":
    os.umask(0o077)
    if cluster.LOCAL["host"] != "127.0.0.1" or cluster.LOCAL["port"] != 56447:
        raise SystemExit("Exige cluster local separado em 56447.")
    app.ORIGIN = f"http://127.0.0.1:{PORT}"
    if not ROOT.exists():
        initialize()
    if not (ROOT / "ready").exists():
        raise SystemExit("Inicialização incompleta. Preserve a pasta e confira o diagnóstico.")
    demo = app.create_app(ROOT, agenda_demo=True)
    if not demo.state.pumps:
        raise SystemExit("Empresa indisponível. Verifique o banco e a pasta privada do Mac.")
    (ROOT.parent / "server.pid").write_text(str(os.getpid()))
    uvicorn.run(
        demo,
        host="127.0.0.1",
        port=PORT,
        access_log=False,
        proxy_headers=False,
    )
