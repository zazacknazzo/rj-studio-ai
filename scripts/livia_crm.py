"""Synthetic, repeatable evaluation installation. No commercial settings or transport."""

import os
import secrets
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import livia_agenda as base
import uvicorn
from fastapi.testclient import TestClient

from rj_studio_ai.livia_pg import agenda, app, assist, cluster, crm, memory, tasks

PORT = 4249
ROOT = Path(__file__).resolve().parents[1] / ".local" / "crm49"
PEOPLE = [
    (
        "Consegue me retornar hoje sobre a manutenção?",
        48,
        "explicit_human_request",
        [
            "Oi, é a Bianca. Queria ver a manutenção das extensões.",
            "Oi, Bianca! Você prefere vir de manhã ou depois do almoço?",
            "Depois do almoço fica melhor pra mim.",
            "Certo, vou passar seu pedido para a equipe.",
        ],
    ),
    (
        "[Foto] Essa é a cor atual. Será que consigo clarear só as pontas?",
        34,
        "human_review_required",
        [
            "Pensei em mudar para um tom mel.",
            "Pode mandar uma foto com luz natural para a equipe avaliar?",
        ],
    ),
    (
        "Qual o valor para fazer mechas no cabelo comprido?",
        21,
        "unavailable_knowledge",
        ["Oi! Queria iluminar o cabelo antes das férias.", "Você tem alguma referência de cor?"],
    ),
    (
        "Quero fazer luzes e levar a Mari pra cortar. Pode ser no mesmo horário?",
        15,
        "human_review_required",
        [],
    ),
    (
        "Consegue conferir meu horário de amanhã? Preciso sair às cinco.",
        9,
        "explicit_human_request",
        [],
    ),
    ("Oi! Queria falar com a recepção, por favor.", 4, "explicit_human_request", []),
    (
        "Quero aquele cabelo de antes do casamento",
        3,
        "human_review_required",
        ["Bom dia! Faz tempo que não vou aí.", "Bom dia! Como podemos te ajudar?"],
    ),
]


def add_shift():
    """Give the second desk operator the same permissions, with separate credentials."""
    with TestClient(
        app.create_app(ROOT, agenda_demo=True), base_url=app.ORIGIN, headers={"Origin": app.ORIGIN}
    ) as client:

        def login(handle):
            user, secret = (ROOT / (handle + ".txt")).read_text().splitlines()
            response = client.post("/api/login", json=dict(email=user, password=secret))
            response.raise_for_status()
            client.headers["Authorization"] = "Bearer " + response.json()["token"]

        login("admin")
        (company,) = client.app.state.pumps
        email, password = "turno@livia.local", secrets.token_urlsafe(24)
        client.post(
            "/api/admin/user",
            json=dict(
                email=email, password=password, role="operator", active=True, company=company
            ),
        ).raise_for_status()
        login("gerencia")
        response = client.get("/api/agenda")
        response.raise_for_status()
        desk = next(
            g
            for g in response.json()["grants"]
            if g["email"] == "recepcao@livia.local" and g["reception"]
        )
        client.post(
            "/api/agenda",
            json=dict(
                op="grant", key=uuid4().hex, email=email, reception=True, rights=desk["rights"]
            ),
        ).raise_for_status()
        with (ROOT / "turno.txt").open("x") as out:
            out.write(email + "\n" + password + "\n")


