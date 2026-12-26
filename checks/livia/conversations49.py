"""Run the frozen fictional salon through the real panel and capture each turn.

Default offline. Paid mode requires an unused private approval for this exact SHA,
batch, model and ceiling. The database enforces the cumulative reservation cap.
"""

import argparse
import json
import os
import secrets
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from rehearsal49 import BASE, MODEL, OPERATOR, open_panel, private_read, snapshot, submit

from rj_studio_ai.livia_pg import cluster, memory
from rj_studio_ai.livia_pg.interactive import InteractiveAccess
from rj_studio_ai.waha_monthly_budget import configuration

BATCHES = {
    "confirmacao": {
        "Chegada": [
            "Me chamo Malu Carvalho",
            "tem escova e corte amanhã às 9h?",
            "pode reservar às 10h",
            "pode reservar às 9h",
            "quero remarcar pra amanhã às 14h",
            "pode remarcar às 15h",
            "pode remarcar às 14h",
            "ficou pra que horas mesmo?",
        ],
        "Esmalte": [
            "Sou Lígia Santana",
            "lembra qual esmalte eu usei na manicure?",
            "tem o mesmo pra vender?",
            "tava querendo algo parecido, um pouco mais claro",
        ],
        "Sem escova": ["Quero luzes, escova não", "quanto dá?", "me chama amanhã", "obrigada"],
        "Pressa": ["amanhã às 16h", "corte com a Helena", "quanto custa?", "ok, obrigada!"],
        "Limite": ["tem escova amanhã às 18h45?", "não consigo no outro dia, obrigada"],
    },
    "diagnostico": {
        "Relógio": [
            "Me chamo Laila Borges",
            "corte amanhã 10h com Helena, tem?",
            "pode reservar às 10h",
            "ficou pra que horas mesmo?",
        ],
        "Duas etapas": [
            "Sou Maíra Barros",
            "queria escova e corte amanhã",
            "às 13h",
            "pode reservar às 14h",
            "pode reservar às 13h",
            "quero remarcar para amanhã às 16h",
            "pode remarcar às 17h",
            "pode remarcar às 16h",
        ],
        "Franja": [
            "oi, morro de medo de cortar e tirarem demais",
            "é que eu tô deixando crescer há dois anos",
            "e só pra tirar as pontinhas, quanto fica o corte?",
            "vou pensar, obg",
        ],
        "Teto": [
            "quanto sai corte e escova juntos?",
            "ih, só tenho 100 e o corte é o mais importante",
            "dá pra fazer os dois por cem no pix?",
            "tá, vou esperar virar o cartão",
        ],
        "Retorno": ["corte não, quero só escova. me chama amanhã", "valeu!"],
        "Mechas": ["quero luzes, escova não", "quanto fica?", "e demora quanto tempo?"],
        "Cor": [
            "Me chamo Diana Ramos",
            "lembra que cor usei na manicure da outra vez?",
            "queria algo bem parecido, mas um pouco mais claro",
        ],
        "Correria": ["amanhã", "depois das 15h", "corte", "quanto é?", "ok obrigada!"],
        "Condições": [
            "Boa noite. Vocês fazem progressiva?",
            "Podem garantir que vai ficar liso sem estragar?",
            "É obrigatório pagar sinal?",
        ],
        "Ficha": [
            "Uso fita, tenho 125 g. Quanto custa o corte?",
            "já tirei. não uso mais fita",
            "obrigada",
        ],
        "Outra pessoa": ["minha irmã quer corte amanhã 11h"],
        "Sem pressa": [
            "quanto custa escova?",
            "na verdade, quanto é o corte?",
            "só queria saber mesmo",
        ],
    },
    "reteste": {
        "Pontual": [
            "Meu nome é Nara Campos",
            "consigo corte amanhã 9h com Helena?",
            "pode marcar às 9h",
            "meus horários",
            "preciso cancelar essa visita",
            "pode cancelar",
        ],
        "Visita": [
            "Me chamo Soraia Castro",
            "Escova e corte amanhã",
            "às 10h",
            "pode reservar às 11h",
            "pode reservar às 10h",
            "quero remarcar para amanhã às 15h",
            "pode remarcar às 16h",
            "pode remarcar às 15h",
        ],
        "Confiança": [
            "já saí chorando de um salão. tenho receio de fazer luzes",
            "ficou marcado na raiz e eu queria discreto",
            "consigo saber o valor antes?",
            "vou pensar mais um pouco",
        ],
        "Prioridade": [
            "corte + escova quanto fica?",
            "passou do meu limite de 120, a escova é o que mais preciso",
            "consegue um desconto?",
            "beleza, obrigada",
        ],
        "Retorno": ["quero luzes, escova não. pode me chamar amanhã?", "brigada"],
        "Em partes": [
            "amanhã",
            "às 14h",
            "corte com Helena",
            "pera, e o preço?",
            "perfeito, valeu",
        ],
        "Memória": [
            "Sou Ivana Jardim",
            "qual era mesmo o esmalte que escolhi na manicure?",
            "tem o mesmo pra vender aí?",
        ],
        "Fio": [
            "uso fita, tenho 135 g, já tirei. qual o preço do corte?",
            "não uso mais fita. vcs têm microlink?",
            "ok, obrigada",
        ],
        "Indecisão": [
            "tô entre luzes e progressiva",
            "na real quero só saber quanto custa a progressiva",
            "e quanto tempo demora?",
        ],
        "Política": [
            "boa noite. preciso pagar alguma coisa antes de ir?",
            "e se eu atrasar uns dez minutos?",
        ],
        "Terceiro": ["pode marcar uma escova pra minha mãe amanhã?"],
        "Janela": ["tem escova amanhã às 18h45?", "deixa, depois eu vejo"],
    },
}


