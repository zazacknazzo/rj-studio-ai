"""Replay the entire measured panel with the original structured proposals, no network."""

import json
import sys

import metrics52
import server
from trajectory51 import offline, sandbox


def recheck():
    changes = {}
    panel = metrics52.read()
    assert sum(k.startswith("full-F-") for k in panel) == 26
    seen = calls = 0
    for name, turns in panel.items():
        if not name.startswith("full-F-"):
            continue
        with sandbox() as double, server.connect() as db:
            cid = server.create(db, "Replay", "V5.2")
            for i, t in enumerate(turns):
                prefix = t["version"] == "Contexto"
                trace = t["trace"]
                double.reply = (
                    t["answer"] if prefix else trace.get("proposal", {}).get("reply_text", ".")
                )
                if trace.get("quote_only"):
                    double.reply = None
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
                    actual, expected = double.calls[-1], trace["wire"]
                    # The previous displayed response can change in the replay.
                    assert dict(actual, input=None) == dict(expected, input=None)
                    for current, prior in zip(actual["input"], expected["input"], strict=True):
                        assert current["role"] == prior["role"]
                        if prior["role"] != "assistant":
                            assert current == prior
                if result["answer"] != t["answer"]:
                    changes[name + "/" + str(i + 1)] = result["answer"]
                if result["issue"] != t["issue"]:
                    assert t["issue"] in {"Falha ao gerar resposta", "Informação sem confirmação"}
                    assert not result["issue"] and result["answer"] != t["answer"]
    return dict(turns=seen, proposals=calls, changed=changes)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    sys.addaudithook(offline)
    print(json.dumps(recheck(), ensure_ascii=False, indent=2))
