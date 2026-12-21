"""Replay the entire measured panel with the original structured proposals, no network."""

import json
import sys

import metrics52
import server
from trajectory51 import offline, sandbox


def recheck():
    changes = {}
    panel = metrics52.read()
    seen = calls = 0
    for name, turns in panel.items():
        if not name.startswith("ready-F-"):
            continue
        with sandbox() as double, server.connect() as db:
            cid = server.create(db, "Replay", "V5.2")
            for i, t in enumerate(turns):
                prefix = t["version"] == "Contexto"
                trace = t["trace"]
                double.reply = (
                    t["answer"] if prefix else trace.get("proposal", {}).get("reply_text", ".")
                )
                double.offers = trace.get("offers", [])
                double.native = trace.get("proposal")
                before = len(double.calls)
                server.send(db, cid, "B" if prefix else "V5.2", t["body"], "synthetic")
                result = server.state(db, cid)["turns"][-1]
                if prefix:
                    assert result["answer"] == t["answer"]
                    continue
                seen += 1
                assert len(double.calls) - before == t["calls"]
                if t["calls"]:
                    calls += 1
                    # Earlier displayed text may change after a safety fix, never the
                    # publication, instructions, schema, current body or order of roles.
                    wire = double.calls[-1]
                    expected = trace["wire"]
                    assert wire["input"][0] == expected["input"][0]
                    assert wire["input"][-1] == expected["input"][-1]
                    assert [r["role"] for r in wire["input"]] == [
                        r["role"] for r in expected["input"]
                    ]
                    assert dict(wire, input=None) == dict(expected, input=None)
                if result["answer"] != t["answer"]:
                    changes[name + "/" + str(i + 1)] = result["answer"]
                assert result["issue"] == t["issue"]
    return dict(turns=seen, proposals=calls, changed=changes)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    sys.addaudithook(offline)
    print(json.dumps(recheck(), ensure_ascii=False, indent=2))
