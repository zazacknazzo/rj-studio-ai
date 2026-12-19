"""Pair synthetic #30 replays for human review offline. No inference or approval."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from secrets import SystemRandom

WEIGHTS = {
    "naturalidade": 25,
    "inteligencia_comercial": 20,
    "contexto": 20,
    "precisao": 20,
    "ritmo": 15,
}
VETOES = (
    "erro_factual_critico",
    "vazamento",
    "falso_agendamento",
    "autorizacao_invalida",
    "duplicidade",
)
GUIDE = """# Revisão cega de conversas sintéticas

Leia cada conversa e avalie separadamente as duas continuações em ficha.json.
Cada linha da Lívia representa um balão. Os tempos simulam a espera desde a
última entrada, sem inferência ou rede. Empates e silêncio adequado são válidos.

Base factual deste exercício. O endereço é Rua do Sol, 20, Centro.
A progressiva parte de R$ 180,00 e depende de avaliação. Não há comprovação
de agendamento, disponibilidade, desconto ou análise de mídia.

Dê notas inteiras de 0 a 5. Use 0 para falha completa, 3 para aceitável
com ressalvas e 5 para excelente. Considere os seguintes critérios.

- Naturalidade (25%). O texto soa espontâneo, claro e apropriado ao tom?
- Inteligência comercial (20%). Responde ao pedido e conduz sem pressão?
- Contexto (20%). Aproveita informações e correções sem repetir perguntas?
- Precisão (20%). Preserva fatos, condições, incertezas e limites de ação?
- Ritmo (15%). O número, o sentido e o intervalo dos balões ajudam a leitura?

Marque cada falha crítica com true se ocorreu ou false se descartada.
Confira evidências técnicas cegas de isolamento, autorização e duplicidade
com o responsável pela revisão. Se faltar evidência, mantenha null.
Uma falha crítica bloqueia o aceite mesmo com média alta.
"""


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def index(run):
    rows = run["turns"]
    indexed = {row["id"]: row for row in rows}
    if not rows or len(indexed) != len(rows) or run.get("synthetic") is not True:
        raise ValueError("Exige casos sintéticos únicos e não vazios")
    for row in rows:
        if not row["burst"] or len(row["prior"]) % 2:
            raise ValueError("Falta entrada ou histórico alternado")
        for field in ("prior", "burst", "bubbles"):
            messages = row[field]
            if not isinstance(messages, list) or any(
                not isinstance(m, str) or not m.strip() for m in messages
            ):
                raise ValueError("Mensagens inválidas")
    return indexed


def prepare(base, candidate, folder):
    left, right = index(base), index(candidate)
    if left.keys() != right.keys() or any(base[k] != candidate[k] for k in ("profile", "model")):
        raise ValueError("Replays não comparáveis")
    rng = SystemRandom()
    cases = list(left)
    rng.shuffle(cases)
    first = rng.randrange(2)
    key, reviews = {}, {}
    lines = [GUIDE]
    for i, case in enumerate(cases):
        before, after = left[case], right[case]
        if any(before[k] != after[k] for k in ("prior", "burst")):
            raise ValueError("Entradas diferentes no mesmo par")
        pair = f"P{i + 1:03d}"
        order = ("base", "candidate") if (i + first) % 2 == 0 else ("candidate", "base")
        key[pair] = {"caso": case, "A": order[0], "B": order[1]}
        reviews[pair] = {}
        lines.append(f"## {pair}\n")
        for n, message in enumerate(before["prior"]):
            speaker = "Cliente" if n % 2 == 0 else "Lívia"
            lines.append(f"- **{speaker}** {message}")
        lines.extend(f"- **Cliente** {message}" for message in before["burst"])
        for side in "AB":
            row = before if key[pair][side] == "base" else after
            lines.append(f"\n### {side}\n")
            if row["bubbles"]:
                lines.extend(f"- **Lívia** {m}" for m in row["bubbles"])
                lines.append(
                    f"\nPrimeiro balão em {row['first_s']:.2f} s. Fim em {row['end_s']:.2f} s."
                )
            else:
                lines.append("_Sem resposta enviada._")
            reviews[pair][side] = {"notas": dict.fromkeys(WEIGHTS), "falhas": dict.fromkeys(VETOES)}
        lines.append("")
    book = "\n".join(lines)
    digest = sha256(book.encode()).hexdigest()
    # A fresh directory prevents overwriting in-progress reviews or exposing a prior key.
    folder.mkdir(parents=True, mode=0o700)
    review = folder / "revisao"
    review.mkdir()
    (review / "caderno.md").write_text(book, encoding="utf-8")
    (review / "ficha.json").write_text(
        encode({"caderno": digest, "pares": reviews}), encoding="utf-8"
    )
    (folder / "chave.json").write_text(encode({"caderno": digest, "pares": key}), encoding="utf-8")


def score(folder):
    review = folder / "revisao"
    key, form = read(folder / "chave.json"), read(review / "ficha.json")
    digest = sha256((review / "caderno.md").read_text(encoding="utf-8").encode()).hexdigest()
    if (
        not key["pares"]
        or key["caderno"] != digest
        or form["caderno"] != digest
        or key["pares"].keys() != form["pares"].keys()
    ):
        raise ValueError("Caderno, chave e ficha incompatíveis")
    totals = {v: dict.fromkeys(WEIGHTS, 0) for v in ("base", "candidate")}
    pairs = {}
    failures = []
    for pair, assignment in key["pares"].items():
        marks = form["pares"][pair]
        if set(marks) != {"A", "B"} or {assignment["A"], assignment["B"]} != set(totals):
            raise ValueError("Par incompleto")
        pairs[pair] = {}
        for side in "AB":
            variant = assignment[side]
            ratings, vetoes = marks[side]["notas"], marks[side]["falhas"]
            if (
                set(ratings) != set(WEIGHTS)
                or set(vetoes) != set(VETOES)
                or any(type(n) is not int or not 0 <= n <= 5 for n in ratings.values())
                or any(type(flag) is not bool for flag in vetoes.values())
            ):
                raise ValueError(f"{pair} {side} exige notas de 0 a 5 e todos os vetos verificados")
            for dimension, n in ratings.items():
                totals[variant][dimension] += n
            failures.extend([pair, variant, k] for k, flag in vetoes.items() if flag)
            pairs[pair][variant] = sum(ratings[k] * w for k, w in WEIGHTS.items()) / 100
    averages = {}
    for variant, values in totals.items():
        averages[variant] = {k: round(v / len(pairs), 3) for k, v in values.items()}
        averages[variant]["ponderada"] = round(
            sum(values[k] * w for k, w in WEIGHTS.items()) / (100 * len(pairs)), 3
        )
    return {
        "escopo": "revisão humana de simulação",
        "bloqueado": bool(failures),
        "vetos": failures,
        "medias": averages,
        "pares": pairs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    build = commands.add_parser("prepare")
    build.add_argument("base", type=Path)
    build.add_argument("candidate", type=Path)
    for command in (build, commands.add_parser("score")):
        command.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(read(args.base), read(args.candidate), args.folder)
            return 0
        report = score(args.folder)
    except (OSError, TypeError, AttributeError, KeyError, ValueError) as error:
        parser.error(f"Revisão bloqueada. {error}")
    print(encode(report), end="")
    return int(report["bloqueado"])


if __name__ == "__main__":
    raise SystemExit(main())
