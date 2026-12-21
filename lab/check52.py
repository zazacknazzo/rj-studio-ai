"""Capture the baseline failure *before* changing the input. No API."""

import interests

START = "quero fazer luzes"
PROBES = [
    ("de quanto em quanto tempo retoca?", "periodicidade"),
    ("até quanto dá pra clarear sem estragar?", "risco"),
    ("qto fica?", "preço"),
    ("e sai qnt?", "preço"),
    ("desisti das luzes", "cancelamento"),
    ("deixa as luzes pra lá", "cancelamento"),
    ("esquece, vou fazer só escova", "substituição"),
]
FAMILY = [
    "quero fazer luzes e corte, talvez escova",
    "a escova eu não quero mais",
    "quanto fica só o corte?",
    "o corte é pra minha mãe",
]


def projection(lines):
    return interests.project([(str(i), i, t) for i, t in enumerate(lines)], 100)


if __name__ == "__main__":
    for question, goal in PROBES:
        v = projection([START, question])
        print(goal, v.price, v.confirmed, v.optional)
    for n in range(1, 5):
        v = projection(FAMILY[:n])
        print(n, v.confirmed, v.optional, v.targets)
