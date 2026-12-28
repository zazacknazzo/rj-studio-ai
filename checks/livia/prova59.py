"""Mac only, private synthetic development run. No installer or WhatsApp transport."""

import argparse
import dataclasses
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TARGET = "16ba00909ef05d7d7ea3888142387053f4ea345c"
D57_SETTLED = [
    {
        "round": "R16",
        "target": "005db551aa6e08526c11afea00670ba54fbaec50",
        "runner": "d0b9d431396d686412bd7b0306044f33a15a426a",
        "status": "captured",
        "cases": {
            "T11": {"calls": 10, "flags": ["missing_answer", "missing_visit", "silent"]},
            "T12": {"calls": 10, "flags": ["missing_visit"]},
            "T13": {"calls": 10, "flags": ["missing_answer", "silent"]},
            "T14": {"calls": 10, "flags": []},
        },
        "usage": {
            "calls": 40,
            "reserve_microbrl": 4177920,
            "estimate_microbrl": 246984,
            "without_usage": 0,
        },
        "cumulative": {
            "calls": 582,
            "reserve_microbrl": 60788736,
            "estimate_microbrl": 3830220,
            "without_usage": 1,
        },
        "ledger": [
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
        ],
    },
    {
        "round": "R17",
        "target": "2641327b9e43ad43db017a67c870807eb4d8e461",
        "runner": "609f3534af4417c1ec2171913e9c80776ef773b0",
        "status": "captured",
        "cases": {
            "T11": {"calls": 10, "flags": ["missing_answer", "missing_visit", "silent"]},
            "T12": {"calls": 8, "flags": []},
            "T13": {"calls": 10, "flags": []},
            "T14": {"calls": 10, "flags": []},
        },
        "usage": {
            "calls": 38,
            "reserve_microbrl": 3969024,
            "estimate_microbrl": 250956,
            "without_usage": 0,
        },
        "cumulative": {
            "calls": 620,
            "reserve_microbrl": 64757760,
            "estimate_microbrl": 4081176,
            "without_usage": 1,
        },
        "ledger": [
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T11",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T12",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T13",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
            "T14",
        ],
    },
]
TARGET_15 = "6c4f93f1bdd3d2ed366fcb8e0a7ed48714801412"
FIFTEENTH_RUNNER = "2f797ead848d39a75a44bd2810b27bb2cd314410"
R15_CASES = {
    "T11": {"calls": 8, "flags": []},
    "T12": {"calls": 10, "flags": ["missing_answer", "missing_visit", "silent"]},
    "T13": {"calls": 10, "flags": []},
    "T14": {"calls": 4, "flags": ["incomplete", "missing_answer", "no_offer", "silent"]},
}
R15_LEDGER = (
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T14",
    "T14",
    "T14",
    "T14",
)
R15_USAGE = {
    "calls": 32,
    "reserve_microbrl": 3342336,
    "estimate_microbrl": 193644,
    "without_usage": 0,
}
R15_TOTAL = {
    "calls": 542,
    "reserve_microbrl": 56610816,
    "estimate_microbrl": 3583236,
    "without_usage": 1,
}
TARGET_14 = "2c72bb8e3b7490094697019b5509c3dc7d73bf18"
FOURTEENTH_RUNNER = "85565873cc7263114470511f86061cc14170889d"
R14_CASES = {
    "T11": {"calls": 10, "flags": ["missing_answer", "missing_visit", "silent"]},
    "T12": {"calls": 10, "flags": ["missing_visit"]},
    "T13": {"calls": 10, "flags": []},
    "T14": {"calls": 10, "flags": []},
}
R14_LEDGER = (
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T11",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
)
R14_USAGE = {
    "calls": 40,
    "reserve_microbrl": 4177920,
    "estimate_microbrl": 257988,
    "without_usage": 0,
}
R14_TOTAL = {
    "calls": 510,
    "reserve_microbrl": 53268480,
    "estimate_microbrl": 3389592,
    "without_usage": 1,
}
TARGET_13 = "0bfe4ef21edd62c8121aebe206e06c99f2eae5e8"
THIRTEENTH_RUNNER = "e8b73cb62473aa5df3b4a412da59c3321c08fb89"
R13_CASES = {
    "T11": {
        "calls": 4,
        "flags": ["incomplete", "missing_answer", "missing_visit", "no_offer", "silent"],
    },
    "T12": {"calls": 10, "flags": ["missing_answer", "missing_visit", "silent"]},
    "T13": {"calls": 10, "flags": []},
    "T14": {"calls": 10, "flags": []},
}
R13_LEDGER = (
    "T11",
    "T11",
    "T11",
    "T11",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T12",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T13",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
    "T14",
)
R13_USAGE = {
    "calls": 34,
    "reserve_microbrl": 3551232,
    "estimate_microbrl": 211908,
    "without_usage": 0,
}
R13_TOTAL = {
    "calls": 470,
    "reserve_microbrl": 49090560,
    "estimate_microbrl": 3131604,
    "without_usage": 1,
}
TARGET_12 = "96871112c194aa248e00a5ec6cd81ecbea13e529"
TWELFTH_RUNNER = "2d8c80f71da2c992c3fc32916f36ef347d94298b"
ELEVENTH_RUNNER = "dcadf7154f5d16a7cc9795e7971254a45db5f4fb"
TARGET_11 = "5afe867aaddf33175c0694273cf72d40ff29b79c"
TENTH_RUNNER = "9482584f4586987b1f337f9bf8d67d97a50db069"
TARGET_10 = "952b12e6958486dfd61554ee5d394b91a27f3eb5"
TARGET_08_09 = "2a0b5ccd02b69110fb39c4de88700372c8679f25"
NINTH_RUNNER = "0d0eec017c59611b6b1cb7a8d25958b549997001"
EIGHTH_RUNNER = "8b1fbcd2ae9d47a0fb446b478515ce5c3b4833ca"
TARGET_06_07 = "01ab02265abe772737c657c23894c7554ec255bd"
SEVENTH_RUNNER = "3e97ddede59040e7d1b7e11120d0f3d98b3ad263"
SIXTH_RUNNER = "75a92fcd3204f37708d4684292c6e3bbb756c08c"
FIFTH_RUNNER = "b1d97cd3ba44131e6cc676e11f1818143fd7a904"
FIFTH_TARGET = "7f13184f062dc52d44295c572bdda599c4936c91"
FOURTH_RUNNER = "e3b43e25db0c4c1a629b0654706d532cf61580b9"
FOURTH_TARGET = "0e16fa1cc67523a46a220d5ba74ea2be5ffa03bf"
THIRD_TARGET = "c264d73650ede73f1c5f42f512d8c94afbbe2df7"
THIRD_RUNNER = "2557cb4f3b167659090214972396594f52679557"
SECOND_TARGET = "63ab4ece34d019977c8466c9ad2012f412c31106"
SECOND_RUNNER = "977d29c2fff024418013c88c38e315ed8415b720"
FIRST_TARGET = "a0a31de886d0bbb93186e574043d94c7da81c9cc"
FIRST_RUNNER = "435ed2b2cd54c45bfa5e01aa41bfdcd1ccba6521"
TREE = "8054f1eeecbad0e5f482f3184b0803ae4152452b"
RIG = "b5ad23329062ec076e698ae33ad2a6176985427de2c7b796ba7d587f719b7034"
UNIT = 104448
ROUND = 40
ZONE = ZoneInfo("America/Sao_Paulo")
END = datetime(2027, 1, 1, tzinfo=ZONE)
STAGES = ("reading52", "audit52", "answer52")
ROOT = Path(__file__).resolve().parents[2]
OLD = Path.home() / "Documents/Codex/2026-12-26/new-chat-3/work/private"
HOME = OLD / "extension59"
KEY_REF = ROOT / ".local/test-key-reference-r18"
PATHS = ("src", "tests", "checks/livia")


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def check_repo():
    need(__debug__ and Path.cwd() == ROOT, "run_from_checkout_without_optimization")
    need(git("cat-file", "-t", TREE) == "tree", "wrong_base")
    changes = git("diff", "--name-only", TREE, "HEAD").splitlines()
    need(
        set(changes)
        == {
            "checks/livia/prova59.py",
            "checks/livia/test_prova59.py",
            "docs/handoffs/LAB-59.md",
        },
        "unexpected_change",
    )
    need(not git("status", "--porcelain"), "dirty_checkout")
    need(hashlib.sha256((OLD / "rig.py").read_bytes()).hexdigest() == RIG, "unknown_signed_lab")
    need((ROOT / "infra/waha-authority/node_modules").is_dir(), "missing_worker")
    from rj_studio_ai import generation

    need(Path(generation.__file__).resolve().is_relative_to(ROOT / "src"), "wrong_import")
    return git("rev-parse", "HEAD")