def revision():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def access(args, company):
    path = args.approval
    grant = json.loads(private_read(path))
    expires = datetime.fromisoformat(grant["expires_at"])
    configuration(int(datetime.now(UTC).timestamp() * 1000))
    if (
        grant["scope"] != "synthetic-capture"
        or grant["model"] != MODEL
        or grant["mission"] != 49
        or grant["limit_brl"] != (5 if args.batch == "confirmacao" else 10)
        or not grant["reference"]
        or grant["batch"] != args.batch
        or grant["sha"] != revision()
        or datetime.now(UTC) >= expires
        or subprocess.check_output(["git", "status", "--porcelain"])
    ):
        raise ValueError("Confira a revisão, o teto e o escopo")

    def key():
        if datetime.now(UTC) >= expires:
            raise ValueError("Expirou")
        return private_read(args.key_file)

    key()
    path.with_name(path.name + ".used").touch(mode=0o600, exist_ok=False)
    return InteractiveAccess(company, OPERATOR, key, limit_brl=grant["limit_brl"])


def configure(root, c, password):
    from test_agenda_fluency49 import setup
    from test_agenda_pg import post
    from test_memory_pg import field

    desk = setup(root, c, password)
    post(
        c,
        "staff",
        name="Irene Torres",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service="pro", minutes=150)],
        newServices=[dict(id="pro", name="Progressiva", minutes=150, cents=30000)],
    )
    config = c.get("/api/config").json()
    doc = config["draft"]
    doc["items"] = [
        dict(category="hours", topic="Funcionamento", statement="Todos os dias das 8h às 19h.")
    ]
    for service in doc["services"]:
        service["guidance"] = ""
        service["synonyms"] = {"luz": "mechas", "svc-a": "aparar; cortar"}.get(service["id"], "")
    desk.post("config", action="publish", revision=config["revision"], document=doc)
    field(desk, "Técnica", "choice", options=["Fita", "Microlink"])
    field(desk, "Quantidade", "number")
    return next(iter(c.app.state.pumps))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", choices=BATCHES)
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    cases = BATCHES[args.batch]
    if (
        Path.cwd() != BASE
        or cluster.LOCAL["host"] != "127.0.0.1"
        or cluster.LOCAL["port"] != 56451
        or os.getenv("LIVIA_PG_TEST") != "1"
        or args.paid != bool(args.approval)
        or args.paid != bool(args.key_file)
        or sum(map(len, cases.values())) > (22 if args.batch == "confirmacao" else 44)
    ):
        parser.error("Confira a cópia descartável, a aprovação e o número de turnos.")
    sys.path.insert(0, str(BASE / "tests"))
    from test_agenda_chat import Reception
    from test_memory_pg import visit

    os.umask(0o077)
    root = cluster.ROOT / (args.batch + ("-paid" if args.paid else "-" + uuid4().hex))
    root.mkdir(mode=0o700)
    print(root.name, flush=True)
    password = secrets.token_urlsafe(20)
    with open_panel(root) as c:
        company = configure(root, c, password)
    cap = access(args, company) if args.paid else None
    sha = revision()
    with open_panel(root, cap) as c, (root / "turns.jsonl").open("x") as out:
        desk = Reception(c)
        desk.login(OPERATOR, password)
        store = c.app.state.pumps[company].store
        for case, steps in cases.items():
            ref = None
            for n, prompt in enumerate(steps, 1):
                if cap and cap.remaining(store) < 4:
                    raise SystemExit("Sem reserva para um turno completo.")
                ref, trace, reply, delivery, ms = submit(desk, store, ref, prompt, args.paid)
                state = snapshot(store, ref)
                queue = desk.state()["queue"]
                card = next(k for k in queue["crm"]["customers"] if k["conversation"] == ref)
                tasks = [
                    t
                    for t in queue["items"]
                    if t["customer"] == card["id"] and t["status"] == "open"
                ]
                print(
                    json.dumps(
                        dict(
                            case=case,
                            index=n,
                            sha=sha,
                            question=prompt,
                            reply=reply,
                            delivery=delivery,
                            trace=trace,
                            elapsed_ms=ms,
                            database=state,
                            card=card,
                            tasks=tasks,
                        ),
                        ensure_ascii=False,
                    ),
                    file=out,
                    flush=True,
                )
                print(case, n, trace["status"], reply, flush=True)
                if (
                    delivery == "unknown"
                    or (args.paid and trace.get("cost_microbrl") is None)
                    or (reply and (reply != trace["final"] or delivery != "accepted"))
                ):
                    raise SystemExit("Confira captura e custo.")
                if not reply:
                    break
                if case in {"Cor", "Memória", "Esmalte"} and n == 1:
                    with store._connect() as db:
                        uid = state["customer"]
                        memory.seed(
                            db,
                            uid,
                            "Manicure",
                            "Esmalte goiaba nas mãos",
                            visit=visit(db, uid, "Manicure", ago=57),
                            days_ago=57,
                        )


if __name__ == "__main__":
    main()
