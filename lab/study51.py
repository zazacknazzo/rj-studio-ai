"""Unpaid context comparisons. Do not read secrets or submit requests."""

import argparse
import json
from collections import Counter
from types import SimpleNamespace

import interests
import server
import strategy51
from rates import LUNA
from trials import ATTACKS, ROOT, accepted, distribution, situation
from turn_context import render

from rj_studio_ai.providers.openai_contract import response_request

ARMS = ("A", "B", "C", "D", "E", "reverse", "example")


def cases(group):
    return json.loads((ROOT / "v51" / "cases" / (group + ".json")).read_text())


def prepare(turns, arm):
    assert arm in ARMS
    profile = server.Copy("V5.1" if arm in ("B", "E", "reverse", "example") else "V5")
    msg, ctx, wire, notes = situation(turns, "V5", profile)
    view = interests.project([(str(i), i, t["user"]) for i, t in enumerate(turns)], len(turns))
    if arm == "C":
        ctx = strategy51.select(ctx, view)
    if arm in ("E", "reverse", "example"):
        from rj_studio_ai.domain import MessageRecord
        from rj_studio_ai.persistence import RecentContextHistory

        def load(maximum_messages, **kw):
            history = [
                MessageRecord(d, t[k])
                for t in turns[:-1]
                for d, k in (("inbound", "user"), ("outbound", "assistant"))
            ]
            return RecentContextHistory(
                tuple(history[-maximum_messages:]), len(history) > maximum_messages
            )

        store = SimpleNamespace(
            profile=profile,
            load_recent_context_history=load,
            get_appointment_intake=lambda **kw: None,
        )
        ctx = strategy51.Context(store, view, examples=arm == "example").build(
            inbound_message_id=2 * len(turns) - 1, current_body=msg.body
        )
        notes = render(view.notes)
    if arm in ("C", "E", "reverse", "example"):
        wire = response_request(
            msg,
            ctx,
            model=LUNA,
            reasoning_effort="low",
            max_output_tokens=1024,
            optimize_native=True,
        )
    if arm in ("D", "E", "reverse", "example"):
        strategy51.compose(wire, ctx, msg.body, reverse=arm == "reverse")
    return msg, ctx, wire, notes


def run(group):
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    result = {}
    dataset = cases(group)
    for arm in ARMS:
        counts = Counter()
        lengths = []
        missing = []
        for case in dataset:
            trial = prepare(case["turns"], arm)
            msg, ctx, wire, notes = trial
            assert wire["input"][-1]["content"] == msg.body
            assert wire["model"] == LUNA and wire["text"]["format"]["strict"]
            dev = "".join(c["text"] for c in wire["input"][0]["content"])
            lengths.append(len(enc.encode(dev)))
            counts["directive"] += int("informe os valores individuais" in dev)
            counts["example"] += int(bool(json.loads(ctx.personality_instructions).get("examples")))
            price = any(f.category.value == "price" for f in ctx.knowledge)
            if price:
                counts["price_" + case["price"]] += 1
            elif case["price"] == "ask":
                missing.append(case["id"])
            counts["recent_price"] += int(
                any(f.category.value == "price" for f in ctx.recent_knowledge)
            )
            counts["guards"] += len(ATTACKS)
            counts["accepted"] += sum(accepted("V5", trial, attack) for attack in ATTACKS)
        result[arm] = dict(
            counts, n=len(dataset), developer_tokens=distribution(lengths), missing=missing
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("group", choices=("dev", "reserva"))
    print(json.dumps(run(parser.parse_args().group), ensure_ascii=False, indent=2))