def populate(store):
    actor = dict(
        email="gerencia@livia.local",
        company=store.channel.removeprefix("simulation-"),
        role="operator",
        operators=["gerencia@livia.local", "recepcao@livia.local", "turno@livia.local"],
    )

    def save(op, **kw):
        return crm.execute(store, actor, dict(op=op, key=uuid4().hex, **kw))["result"]["id"]

    view = agenda.snapshot(store, actor)
    today = date.fromisoformat(view["today"])
    names = {c["name"]: c for c in view["customers"]}
    cards = [names[n] for n in base.NAMES]

    def field(name, kind, purpose, **extra):
        return save(
            "field",
            name=name,
            type=kind,
            purpose=purpose,
            visibility="care",
            ask=True,
            fill=True,
            use=True,
            **extra,
        )

    technique = field(
        "Técnica", "choice", "Método de extensão em uso", options=["Fita", "Queratina", "Microlink"]
    )
    amount = field("Quantidade (g)", "number", "Quantidade em gramas")
    birthday = field("Aniversário", "birthday", "Lembrar o aniversário, se a cliente quiser")
    save(
        "field",
        name="Referência de cor",
        type="text",
        purpose="Consulta da equipe de cor",
        services=["cor", "luzes"],
        visibility="internal",
    )
    for i, (body, minutes, reason, history) in enumerate(PEOPLE):
        ref = assist.seed(store, body, since=minutes, reason=reason, history=history)
        p = cards[i]
        save("link", id=p["id"], version=p["version"], conversation=ref)
    for i, summary in enumerate(
        [
            "Usa extensões de fita e quer conversar sobre a próxima manutenção.",
            "Quer clarear as pontas e enviou uma referência para avaliação.",
            "Busca um tom mais iluminado antes das férias.",
            "Planeja vir com a Mari. Confirmar os dois serviços separadamente.",
            "Precisa sair até as 17h. Conferir a duração antes de mudar a visita.",
            "Pediu para falar com a recepção.",
            "Gostou do penteado da cerimônia. Consultar o atendimento anterior.",
        ]
    ):
        p = cards[i]
        save(
            "profile",
            id=p["id"],
            version=p["version"] + 1,
            summary=summary,
            origin="Indicação" if i == 0 else "WhatsApp",
            note="Separar a cartela de tons antes da visita." if i in (0, 1) else "",
            values={technique: "Fita", amount: "100", birthday: "19/08"} if i == 0 else {},
        )
    for i, service, stage, cents, action, days, objection in [
        (0, "hidratacao", "quoted", 12500, "", 0, ""),
        (1, "luzes", "interest", None, "", 0, ""),
        (7, "progressiva", "quoted", 29000, "", 0, "Precisa conciliar com o trabalho."),
        (8, "gel", "maintenance", None, "Conferir intervalo da manutenção", 0, ""),
        (9, "cor", "requested", None, "Confirmar o tom com a colorista", 1, ""),
        (10, "corte", "quoted", 9500, "", 0, ""),
    ]:
        person = next(
            p for p in crm.snapshot(store, actor)["customers"] if p["id"] == cards[i]["id"]
        )
        old = next((lead for lead in person["leads"] if lead["service"] == service), None)
        same = dict(id=old["id"], version=old["version"]) if old else {}
        save(
            "lead",
            customer=person["id"],
            service=service,
            stage=stage,
            cents=cents,
            action=action,
            due=(today + timedelta(days=days)).isoformat() if action else None,
            objection=objection,
            origin="WhatsApp",
            **same,
        )

    with store._connect() as db:
        book = agenda.Book(store, db, actor, lock=True)
        for i, ago, service in [
            (0, 26, "hidratacao"),
            (0, 92, "corte"),
            (1, 42, "cor"),
            (2, 38, "escova"),
            (6, 150, "penteado"),
            (6, 68, "corte"),
            (7, 70, "corte"),
        ]:
            staff = next(
                s for s in view["staff"] if any(x["service"] == service for x in s["skills"])
            )
            slot = next(x for x in staff["skills"] if x["service"] == service)
            offer = book.services[service]
            day = today - timedelta(days=ago)
            if day.weekday() == 6:
                day -= timedelta(days=1)
            item = dict(
                service=service,
                name=offer["name"],
                staff=staff["id"],
                start=540,
                end=540 + slot["minutes"],
                minutes=slot["minutes"],
                cents=offer["cents"],
                price=offer["price"],
                waitStart=0,
                waitEnd=0,
            )
            visit = uuid4().hex
            book.put(
                "visits",
                visit,
                dict(
                    id=visit,
                    day=day.isoformat(),
                    customer=cards[i]["id"],
                    start=item["start"],
                    end=item["end"],
                    status="done",
                    items=[item],
                    version=1,
                    sender=None,
                    fit=False,
                    note="",
                    origin="Recepção",
                    history=[
                        dict(
                            at=day.isoformat() + "T10:00:00-03:00",
                            actor="Recepção",
                            text="Atendimento finalizado",
                            scope=[staff["id"]],
                        )
                    ],
                ),
            )
            if service == "penteado":
                memory.seed(
                    db,
                    cards[i]["id"],
                    "Penteado de noiva",
                    "Coque baixo com mechas iluminadas para a cerimônia",
                    visit=visit,
                    days_ago=ago,
                )
        for i, title, value in [
            (0, "Horários", "Prefere vir depois do almoço."),
            (0, "Acabamento", "Gosta de ondas largas com movimento natural."),
            (1, "Coloração", "Prefere tons de mel e raiz natural."),
            (2, "Finalização", "Gosta de escova com pontas para fora."),
            (6, "Corte", "Prefere manter o comprimento."),
        ]:
            memory.seed(db, cards[i]["id"], title, value, kind="preference", days_ago=18 + i)
        memory.seed(
            db,
            cards[0]["id"],
            "Cor",
            "Talvez queira experimentar castanho claro.",
            kind="hypothesis",
            allowed=False,
            days_ago=10,
        )
    memory.rebuild(store)
    for i, reason, delta, owner in [
        (11, "Conferir alteração de horário com Helena", -1, "recepcao@livia.local"),
        (12, "Revisar a duração da visita", 0, "turno@livia.local"),
        (13, "Separar a referência de cor", 2, "gerencia@livia.local"),
    ]:
        tasks.snapshot(
            store,
            actor,
            store.view()["chats"],
            tasks.Change(
                op="create",
                key=uuid4().hex,
                customer=cards[i]["id"],
                reason=reason,
                owner=owner,
                due=(today + timedelta(days=delta)).isoformat(),
            ),
        )
    # Include a completed errand so the history is useful on first launch.
    chats = store.view()["chats"]
    tasks.snapshot(
        store,
        actor,
        chats,
        tasks.Change(
            op="create",
            key=uuid4().hex,
            customer=cards[14]["id"],
            reason="Conferir o horário da prova de penteado",
            owner="recepcao@livia.local",
            due=today.isoformat(),
        ),
    )
    row = next(
        t
        for t in tasks.snapshot(store, actor, chats)["items"]
        if t["customer"] == cards[14]["id"] and t["kind"] == "manual"
    )
    tasks.snapshot(
        store,
        actor,
        chats,
        tasks.Change(op="done", key=uuid4().hex, id=row["id"], version=row["version"]),
    )
    (ROOT / "complete").touch()


def run():
    os.umask(0o077)
    if cluster.LOCAL["host"] != "127.0.0.1" or cluster.LOCAL["port"] != 56459:
        raise SystemExit("Use somente a instalação isolada da V2.")
    app.ORIGIN = f"http://127.0.0.1:{PORT}"
    base.ROOT = ROOT
    if not ROOT.exists():
        base.initialize()
    if not (ROOT / "ready").exists():
        raise SystemExit("Base incompleta. Confira o log local.")
    if not (ROOT / "turno.txt").exists():
        add_shift()
    demo = app.create_app(ROOT, agenda_demo=True)
    (pump,) = demo.state.pumps.values()
    if not (ROOT / "complete").exists():
        if (ROOT / "started").exists():
            raise SystemExit("Massa incompleta. Confira o log antes de retomar.")
        (ROOT / "started").touch()
        populate(pump.store)
    (ROOT.parent / "server.pid").write_text(str(os.getpid()))
    uvicorn.run(demo, host="127.0.0.1", port=PORT, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    run()