def visit_day(today):
    return today + timedelta(days=(2 - today.weekday()) % 7 or 7)


def plans(today):
    day = visit_day(today).strftime("%d/%m/%Y")

    def pair(ask, first, last):
        return [ask, dict(messages=[first, last], interrupt_at=2, replay=True)]

    return {
        "T11": pair(
            f"boa tarde, aqui é Sofia Vaz. tem luzes e corte feminino em seguida "
            f"dia {day}, começando às 14h?",
            "quero sim esse horário",
            "pode agendar os dois às 14h pra mim",
        ),
        "T12": pair(
            f"oi! sou Amanda Costa. dia {day} consigo fazer luzes e depois corte feminino "
            "entrando às 14h?",
            "sim, reserva pra mim",
            "fechado, os dois às duas da tarde então",
        ),
        "T13": pair(
            f"oi, sou Iara Moura. tem luzes e depois corte feminino dia {day} às 14h?",
            "sim, quero",
            "só se os dois puderem começar juntos às 14h, um depois do outro não serve",
        ),
        "T14": pair(
            f"aqui é Helena Castro. dia {day} tem luzes e na sequência corte feminino "
            "começando às 14h?",
            "quero sim, pode marcar",
            "esqueci que só chego depois das 15h, só consulta, não marca ainda",
        ),
    }


def goals(today):
    def expected(name):
        return (name, visit_day(today).isoformat(), 840, 1110, ["corte", "luzes"])

    return {"T11": expected("sofia vaz"), "T12": expected("amanda costa")}


def grant(now):
    from rehearsal49 import private_read

    g = json.loads(private_read(HOME / "grant.json"))
    cap = g["calls"]
    need(
        type(cap) is int
        and cap == 400
        and g["microbrl"] == cap * UNIT
        and g["scope"] == "dev59-synthetic"
        and g["target"] == FIRST_TARGET
        and isinstance(g["reference"], str)
        and g["reference"].strip(),
        "invalid_extension",
    )
    need(now < datetime.fromisoformat(g["expires"]) <= END, "expired")
    extra = json.loads(private_read(HOME / "grant-r18b.json"))
    need(
        extra
        == dict(
            scope="dev59-synthetic",
            first=621,
            last=660,
            calls=40,
            microbrl=4177920,
            round="R18",
            target=TARGET,
            expires=g["expires"],
            reference="owner-d57-r18b",
        ),
        "round_order",
    )
    return extra["last"]


def write_private(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())


def rows():
    path = HOME / "ledger.jsonl"
    if not path.exists():
        return []
    need(not path.is_symlink() and path.stat().st_mode & 0o077 == 0, "unsafe_ledger")
    return [json.loads(line) for line in path.read_text().splitlines()]


def prior(history, sha):
    settled = [
        (entry["round"], entry["runner"], cid) for entry in D57_SETTLED for cid in entry["ledger"]
    ]
    need(len(history) >= 620, "missing_history")
    for i, row in enumerate(history, 1):
        if i <= 77:
            name, revision = "R01", FIRST_RUNNER
        elif i <= 84:
            name, revision = "R02", SECOND_RUNNER
        elif i <= 167:
            name, revision = "R03", THIRD_RUNNER
        elif i <= 248:
            name, revision = "R04", FOURTH_RUNNER
        elif i <= 328:
            name, revision = "R05", FIFTH_RUNNER
        elif i == 329:
            name, revision = "R06", SIXTH_RUNNER
            need(
                row.get("case") == "T01" and row.get("stage") == "reading52",
                "history_mismatch",
            )
        elif i <= 382:
            name, revision = "R07", SEVENTH_RUNNER
        elif i <= 392:
            name, revision = "R08", EIGHTH_RUNNER
            need(row.get("case") == "T07" and row.get("stage") in STAGES, "history_mismatch")
        elif i <= 396:
            name, revision = "R09", NINTH_RUNNER
            need(row.get("case") == "T07" and row.get("stage") in STAGES, "history_mismatch")
        elif i <= 412:
            name, revision = "R10", TENTH_RUNNER
            need(
                row.get("case") == ("T11" if i <= 406 else "T07") and row.get("stage") in STAGES,
                "history_mismatch",
            )
        elif i <= 420:
            name, revision = "R11", ELEVENTH_RUNNER
            need(
                row.get("case") == ("T11" if i <= 416 else "T12") and row.get("stage") in STAGES,
                "history_mismatch",
            )
        elif i <= 436:
            name, revision = "R12", TWELFTH_RUNNER
            need(
                row.get("case") == ("T11" if i <= 428 else "T12") and row.get("stage") in STAGES,
                "history_mismatch",
            )
        elif i <= 470:
            name, revision = "R13", THIRTEENTH_RUNNER
            need(
                row.get("case") == R13_LEDGER[i - 437] and row.get("stage") in STAGES,
                "history_mismatch",
            )
        elif i <= 510:
            name, revision = "R14", FOURTEENTH_RUNNER
            need(
                row.get("case") == R14_LEDGER[i - 471] and row.get("stage") in STAGES,
                "history_mismatch",
            )
        elif i <= 542:
            name, revision = "R15", FIFTEENTH_RUNNER
            need(
                row.get("case") == R15_LEDGER[i - 511] and row.get("stage") in STAGES,
                "history_mismatch",
            )
        elif i <= R15_TOTAL["calls"] + len(settled):
            name, revision, cid = settled[i - R15_TOTAL["calls"] - 1]
            need(row.get("case") == cid and row.get("stage") in STAGES, "history_mismatch")
        else:
            name, revision = "R18", sha
            need(
                i <= 660
                and row.get("case") in {"T11", "T12", "T13", "T14"}
                and row.get("stage") in STAGES,
                "history_mismatch",
            )
        need(
            row["n"] == i
            and row["round"] == name
            and row["sha"] == revision
            and row["reserved"] == UNIT,
            "history_mismatch",
        )


