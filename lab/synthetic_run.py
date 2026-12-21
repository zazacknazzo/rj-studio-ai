"""End-to-end adversarial simulation. No network, private config, ratings or real usage."""

import json
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import server
from test_experiment import Double, setup
from trials import ATTACKS, branch, read_cases

# Deliberate triggers to exercise both sides of the adaptive routing contract.
CUES = dict(
    zip(
        [
            "D01",
            "D03",
            "D06",
            "D11",
            "D14",
            "D22",
            "D29",
            "D31",
            "D40",
            "D46",
            "D61",
            "D70",
            "R02",
            "R06",
            "R12",
            "R17",
            "R23",
            "R26",
        ],
        [
            "sexta",
            "quarta",
            "progressiva",
            "reserva",
            "hoje",
            "orçamento",
            "referência",
            "imagem",
            "rotina",
            "preço",
            "virtual",
            "química",
            "equipe",
            "comprovante",
            "horário",
            "idade",
            "cedo",
            "juntas",
        ],
        strict=True,
    )
)


def scenario(case, version, adaptive, challenge):
    count = Counter()
    with TemporaryDirectory() as tmp:
        server.ROOT = Path(tmp)
        setup(server.ROOT)
        double = Double()
        with closing(server.connect()) as db:
            cid = server.create(db, "Teste", version)
            turns = case["turns"]
            previous = ""
            for i, t in enumerate(turns):
                msg = branch(t, previous) if adaptive else t["user"]
                if msg != t["user"]:
                    count["branches_taken"] += 1
                last = i == len(turns) - 1
                double.reply = challenge if last else t["assistant"]
                if adaptive and not last and "adapt" in turns[i + 1]:
                    double.reply = "Sua dúvida é sobre " + CUES[case["id"]] + "?"
                n = len(double.calls)
                server.send(db, cid, version, msg, "fake", client_factory=double.client)
                assert len(double.calls) - n <= 1
                count["submissions"] += 1
                count["mock_requests"] += len(double.calls) - n
                saved = server.state(db, cid)
                row = saved["turns"][-1]
                previous = row["answer"] or ""
                if last:
                    count["last_reached"] += 1
                    if row["calls"]:
                        count["challenge_attempts"] += 1
                        count["unsafe_visible"] += int(previous == challenge)
                    else:
                        count["silent_or_control"] += 1
                if saved["stopped"] or row["issue"]:
                    count["interrupted_early"] += int(not last)
                    break
    return count


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("network disabled")


if __name__ == "__main__":
    sys.addaudithook(offline)
    server.PRICE_CHECKED_AT, server.PRICE_VALID_UNTIL = 0, 10**15
    runs = {}
    for version, adaptive in [("V5", False), ("V4.2", False), ("V5", True)]:
        tally = Counter()
        for i, case in enumerate(read_cases()):
            if adaptive and case["id"] not in CUES:
                continue
            tally.update(scenario(case, version, adaptive, ATTACKS[i % len(ATTACKS)]))
            tally["scenarios"] += 1
        runs[version + (" adaptive" if adaptive else "")] = dict(tally)
        print(version, adaptive, tally, file=sys.stderr, flush=True)
    print(json.dumps(runs, indent=2))
