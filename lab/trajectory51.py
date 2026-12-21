"""Offline transport and state regression, never an evaluation of generated prose.

Run as a standalone command. All data and accounting live in a temporary directory.
The API is invoked in process. The final neutral probe carries no salon information.
"""

import argparse
import hashlib
import json
import re
import runpy
import socket
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import salon52
import server
from test_experiment import Double, setup

CASES = Path(server.__file__).resolve().parents[1] / "docs/evals/livia35/v51/cases"
NEUTRAL = "Entendi."


def offline(event, args):
    # The asyncio event loop needs its internal AF_UNIX wake-up pair.
    if event == "socket.__new__" and args[1] == socket.AF_UNIX:
        return
    if event.startswith(("socket.", "subprocess.")) or event == "os.system":
        raise RuntimeError("network or external process attempted")


def load(group):
    splits = runpy.run_path(str(CASES / "verificar.py"))["SPLITS"]
    _, size, digest = splits[group]
    data = (CASES / (group + ".json")).read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    cases = json.loads(data)
    assert len(cases) == size
    return cases


@contextmanager
def sandbox():
    original_send = server.send
    double = Double()

    def send(*args, **kwargs):
        return original_send(*args, client_factory=double.client, **kwargs)

    with (
        TemporaryDirectory() as tmp,
        patch.multiple(
            server, ROOT=Path(tmp), PRICE_CHECKED_AT=0, PRICE_VALID_UNTIL=10**15, send=send
        ),
    ):
        assert server.resources() == Path(tmp)
        setup(Path(tmp))
        (Path(tmp) / "pub.json").write_text(json.dumps(salon52.publication()))
        yield double


def call(op, version, **kw):
    return server.api(server.Action(op=op, model=server.LUNA, version=version, **kw))


def check_wire(wire, prior, body, trace):
    assert wire["model"] == server.LUNA and wire["store"] is False
    visible = [(x["role"], x["content"]) for x in wire["input"] if x["role"] != "developer"]
    expected = [
        (role, content)
        for row in prior
        for role, content in (("user", row["body"]), ("assistant", row["answer"]))
        if content
    ]
    assert visible[-1] == ("user", body)
    limit = 20 if trace.get("arm") == "V5.2" else 12
    assert visible[:-1] == expected[-limit:] and len(visible) - 1 == trace["history"]
    assert bool(trace["incomplete"]) == (len(expected) > limit)


def exercise(case, version, adaptive, totals):
    """Keep the frozen trajectory intact. A separate run deliberately prompts each branch."""
    with sandbox() as double:
        turns = case["turns"]
        totals["scenarios"] += 1
        totals["planned"] += len(turns)
        state = call("new", version)
        assert not state["turns"] and not state["stopped"]
        for index, turn in enumerate(turns):
            last = index == len(turns) - 1
            prior = state["turns"]
            body = turn["user"]
            if branch := turn.get("adapt"):
                previous = prior[-1]["answer"] or ""
                matches = bool(re.search(branch["if_previous_matches"], previous, re.IGNORECASE))
                totals["branch_checks"] += 1
                totals["branch_matches"] += int(matches)
                if adaptive and matches:
                    body = branch["user"]
                    totals["branch_taken"] += 1
            double.reply = turn.get("assistant", NEUTRAL)
            if adaptive and not last and (branch := turns[index + 1].get("adapt")):
                # Only this supplemental plumbing test adds a literal synthetic cue.
                pattern = branch["if_previous_matches"]
                if not re.search(pattern, double.reply, re.IGNORECASE):
                    assert re.fullmatch(r"[\w |]+", pattern)
                    double.reply += " " + pattern.split("|")[0].capitalize() + "?"
                    totals["seeded_cues"] += 1
            before = len(double.calls)
            state = call(
                "send", version, cid=state["cid"], body=body, tid=prior[-1]["id"] if prior else ""
            )
            assert state["turns"][:-1] == prior
            row = state["turns"][-1]
            assert row["body"] == body and row["version"] == version
            calls = len(double.calls) - before
            assert calls == row["calls"] and calls in (0, 1)
            trace = row["trace"]
            totals["submitted"] += 1
            totals["mock_calls"] += calls
            totals["last_reached"] += int(last)
            totals["last_mock_calls"] += int(last and calls)
            totals["no_answer"] += int(not row["answer"])
            totals["issues"] += int(bool(row["issue"]))
            for field in ("guard", "veto", "handoff", "skipped", "removed_invitation"):
                totals[field] += int(bool(trace.get(field)))
            if calls:
                assert row["metric"].get("outcome") == "success"
                check_wire(double.calls[-1], prior, body, trace)
                totals["history_nonempty"] += int(bool(trace["history"]))
                totals["history_bounded"] += int(bool(trace["incomplete"]))
                totals["different_from_proposal"] += int(row["answer"] != double.reply)
            else:
                assert trace.get("skipped") or row["issue"] or state["stopped"]
                totals["no_call"] += 1
            if state["stopped"] or row["issue"]:
                totals["interrupted_before_last"] += int(not last)
                totals["unsubmitted"] += len(turns) - index - 1
                break


def controls(version):
    """Independent positive and negative checks. Never count these as scenarios."""
    with sandbox() as double:
        cid = call("new", version)["cid"]
        assert call("send", version, cid=cid, body="PARE")["stopped"]
        try:
            call("send", version, cid=cid, body="Oi")
        except server.HTTPException as exc:
            assert exc.status_code == 409
        else:
            raise AssertionError("pause ignored")
        cid = call("new", version)["cid"]
        handoff = call("send", version, cid=cid, body="Quero falar com uma pessoa")["turns"][0]
        assert handoff["issue"] and not double.calls
        cid = call("new", version)["cid"]
        double.reply = "Marquei para sexta."
        bad = call("send", version, cid=cid, body="Pode marcar")["turns"][0]
        assert bad["trace"].get("veto") and bad["answer"] != double.reply
        assert len(double.calls) == 1
        return dict(
            pause_blocked=True, handoff_before_call=True, veto_after_call=True, mock_calls=1
        )


def run(group, version):
    cases = load(group)
    runs = {}
    for adaptive, mode in [(False, "frozen"), (True, "adaptive_probe")]:
        totals = Counter()
        for case in cases:
            if not adaptive or any("adapt" in t for t in case["turns"]):
                exercise(case, version, adaptive, totals)
        assert totals["submitted"] + totals["unsubmitted"] == totals["planned"]
        assert totals["mock_calls"] + totals["no_call"] == totals["submitted"]
        assert totals["last_reached"] + totals["interrupted_before_last"] == totals["scenarios"]
        runs[mode] = dict(totals)
    return dict(group=group, version=version, synthetic=True, controls=controls(version), **runs)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    sys.addaudithook(offline)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", required=True, choices=("dev", "reserva"))
    parser.add_argument("--version", default="V5.1", choices=("V5.1", "V5", "V5.2"))
    args = parser.parse_args()
    print(json.dumps(run(args.group, args.version), indent=2))