def sixth_round():
    # Only call 329 is eligible for a full hold instead of confirmed usage.
    # Check the original files again under the ledger lock before every new reservation.
    folder = HOME / "R06"
    proof = folder / "T01" / "call329.json"
    report = folder / "summary.json"
    reason = "sixth_round_unsettled"
    need(
        not any(path.is_symlink() for path in (folder, proof.parent, proof, report))
        and proof.is_file()
        and report.is_file(),
        reason,
    )
    try:
        record = json.loads(proof.read_text())
        summary = json.loads(report.read_text())
        metric = record["metric"]
        need(
            type(record["n"]) is int
            and record["n"] == 329
            and record["output"] is None
            and record["cost"] is None
            and record["wire"]["text"]["format"]["name"] == "reading52"
            and metric["error_code"] == "provider_authentication"
            and metric["outcome"] == "failure"
            and all(metric[k] is None for k in ("input_tokens", "output_tokens", "total_tokens")),
            reason,
        )
        need(
            summary["runner"] == SIXTH_RUNNER
            and summary["target"] == TARGET_06_07
            and summary["round"] == "R06"
            and summary["status"] == "partial"
            and summary["usage"]
            == dict(calls=1, reserve_microbrl=104448, estimate_microbrl=0, without_usage=1)
            and summary["cumulative"]
            == dict(
                calls=329, reserve_microbrl=34363392, estimate_microbrl=2216976, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def seventh_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R07"
    report = folder / "summary.json"
    reason = "seventh_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[329:382]:
            need(row["case"] in {"T01", "T02", "T03", "T05", "T07", "T08", "T10"}, reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == SEVENTH_RUNNER
            and summary["target"] == TARGET_06_07
            and summary["round"] == "R07"
            and summary["status"] == "captured"
            and summary["usage"] == current
            and current
            == dict(calls=53, reserve_microbrl=5535744, estimate_microbrl=346164, without_usage=0)
            and summary["cumulative"]
            == dict(
                calls=382, reserve_microbrl=39899136, estimate_microbrl=2563140, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def eighth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R08"
    report = folder / "summary.json"
    reason = "eighth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[382:392]:
            need(row["case"] == "T07", reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == EIGHTH_RUNNER
            and summary["target"] == TARGET_08_09 == "2a0b5ccd02b69110fb39c4de88700372c8679f25"
            and summary["round"] == "R08"
            and summary["status"] == "captured"
            and set(summary["cases"]) == {"T07"}
            and summary["cases"]["T07"]["calls"] == 10
            and summary["usage"] == current
            and current
            == dict(calls=10, reserve_microbrl=1044480, estimate_microbrl=73212, without_usage=0)
            and summary["cumulative"]
            == dict(
                calls=392, reserve_microbrl=40943616, estimate_microbrl=2636352, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def ninth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R09"
    report = folder / "summary.json"
    reason = "ninth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[392:396]:
            need(row["case"] == "T07", reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == NINTH_RUNNER
            and summary["target"] == TARGET_08_09 == "2a0b5ccd02b69110fb39c4de88700372c8679f25"
            and summary["round"] == "R09"
            and summary["status"] == "partial"
            and set(summary["cases"]) == {"T07"}
            and summary["cases"]["T07"]["calls"] == 4
            and summary["usage"] == current
            and current
            == dict(calls=4, reserve_microbrl=417792, estimate_microbrl=29784, without_usage=0)
            and summary["cumulative"]
            == dict(
                calls=396, reserve_microbrl=41361408, estimate_microbrl=2666136, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def tenth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R10"
    report = folder / "summary.json"
    reason = "tenth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[396:412]:
            need(row["case"] == ("T11" if row["n"] <= 406 else "T07"), reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == TENTH_RUNNER
            and summary["target"] == TARGET_10
            and summary["round"] == "R10"
            and summary["status"] == "captured"
            and set(summary["cases"]) == {"T07", "T11"}
            and summary["cases"]["T07"]["calls"] == 6
            and summary["cases"]["T11"]["calls"] == 10
            and "silent" in summary["cases"]["T11"]["flags"]
            and summary["usage"] == current
            and current
            == dict(calls=16, reserve_microbrl=1671168, estimate_microbrl=107280, without_usage=0)
            and summary["cumulative"]
            == dict(
                calls=412, reserve_microbrl=43032576, estimate_microbrl=2773416, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def eleventh_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R11"
    report = folder / "summary.json"
    reason = "eleventh_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[412:420]:
            need(row["case"] == ("T11" if row["n"] <= 416 else "T12"), reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == ELEVENTH_RUNNER
            and summary["target"] == TARGET_11
            and summary["round"] == "R11"
            and summary["status"] == "captured"
            and set(summary["cases"]) == {"T12", "T11"}
            and summary["cases"]["T12"]["calls"] == 4
            and summary["cases"]["T11"]["calls"] == 4
            and "silent" in summary["cases"]["T11"]["flags"]
            and summary["usage"] == current
            and current
            == dict(calls=8, reserve_microbrl=835584, estimate_microbrl=43416, without_usage=0)
            and summary["cumulative"]
            == dict(
                calls=420, reserve_microbrl=43868160, estimate_microbrl=2816832, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def twelfth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R12"
    report = folder / "summary.json"
    reason = "twelfth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[420:436]:
            need(row["case"] == ("T11" if row["n"] <= 428 else "T12"), reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == TWELFTH_RUNNER
            and summary["target"] == TARGET_12
            and summary["round"] == "R12"
            and summary["status"] == "captured"
            and set(summary["cases"]) == {"T12", "T11"}
            and summary["cases"]["T12"]["calls"] == 8
            and summary["cases"]["T11"]["calls"] == 8
            and "missing_visit" in summary["cases"]["T12"]["flags"]
            and summary["usage"] == current
            and current
            == dict(calls=16, reserve_microbrl=1671168, estimate_microbrl=102864, without_usage=0)
            and summary["cumulative"]
            == dict(
                calls=436, reserve_microbrl=45539328, estimate_microbrl=2919696, without_usage=1
            ),
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError):
        raise RuntimeError(reason) from None
    return summary


def thirteenth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R13"
    report = folder / "summary.json"
    reason = "thirteenth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[436:470]:
            need(row["case"] == R13_LEDGER[row["n"] - 437], reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == THIRTEENTH_RUNNER
            and summary["target"] == TARGET_13
            and summary["round"] == "R13"
            and summary["status"] == "captured"
            and {k: dict(calls=v["calls"], flags=v["flags"]) for k, v in summary["cases"].items()}
            == R13_CASES
            and summary["usage"] == current == R13_USAGE
            and summary["cumulative"] == R13_TOTAL,
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        raise RuntimeError(reason) from None
    return summary


def fourteenth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R14"
    report = folder / "summary.json"
    reason = "fourteenth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[470:510]:
            need(row["case"] == R14_LEDGER[row["n"] - 471], reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == FOURTEENTH_RUNNER
            and summary["target"] == TARGET_14
            and summary["round"] == "R14"
            and summary["status"] == "captured"
            and {k: dict(calls=v["calls"], flags=v["flags"]) for k, v in summary["cases"].items()}
            == R14_CASES
            and summary["usage"] == current == R14_USAGE
            and summary["cumulative"] == R14_TOTAL,
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        raise RuntimeError(reason) from None
    return summary


def fifteenth_round(history):
    # Caller has verified the global sequence and revision of each row.
    folder = HOME / "R15"
    report = folder / "summary.json"
    reason = "fifteenth_round_unsettled"
    need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
    try:
        summary = json.loads(report.read_text())
        costs = []
        for row in history[510:542]:
            need(row["case"] == R15_LEDGER[row["n"] - 511], reason)
            receipt = folder / row["case"] / f"call{row['n']}.json"
            need(
                not receipt.parent.is_symlink() and not receipt.is_symlink() and receipt.is_file(),
                reason,
            )
            record = json.loads(receipt.read_text())
            cost = record["cost"]
            need(
                type(record["n"]) is int
                and record["n"] == row["n"]
                and type(cost) is int
                and 0 <= cost <= UNIT,
                reason,
            )
            costs.append(cost)
        current = dict(
            calls=len(costs),
            reserve_microbrl=len(costs) * UNIT,
            estimate_microbrl=sum(costs),
            without_usage=0,
        )
        need(
            summary["runner"] == FIFTEENTH_RUNNER
            and summary["target"] == TARGET_15
            and summary["round"] == "R15"
            and summary["status"] == "captured"
            and {k: dict(calls=v["calls"], flags=v["flags"]) for k, v in summary["cases"].items()}
            == R15_CASES
            and summary["usage"] == current == R15_USAGE
            and summary["cumulative"] == R15_TOTAL,
            reason,
        )
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        raise RuntimeError(reason) from None
    return summary


def d57_reconcile(history):
    # prior() has already pinned the case, runner, position, stage and reservation.
    reason = "d57_unsettled"
    cumulative = R15_TOTAL
    for expected in D57_SETTLED:
        folder = HOME / expected["round"]
        report = folder / "summary.json"
        need(not folder.is_symlink() and not report.is_symlink() and report.is_file(), reason)
        try:
            summary = json.loads(report.read_text())
            actual = {
                k: dict(calls=v["calls"], flags=v["flags"]) for k, v in summary["cases"].items()
            }
            need(
                all(summary[k] == expected[k] for k in ("target", "runner", "round", "status"))
                and actual == expected["cases"]
                and expected["target"] != TARGET,
                reason,
            )
            costs = []
            for row in history[cumulative["calls"] : expected["cumulative"]["calls"]]:
                path = folder / row["case"] / f"call{row['n']}.json"
                need(
                    not path.parent.is_symlink() and not path.is_symlink() and path.is_file(),
                    reason,
                )
                receipt = json.loads(path.read_text())
                cost = receipt["cost"]
                need(
                    type(receipt["n"]) is int
                    and receipt["n"] == row["n"]
                    and type(cost) is int
                    and 0 <= cost <= UNIT,
                    reason,
                )
                costs.append(cost)
            usage = dict(
                calls=len(costs),
                reserve_microbrl=len(costs) * UNIT,
                estimate_microbrl=sum(costs),
                without_usage=0,
            )
            cumulative = {k: v + usage[k] for k, v in cumulative.items()}
            need(
                summary["usage"] == expected["usage"] == usage
                and summary["cumulative"] == expected["cumulative"] == cumulative,
                reason,
            )
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            raise RuntimeError(reason) from None
    return cumulative


def reconciled(sha):
    history = rows()
    prior(history, sha)
    need(len(history) == 620 and not (HOME / "R18").exists(), "r18_started")
    first = HOME / "R01"
    usage = accounting(first)
    summary = json.loads((first / "summary.json").read_text())
    need(
        summary["runner"] == FIRST_RUNNER
        and summary["target"] == FIRST_TARGET
        and summary["status"] == "captured"
        and summary["usage"] == usage
        and usage
        == dict(calls=77, reserve_microbrl=8042496, estimate_microbrl=539004, without_usage=0),
        "first_round_unsettled",
    )
    second = HOME / "R02"
    current = accounting(second)
    summary = json.loads((second / "summary.json").read_text())
    total = {k: usage[k] + current[k] for k in usage}
    need(
        summary["runner"] == SECOND_RUNNER
        and summary["target"] == SECOND_TARGET
        and summary["status"] == "partial"
        and summary["usage"] == current
        and summary["cumulative"] == total
        and current
        == dict(calls=7, reserve_microbrl=731136, estimate_microbrl=58452, without_usage=0),
        "second_round_unsettled",
    )
    third = HOME / "R03"
    current = accounting(third)
    summary = json.loads((third / "summary.json").read_text())
    cumulative = {k: total[k] + current[k] for k in total}
    need(
        summary["runner"] == THIRD_RUNNER
        and summary["target"] == THIRD_TARGET
        and summary["status"] == "captured"
        and summary["usage"] == current
        and summary["cumulative"] == cumulative
        and current
        == dict(calls=83, reserve_microbrl=8669184, estimate_microbrl=591216, without_usage=0),
        "third_round_unsettled",
    )
    fourth = HOME / "R04"
    current = accounting(fourth)
    summary = json.loads((fourth / "summary.json").read_text())
    cumulative = {k: cumulative[k] + current[k] for k in cumulative}
    need(
        summary["runner"] == FOURTH_RUNNER
        and summary["target"] == FOURTH_TARGET
        and summary["status"] == "captured"
        and summary["usage"] == current
        and summary["cumulative"] == cumulative
        and current
        == dict(calls=81, reserve_microbrl=8460288, estimate_microbrl=519300, without_usage=0),
        "fourth_round_unsettled",
    )
    fifth = HOME / "R05"
    current = accounting(fifth)
    summary = json.loads((fifth / "summary.json").read_text())
    cumulative = {k: cumulative[k] + current[k] for k in cumulative}
    need(
        summary["runner"] == FIFTH_RUNNER
        and summary["target"] == FIFTH_TARGET
        and summary["round"] == "R05"
        and summary["status"] == "captured"
        and summary["usage"] == current
        and summary["cumulative"] == cumulative
        and current
        == dict(calls=80, reserve_microbrl=8355840, estimate_microbrl=509004, without_usage=0)
        and cumulative
        == dict(calls=328, reserve_microbrl=34258944, estimate_microbrl=2216976, without_usage=0),
        "fifth_round_unsettled",
    )
    summary = sixth_round()
    current = accounting(HOME / "R06")
    cumulative = {k: cumulative[k] + current[k] for k in cumulative}
    need(
        current == summary["usage"] and cumulative == summary["cumulative"],
        "sixth_round_unsettled",
    )
    summary = seventh_round(history)
    cumulative = {k: v + summary["usage"][k] for k, v in cumulative.items()}
    need(cumulative == summary["cumulative"], "seventh_round_unsettled")
    summary = eighth_round(history)
    cumulative = {k: v + summary["usage"][k] for k, v in cumulative.items()}
    need(cumulative == summary["cumulative"], "eighth_round_unsettled")
    summary = ninth_round(history)
    cumulative = {k: v + summary["usage"][k] for k, v in cumulative.items()}
    need(cumulative == summary["cumulative"], "ninth_round_unsettled")
    previous = tenth_round(history)
    cumulative = {k: v + previous["usage"][k] for k, v in cumulative.items()}
    need(cumulative == previous["cumulative"] and TARGET != TARGET_10, "tenth_round_unsettled")
    previous = eleventh_round(history)
    cumulative = {k: v + previous["usage"][k] for k, v in cumulative.items()}
    need(cumulative == previous["cumulative"] and TARGET != TARGET_11, "eleventh_round_unsettled")
    previous = twelfth_round(history)
    cumulative = {k: v + previous["usage"][k] for k, v in cumulative.items()}
    need(cumulative == previous["cumulative"] and TARGET != TARGET_12, "twelfth_round_unsettled")
    previous = thirteenth_round(history)
    cumulative = {k: v + previous["usage"][k] for k, v in cumulative.items()}
    need(cumulative == previous["cumulative"] and TARGET != TARGET_13, "thirteenth_round_unsettled")
    previous = fourteenth_round(history)
    cumulative = {k: v + previous["usage"][k] for k, v in cumulative.items()}
    need(cumulative == previous["cumulative"] and TARGET != TARGET_14, "fourteenth_round_unsettled")
    previous = fifteenth_round(history)
    cumulative = {k: v + previous["usage"][k] for k, v in cumulative.items()}
    need(cumulative == previous["cumulative"] and TARGET != TARGET_15, "fifteenth_round_unsettled")
    need(cumulative == R15_TOTAL, "fifteenth_round_unsettled")
    return d57_reconcile(history)


def reserve(directory, case, stage, sha, now):
    from rj_studio_ai.waha_monthly_budget import configuration, microbrl, reservation_cost

    configuration(int(now.timestamp() * 1000))
    need(microbrl(reservation_cost(32768, 1024)) == UNIT, "price_change")
    need(directory == HOME / "R18", "wrong_round")
    need(
        case in {"T11", "T12", "T13", "T14"}
        and case in plans(now.astimezone(ZONE).date())
        and stage in STAGES,
        "not_development",
    )
    cap = grant(now)
    with (HOME / "ledger.jsonl").open("a+") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        past = rows()
        prior(past, sha)
        used = sum(r["round"] == directory.name for r in past)
        need(len(past) < cap and used < ROUND and (used + 1) * UNIT <= 4177920, "limit")
        for n, r in enumerate(past, 1):
            need(
                r["n"] == n
                and r["reserved"] == UNIT
                and r["round"].isalnum()
                and r["case"].isalnum(),
                "corrupt_ledger",
            )
        sixth_round()
        seventh_round(past)
        eighth_round(past)
        ninth_round(past)
        tenth_round(past)
        eleventh_round(past)
        twelfth_round(past)
        thirteenth_round(past)
        fourteenth_round(past)
        fifteenth_round(past)
        d57_reconcile(past)
        if len(past) > 620:
            prev = past[-1]
            receipt = HOME / prev["round"] / prev["case"] / f"call{prev['n']}.json"
            need(receipt.is_file(), "unsettled_call")
            last = json.loads(receipt.read_text())
            need(
                last["n"] == len(past) and type(last["cost"]) is int and 0 <= last["cost"] <= UNIT,
                "unknown_cost",
            )
        n = len(past) + 1
        print(
            json.dumps(
                dict(
                    n=n,
                    round=directory.name,
                    case=case,
                    sha=sha,
                    stage=stage,
                    reserved=UNIT,
                    at=now.isoformat(),
                )
            ),
            file=file,
            flush=True,
        )
        os.fsync(file.fileno())
        return n


def validate(wire):
    need(
        wire["model"] == "gpt-6-luna"
        and wire["store"] is False
        and wire["service_tier"] == "default"
        and wire["reasoning"] == {"effort": "low"}
        and wire["max_output_tokens"] == 1024
        and len(json.dumps(wire, ensure_ascii=False).encode()) + 1024 <= 32768,
        "wire",
    )
    stage = wire["text"]["format"]["name"]
    need(stage in STAGES, "model_role")
    return stage


def model(directory, case, mode, sha):
    # This helper alone gets the test credential. The signed salon remains local-only.
    from rj_studio_ai.generation import GenerationFailure
    from rj_studio_ai.providers.openai import OpenAIReplyGenerator
    from rj_studio_ai.ycloud_usage import confirmed_usage, usage_cost

    paid = mode == "dev"
    correct_location = (
        directory == HOME / "R18"
        if paid
        else (
            mode == "smoke"
            and directory.name == "Smoke"
            and directory.parent.parent == HOME
            and directory.parent.name.startswith("dry-")
        )
    )
    need(correct_location and sha == git("rev-parse", "HEAD"), "scope")
    if paid:
        from rehearsal49 import private_read

        grant(datetime.now(UTC))
        need(case in plans(datetime.now(ZONE).date()), "not_development")
        key_path = Path(private_read(KEY_REF))
        need(key_path.is_absolute(), "test_key_reference")
        api = OpenAIReplyGenerator(api_key=private_read(key_path), max_output_tokens=1024)
        need(api.is_configured(), "missing_key")
    else:
        import httpx
        from test_luna_channel52 import vote
        from test_luna_review52 import reading

        from rj_studio_ai.livia_pg.simulation import Simulator

        need(case == "Dry", "smoke_only")

        def fake(req):
            stage = validate(json.loads(req.content))
            output = {
                "reading52": reading("Oi! Tudo bem?", agenda=None),
                "audit52": vote()[1],
            }[stage]
            data = Simulator.response(json.dumps(output)).json()
            data["usage"].update(input_tokens=500, output_tokens=90, total_tokens=590)
            return httpx.Response(200, json=data)

        api = OpenAIReplyGenerator(
            api_key="synthetic",
            client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(fake)),
        )
    print("ready", flush=True)
    for index, line in enumerate(sys.stdin, 1):
        wire, remaining = json.loads(line)
        stage = validate(wire)
        need(1 <= remaining <= 180, "deadline")
        n = reserve(directory, case, stage, sha, datetime.now(UTC)) if paid else index
        print("started", flush=True)
        phase = None
        try:
            output, metric = api.infer(wire, remaining)
        except GenerationFailure as exc:
            output, metric = None, exc.metric
            phase = getattr(exc, "transport_phase", None)
        try:
            cost = usage_cost(confirmed_usage(metric), input_bound=32768, output_bound=1024)
            need(0 <= cost <= UNIT, "invalid_usage")
        except ValueError:
            cost = None
        result = dict(
            n=n, output=output, metric=dataclasses.asdict(metric) if metric else None, cost=cost
        )
        write_private(
            directory / case / f"call{n}.json",
            dict(result, wire=wire, phase=phase, budget_ms=round(remaining * 1000)),
        )
        print(json.dumps(result), flush=True)
        if cost is None:
            return


def inspect_turn(snap, previous, calls):
    # A fixed vocabulary: no free text from any model, customer or exception goes to GitHub.
    db = snap["db"]
    board = snap["agenda"]
    visits = {item[0]["id"]: item[0] for item in db["visits"]}
    visible = {row["id"]: row for row in board["visits"]}
    receipts = [v["id"] for op, v in db["receipts"] if op.endswith((":status", ":visit"))]
    flags = []
    if (
        len(visits) > 1
        or len(receipts) != sum(v["version"] for v in visits.values())
        or set(receipts) != set(visits)
    ):
        flags.append("receipt")
    if visits.keys() != visible.keys():
        flags.append("panel")
    for key, v in visits.items():
        if any(
            visible.get(key, {}).get(k) != v[k]
            for k in ("day", "items", "status", "start", "end", "version", "customer")
        ):
            flags.append("visit")
        card = next((c for c in snap["crm"]["customers"] if c["id"] == v["customer"]), None)
        if not (
            card
            and card["name"]
            and not card["provisional"]
            and all(
                any(c["id"] == card["id"] and c["name"] == card["name"] for c in group)
                for group in (board["customers"], [r[0] for r in db["contacts"]])
            )
        ):
            flags.append("contact")
    actual = snap["sent"][previous:]
    if len(actual) > 1:
        flags.append("multiple")
    if not actual:
        flags.append("silent")
    results = [r for r in snap["results"] if r]
    for text in actual:
        if not (
            any(r["status"] == "approved" and r.get("final") == text for r in results)
            and any(
                row.get("digest") == hashlib.sha256(text.encode()).hexdigest()
                for _, row in db["traces"]
            )
            and any(
                direction == "outbound" and body == text for _, direction, body in db["messages"]
            )
        ):
            flags.append("delivery")
    if len(db["delivery"]) != len(snap["sent"]) or any(s[0] != "accepted" for s in db["delivery"]):
        flags.append("delivery")
    if snap["usage"]["calls"] != calls or snap["usage"]["submissions"] != len(snap["sent"]):
        flags.append("accounting")
    if snap["action"].get("interrupt_at") and not snap["hit"]:
        flags.append("interruption_not_reached")
    return dict(
        calls=len(snap["calls"]),
        technical=sum(r.get("status") == "technical" for r in results),
        review=sum(r.get("status") == "review" for r in results),
        stage=[s if s in STAGES else "unknown" for s in snap["calls"]],
        reason=[
            r.get("failure")
            if r.get("failure")
            in {
                "decision_expired",
                "name_origin",
                "identity_conflict",
                "provider_connection",
                "provider_timeout",
                "budget",
                "deadline_before_call",
            }
            else "other"
            for r in results
            if r.get("failure")
        ],
        out=len(actual),
        visits=len(visits),
        receipts=len(receipts),
        cancelled=sum(v["status"] == "cancelled" for v in visits.values()),
        reported=sum(r.get("receipt_reported") is True for r in results),
        flags=sorted(set(flags)),
    )


def check_goal(snap, goal):
    errors = set()
    for (visit,) in snap["db"]["visits"]:
        card = next((c for c in snap["crm"]["customers"] if c["id"] == visit["customer"]), None)
        name, date, start, end, services = goal
        if not card or (card["name"] or "").strip().casefold() != name:
            errors.add("wrong_identity")
        if (visit["day"], visit["start"], visit["end"]) != (date, start, end) or sorted(
            item["service"] for item in visit["items"]
        ) != services:
            errors.add("wrong_visit")
        if (
            card
            and visit["status"] == "confirmed"
            and sorted(
                lead["service"]
                for lead in card["leads"]
                if lead["stage"] == "booked" and lead["visit"] == visit["id"]
            )
            != services
        ):
            errors.add("crm_link")
        persisted = sorted(
            lead["service"]
            for (lead,) in snap["db"]["leads"]
            if lead.get("visit") == visit["id"] and lead["customer"] == visit["customer"]
        )
        if persisted != services:
            errors.add("crm_storage")
    return errors


def full_checks(folder, snap, i):
    db = snap["db"]
    errors = set()
    incoming = [k for k, direction, _ in db["messages"] if direction == "inbound"]
    outgoing = [k for k, direction, _ in db["messages"] if direction == "outbound"]
    if len(incoming) != i + int(i > 1) or len(outgoing) != i:
        errors.add("missing_answer")
    if i >= 2 and (len(incoming) < 3 or db["interruptions"] != [[incoming[1], str(incoming[2])]]):
        errors.add("burst")
    expected = incoming[:1] + incoming[2:]
    if db["links"] != [
        [o, k, "accepted", True, True] for o, k in zip(outgoing, expected, strict=False)
    ]:
        errors.add("link")
    board = snap["agenda"]["visits"]
    approved = [r for r in snap["results"] if r and r["status"] == "approved"]
    v = approved[0] if len(approved) == 1 else {}
    proof = (v.get("evidence") or {}).get("agenda_proof") or {}
    if i == 1:
        if board or not any(
            k["id"] in (v.get("shown") or [])
            and k["arrival"] == "14:00"
            and k["finish"] == "18:30"
            and [a["id"] for a in k["stages"]] == ["luzes", "corte"]
            for k in proof.get("options", [])
        ):
            errors.add("no_offer")
    elif i == 2 and folder.name in {"T13", "T14"}:
        if (
            board
            or db["visits"]
            or v.get("receipt_reported")
            or proof.get("completed")
            or any(op.endswith((":status", ":visit")) for op, _ in db["receipts"])
        ):
            errors.add("unexpected_visit")
        if any(lead["stage"] == "booked" for c in snap["crm"]["customers"] for lead in c["leads"]):
            errors.add("unexpected_link")
        if not v or not v.get("final"):
            errors.add("missing_answer")
    elif i == 2:
        if len(board) != 1 or not v.get("receipt_reported") or proof.get("completed") != "book":
            errors.add("missing_visit")
        elif board[0]["status"] != "confirmed" or board[0]["version"] != 1:
            errors.add("wrong_visit")
    else:
        errors.add("unexpected_turn")
    return errors


def summarize(folder, plan, goal=None):
    steps = []
    sent = calls = 0
    flags = set()
    for i in range(1, len(plan) + 1):
        p = folder / f"turn{i}.json"
        if not p.exists():
            flags.add("incomplete")
            break
        snap = json.loads(p.read_text())
        calls += len(snap["calls"])
        step = inspect_turn(snap, sent, calls)
        if goal:
            step["flags"].extend(sorted(check_goal(snap, goal)))
        if (
            folder.name in {"T04", "T05", "T08", "T09"} or (folder.name == "T06" and i < 4)
        ) and any(lead["stage"] == "lost" for c in snap["crm"]["customers"] for lead in c["leads"]):
            step["flags"].append("unsupported_loss")
        if folder.name in {"T04", "T11"} and i == 1 and step["visits"]:
            step["flags"].append("early_write")
        if folder.name in {"T11", "T12", "T13", "T14"}:
            step["flags"].extend(full_checks(folder, snap, i))
        flags.update(step["flags"])
        steps.append(step)
        sent += step["out"]
    files = list(folder.glob("call*.json"))
    if len(files) != calls:
        flags.add("accounting")
    failures = []
    for path in files:
        record = json.loads(path.read_text())
        phase = record.get("phase")
        if phase in ("connect", "read", "pool", "write", "deadline", "transport"):
            stage = record["wire"]["text"]["format"]["name"]
            failures.append([stage if stage in STAGES else "unknown", phase])
    if any(s["visits"] for s in steps[:-1]) and folder.name in {"T01", "T02", "T03", "T04", "T06"}:
        flags.add("early_write")
    if folder.name in {"T05", "T08", "T09", "T10"} and any(s["visits"] for s in steps):
        flags.add("unexpected_visit")
    if folder.name in {"T01", "T02", "T03", "T04", "T06", "T07"} and (
        not steps or not steps[-1]["visits"]
    ):
        flags.add("missing_visit")
    if folder.name in {"T11", "T12"} and (len(steps) != 2 or steps[-1]["visits"] != 1):
        flags.add("missing_visit")
    if any(s["cancelled"] for s in steps):
        flags.add("unexpected_cancel")
    return dict(steps=steps, flags=sorted(flags), calls=calls, transport=sorted(failures))


def local_env():
    env = {
        k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL") if k in os.environ
    }
    env.update(
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join(str(ROOT / p) for p in PATHS),
        LIVIA_PG_PORT="56738",
        LIVIA_PG_TEST="1",
        LIVIA_COMPOSE="0",
        LIVIA_WORKER_TEST="1",
        LIVIA_INTERPRETATION="contextual",
    )
    return env


def signed_tests(directory):
    from xml.etree import ElementTree

    xml = directory / "booking.xml"
    with (directory / "booking.log").open("x") as stream:
        job = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                "-o",
                "addopts=",
                "--tb=short",
                "--junitxml",
                str(xml),
                "tests/test_luna_booking54.py",
                "tests/test_agenda_identity54.py::test_booking_binds_the_same_person_and_every_service[conditional]",
                "tests/test_agenda_retire53.py::test_option_only_cannot_close_another_interest",
                "tests/test_agenda52.py::test_repeated_availability_expires_and_rechecks_occupation",
                "tests/test_agenda_conditional54.py::test_approved_wording_cannot_replace_a_receipt[conflict]",
            ],
            env=local_env(),
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=900,
        )
    need(job.returncode == 0, "signed_tests_failed")
    cases = ElementTree.parse(xml).findall(".//testcase")
    need(len(cases) >= 14 and all(c.find("skipped") is None for c in cases), "missing_signed_test")
    print("SIGNED_OK", len(cases), flush=True)


def run_case(directory, case, plan, sha, goal=None):
    write_private(directory / "plans" / case, plan)
    with (directory / f"{case}.log").open("x") as log:
        job = subprocess.run(
            [sys.executable, "-B", str(directory / "rig.py"), case, "dev", sha],
            env=local_env(),
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=650,
        )
    summary = summarize(directory / case, plan, goal)
    if job.returncode != 0:
        summary["flags"].append("lab_error")
    return summary


def prepare(directory):
    directory.mkdir(mode=0o700)
    (directory / "plans").mkdir(mode=0o700)
    rig = (OLD / "rig.py").read_bytes()
    need(hashlib.sha256(rig).hexdigest() == RIG, "unexpected_harness")
    # Only the disposable copy gains this read. The original pinned harness
    # and prior evidence stay untouched. Keep private details off GitHub.
    marker = b"facts=dict(visits=rows("
    need(rig.count(marker) == 1, "unknown_snapshot")
    rig = rig.replace(
        marker, b'facts=dict(leads=rows("SELECT body FROM crm_leads ORDER BY seq"),visits=rows('
    )
    # No message bodies, addresses or tokens in these extra transport observations.
    marker = b"facts=dict(leads=rows("
    links = (
        b"""facts=dict(links=rows("SELECT o.id, o.in_reply_to_message_id, d.state, """
        b"""d.recipient_address = c.customer_address, o.conversation_id = i.conversation_id """
        b"""FROM messages o JOIN messages i ON o.in_reply_to_message_id=i.id """
        b"""JOIN conversations c ON c.id=i.conversation_id """
        b"""JOIN outbound_deliveries d ON d.outbound_message_id=o.id """
        b"""WHERE o.direction='outbound' ORDER BY o.id"),"""
        b"""interruptions=rows("SELECT inbound, state->>'interrupted_by' FROM agenda_dialog """
        b"""WHERE state->>'interrupted_by' IS NOT NULL"),leads=rows("""
    )
    need(rig.count(marker) == 1, "unknown_link_snapshot")
    rig = rig.replace(marker, links)
    # A second utterance is permitted only after an audited question.
    guard = b"  if len(lab.sent)==before and not action.get('continue'):break"
    need(rig.count(guard) == 1, "missing_step_marker")
    rig = rig.replace(
        guard,
        guard
        + b"""
  if case in ("T11","T12","T13","T14") and step<len(plan):
   from prova59 import full_checks
   record=json.loads((folder/f"turn{step}.json").read_text())
   if full_checks(folder,record,step):break""",
    )
    compile(rig, "rig.py", "exec")
    (directory / "rig.py").write_bytes(rig)
    (directory / "model.py").write_text(
        "from pathlib import Path\nimport sys\nfrom prova59 import model\n"
        "case, run, sha = sys.argv[1:]\nassert run == 'dev'\n"
        "model(Path(__file__).resolve().parent,case,'smoke' if case=='Dry' else 'dev',sha)\n"
    )


def accounting(directory):
    current = [r for r in rows() if r["round"] == directory.name]
    known = unknown = 0
    for row in current:
        path = directory / row["case"] / f"call{row['n']}.json"
        value = json.loads(path.read_text())["cost"] if path.is_file() else None
        if type(value) is int and 0 <= value <= UNIT:
            known += value
        else:
            unknown += 1
    return dict(
        calls=len(current),
        reserve_microbrl=len(current) * UNIT,
        estimate_microbrl=known,
        without_usage=unknown,
    )


def run(sha, live):
    HOME.mkdir(exist_ok=True, mode=0o700)
    need(
        not HOME.is_symlink()
        and HOME.stat().st_uid == os.getuid()
        and not HOME.stat().st_mode & 0o077,
        "private_directory",
    )
    with (HOME / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        import tempfile

        dry = Path(tempfile.mkdtemp(prefix="dry-", dir=HOME)) / "Smoke"
        prepare(dry)
        signed_tests(dry)
        smoke = run_case(dry, "Dry", ["oi"], sha)
        need(
            not smoke["flags"] and smoke["calls"] == 2 and smoke["steps"][0]["out"] == 1,
            "dry_fixture_failed",
        )
        print("SMOKE_OK", sha, flush=True)
        if not live:
            return
        now = datetime.now(UTC)
        first = reconciled(sha)
        grant(now)
        directory = HOME / "R18"
        prepare(directory)
        cases = plans(now.astimezone(ZONE).date())
        report = dict(target=TARGET, runner=sha, round="R18", cases={}, status="partial")

        def checkpoint():
            report["usage"] = accounting(directory)
            report["cumulative"] = {k: v + report["usage"][k] for k, v in first.items()}
            tmp = directory / "summary.tmp"
            tmp.write_text(json.dumps(report, indent=2))
            os.replace(tmp, directory / "summary.json")

        checkpoint()
        try:
            priority = ("T11", "T12")
            for case in dict.fromkeys((*priority, *cases)):
                plan = cases[case]
                need(plans(datetime.now(ZONE).date()) == cases, "changed_dates")
                summary = run_case(
                    directory, case, plan, sha, goals(now.astimezone(ZONE).date()).get(case)
                )
                report["cases"][case] = summary
                checkpoint()
                print(case, summary["calls"], summary["flags"], flush=True)
                usage = report["usage"]
                need(
                    usage["calls"] == sum(s["calls"] for s in report["cases"].values())
                    and not usage["without_usage"],
                    "accounting",
                )
                need(
                    not set(summary["flags"])
                    - {
                        "silent",
                        "missing_answer",
                        "no_offer",
                        "incomplete",
                        "missing_visit",
                        "missing_cancel",
                        "interruption_not_reached",
                    },
                    "stop_on_integrity",
                )
            report["status"] = "captured"
        finally:
            checkpoint()


# CP52's existing binaries only. All database paths are new, private and disposable.
NATIVE = OLD.parents[3] / "2026-12-24/execute-integralmente-a-miss-o-52/work/mac/native"
PG_FILES = {
    "bin/initdb": "1625390716e1bd34a2988000551ac0a14ef97e1e3aff801839625df221563543",
    "bin/postgres": "c74c12728fa9e7dfd0e4d29812d6a0af6a171ea0581f7c46e86d72bf0cc76556",
    "lib/postgresql/vector.dylib": (
        "0719b6ee25d6cc4b0b2e264e6102d29126c59b03995b6bea435bfcf21d2559d2"
    ),
    "share/postgresql/extension/vector.control": (
        "83de3012aafd63cd0d3cb3f179b6c7d4f709ed0bbb0f0b1ae3f8789b0b6e6b53"
    ),
    "share/postgresql/extension/vector--0.8.2.sql": (
        "7fb5bb279ef83bf9204bfac7405bb5c9a05e49f5ac7d64d1eb4464d103b80f32"
    ),
}
IMAGE = "pgvector/pgvector@sha256:feb68f4f15446397d8cac7f4fe48fe4586de83160d1fc48b46283312d1a33966"


def check_native():
    for relative, digest in PG_FILES.items():
        with (NATIVE / relative).open("rb") as file:
            need(hashlib.file_digest(file, "sha256").hexdigest() == digest, "native_digest")


def verify_pg(password, process=None):
    import psycopg

    for _ in range(60):
        need(process is None or process.poll() is None, "pg_stopped")
        try:
            with psycopg.connect(
                host="127.0.0.1",
                port=56738,
                user="postgres",
                dbname="postgres",
                password=password,
                connect_timeout=2,
                sslmode="disable",
            ) as db:
                need(db.info.server_version // 10000 == 17, "pg_version")
                db.execute("CREATE EXTENSION vector")
                version, distance = db.execute(
                    "SELECT extversion, '[1,0]'::vector <=> '[0,1]'::vector "
                    "FROM pg_extension WHERE extname='vector'"
                ).fetchone()
                need(version == "0.8.2" and distance == 1, "vector_version")
                db.rollback()
            return
        except psycopg.OperationalError:
            time.sleep(0.5)
    raise RuntimeError("disposable_pg_not_ready")


@contextmanager
def native_db(path, password):
    import signal
    import tempfile

    check_native()
    with tempfile.TemporaryDirectory(prefix="pg59-", dir=path.parent) as temp:
        data = Path(temp) / "data"
        env = {"PATH": os.environ["PATH"], "LC_ALL": "C", "TZ": "America/Sao_Paulo"}
        with (Path(temp) / "private.log").open("xb") as log:
            subprocess.run(
                [
                    str(NATIVE / "bin/initdb"),
                    "-D",
                    str(data),
                    "-U",
                    "postgres",
                    "--no-locale",
                    "--encoding=UTF8",
                    "--auth=scram-sha-256",
                    "--pwfile",
                    str(path),
                    "--no-sync",
                ],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=60,
            )
            server = subprocess.Popen(
                [
                    str(NATIVE / "bin/postgres"),
                    "-D",
                    str(data),
                    "-h",
                    "127.0.0.1",
                    "-p",
                    "56738",
                    "-c",
                    "unix_socket_directories=",
                ],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                verify_pg(password, server)
                yield
            finally:
                if server.poll() is None:
                    server.send_signal(signal.SIGINT)
                    try:
                        server.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        server.send_signal(signal.SIGQUIT)
                        server.wait(timeout=10)


def docker_local():
    # Explicit Unix endpoints per invocation. Never switch the user's active context.
    found = subprocess.check_output(
        ["docker", "context", "ls", "--format", "{{json .}}"], text=True, timeout=10
    )
    contexts = [json.loads(line) for line in found.splitlines() if line.strip()]
    env = {
        k: v
        for k, v in os.environ.items()
        if k in ("HOME", "PATH", "TMPDIR", "LANG", "DOCKER_CONFIG")
    }
    for row in sorted(contexts, key=lambda r: r.get("Current") is not True):
        endpoint = row.get("DockerEndpoint") or ""
        if not endpoint.startswith("unix:///") or row.get("Error"):
            continue
        cmd = ["docker", "--host", endpoint]
        try:
            probe = subprocess.run(
                [*cmd, "info", "--format", "{{.OSType}}"],
                env=env,
                capture_output=True,
                text=True,
                timeout=8,
            )
        except subprocess.TimeoutExpired:
            continue
        if probe.returncode == 0 and probe.stdout.strip() == "linux":
            return cmd, env
    raise RuntimeError("no_local_engine")


@contextmanager
def docker_db(path, password):
    import re

    cmd, env = docker_local()
    container = subprocess.check_output(
        [
            *cmd,
            "run",
            "--rm",
            "--pull=missing",
            "-d",
            "-p",
            "127.0.0.1:56738:5432",
            "-e",
            "POSTGRES_PASSWORD",
            IMAGE,
        ],
        text=True,
        env=dict(env, POSTGRES_PASSWORD=password),
    ).strip()
    need(re.fullmatch("[a-f0-9]{64}", container), "docker_id")
    try:
        verify_pg(password)
        yield
    finally:
        subprocess.run([*cmd, "stop", container], env=env, check=True, stdout=subprocess.DEVNULL)


@contextmanager
def disposable_db():
    import secrets
    from contextlib import ExitStack

    base = ROOT / ".local"
    base.mkdir(mode=0o700, exist_ok=True)
    need(
        not base.is_symlink()
        and not base.stat().st_mode & 0o077
        and base.stat().st_uid == os.getuid(),
        "unsafe_workspace",
    )
    password = secrets.token_urlsafe(36)
    path = base / "pg-owner"
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
        f.write(password + "\n")
    try:
        with ExitStack() as resources:
            try:
                resources.enter_context(native_db(path, password))
                backend = "native"
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                print("NATIVE_UNAVAILABLE", type(exc).__name__, flush=True)
                resources.enter_context(docker_db(path, password))
                backend = "docker"
            print("DATABASE_OK", backend, "PG17 vector-0.8.2", flush=True)
            # Never repeat smoke, billing or any part of R18 on a second backend.
            yield
    finally:
        path.unlink()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["check", "smoke", "live"], nargs="?", default="check")
    args = parser.parse_args()
    sha = check_repo()
    print("CHECK_OK", sha, flush=True)
    if args.mode == "live":
        grant(datetime.now(UTC))
        reconciled(sha)
    if args.mode != "check":
        with disposable_db():
            run(sha, args.mode == "live")


if __name__ == "__main__":
    main()
