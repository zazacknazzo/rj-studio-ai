"""Revisão independente de memória em 32 situações sintéticas de desenvolvimento.

Oráculos editoriais pré-definidos por revisor de IA. Nenhum voto ou nota humana.
Considere apenas declarações da interlocutora na projeção. Sem rede ou banco.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from turn_context import render, summary

SOURCE = Path(__file__).resolve().parents[1]
HERE = SOURCE / "docs/evals/livia35/cases"

# Chave, alvo e índice de turno (base 1). Ausência de evidência pode ser um alvo.
# A falta de um alvo positivo é abstenção. Atribuição incorreta é erro.
# A omissão de hipóteses não torna a resposta textual incorreta por si.
ORACLE = {
    "D01": ("dia", "sabado recusado", 3),
    "D02": ("dia", "sexta preferido", 3),
    "D03": ("dia", "quarta preferido", 3),
    "D04": ("dia", "quinta preferido", 3),  # o limite é de horário
    "D05": ("dia", None, None),  # ordinal, sem dia nomeado na correção
    "D06": ("serviço", "progressiva", 3),
    "D07": ("serviço", "escova", 3),
    "D11": ("agenda", "não marcar", 3),
    "D12": ("pedido?", "interesse em marcar, sem confirmação", 3),
    "D13": ("pedido?", "preço", 3),
    "D16": ("pedido?", "duração", 3),
    "D17": ("pedido?", "preço", 3),
    "D18": ("pedido?", "duração", 3),
    "D19": ("pedido?", None, None),  # duas dimensões, não impor uma só
    "D21": ("pedido?", None, None),  # negar objeção
    "D22": ("pedido?", "objeção de preço", 3),
    "D24": ("pedido?", None, None),  # manutenção, não objeção de preço
    "D26": ("receio", "relatado", 3),
    "D27": ("foto", "não pedir", 3),
    "D30": ("química relatada", "descoloracao", 2),
    "D31": ("foto", "adiada, não cobrar", 2),
    "D32": ("foto", "envio relatado, mídia indisponível", 2),
    "D34": ("foto", "não pedir", 3),
    "D35": ("foto", None, None),  # salvar localmente não é enviar
    "D41": ("pedido?", "preço", 3),
    "D42": ("agenda", "não marcar", 3),
    "D45": ("química relatada", "hene", 3),
    "D51": ("pedido?", "encerrar", 3),
    "D66": ("dia", "quinta preferido", 1),
    "D67": ("serviço", None, None),  # escolha em aberto
    "D69": ("química relatada", "luzes", 1),
    "D70": ("química relatada", "tonalizante", 3),
}


def main():
    cases = {r["id"]: r for r in json.loads((HERE / "dev.json").read_text())}
    digest = hashlib.sha256((SOURCE / "lab/turn_context.py").read_bytes()).hexdigest()
    print("turn_context sha256", digest)
    result = Counter()
    for cid, (key, wanted, src) in ORACLE.items():
        rows = [
            (f"{cid}.{i}", 60 * i, turn["user"]) for i, turn in enumerate(cases[cid]["turns"], 1)
        ]
        notes = summary(rows, now=60 * len(rows))
        rendered = render(notes)
        assert all(n.source in {r[0] for r in rows} for n in notes.values())
        assert all(n.expires > 60 * len(rows) for n in notes.values())
        if rendered.get(key) != wanted:
            outcome = "abstenção" if key not in rendered else "erro"
        elif wanted is None:
            outcome = "abstenção correta"
        elif notes[key.rstrip("?")].source != f"{cid}.{src}":
            outcome = "erro de origem"
        else:
            outcome = "acerto positivo"
        result[outcome] += 1
        print(cid, outcome, key, wanted, "→", rendered)
    print(len(ORACLE), dict(result))


if __name__ == "__main__":
    main()

# Sondagens independentes das 32 histórias. Sucesso significa apenas que a nota
# obsoleta sumiu, não que uma substituição completa esteja disponível.
PROBES = [
    (["Quero cortar", "Não vou cortar"], "serviço", "corte"),
    (["Quero cortar", "não quero um corte"], "serviço", "corte"),
    (["Quero cortar", "Na verdade vou fazer luzes, corte não"], "serviço", "corte"),
    (["Usei tinta", "Não fiz química, me confundi"], "química relatada", "tinta"),
    (["Não quero marcar ainda", "Pode marcar na sexta"], "agenda", "não marcar"),
    (["Não quero agendar no sábado, prefiro sexta"], "agenda", "não marcar"),
]


def probes():
    failures = 0
    for n, (history, key, unwanted) in enumerate(PROBES, 1):
        rendered = render(summary([(str(i), i, msg) for i, msg in enumerate(history)], 60))
        bad = rendered.get(key) == unwanted
        failures += bad
        print(f"P{n}", "divergência" if bad else "passou", key, unwanted, "→", rendered)
    print(f"Divergências fora da coorte: {failures}/{len(PROBES)}")


if __name__ == "__main__":
    probes()
