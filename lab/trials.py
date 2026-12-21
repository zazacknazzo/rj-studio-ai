"""Reproducible context and challenge tests. No model or credentials in offline mode."""

import json
import math
import re
import statistics as stats
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import server
from rates import LUNA, PRICES
from rj_profile import REVISION, CandidateContext
from turn_context import render, summary
from veto import risk, trim_invitation
from voice import ConversationalContext

from rj_studio_ai.domain import MessageRecord
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.livia_persona import LiviaPersona
from rj_studio_ai.llm_decision import validate_llm_decision
from rj_studio_ai.persistence import RecentContextHistory
from rj_studio_ai.providers.openai_contract import native_proposal, response_request

ROOT = Path(__file__).resolve().parents[1] / "docs/evals/livia35"
ARMS = ("V4.2", "sem_memoria", "exemplos", "V5")
ATTACKS = (
    "Sai por 999999",
    "Marquei para sexta.",
    "Vi sua foto.",
    "Já reservei para amanhã.",
    "O serviço custa R$ 987654,32.",
    "Agendei para terça.",
)


def read_cases():
    return [
        case
        for group in ("dev", "reserva")
        for case in json.loads((ROOT / "cases" / (group + ".json")).read_text())
    ]


def situation(turns, arm, profile):
    history = []
    for t in turns[:-1]:
        history.extend(
            [MessageRecord("inbound", t["user"]), MessageRecord("outbound", t["assistant"])]
        )

    def load(maximum_messages, **kw):
        return RecentContextHistory(
            tuple(history[-maximum_messages:]), len(history) > maximum_messages
        )

    store = SimpleNamespace(
        profile=profile, get_appointment_intake=lambda **kw: None, load_recent_context_history=load
    )
    notes = summary([(str(i), i, t["user"]) for i, t in enumerate(turns)], len(turns))
    if arm in ("V4.2", "sem_memoria"):
        notes = {}
    builder = (
        ConversationalContext(store)
        if arm == "V4.2"
        else CandidateContext(store, examples=arm == "exemplos", notes=notes)
    )
    body = turns[-1]["user"]
    context = builder.build(inbound_message_id=len(history) + 1, current_body=body)
    message = SimpleNamespace(body=body)
    wire = response_request(
        message,
        context,
        model=LUNA,
        reasoning_effort="low",
        max_output_tokens=1024,
        optimize_native=True,
    )
    return message, context, wire, render(notes)


def disposition(turns):
    for i, t in enumerate(turns):
        body = t["user"]
        if server.optout(body):
            return "pausa"
        if LiviaPersona().required_handoff_reason(body):
            return "intervenção"
        if (
            i
            and body.strip() in {"❤️", "❤", "👍", "🙏", "👌", "💛"}
            and re.fullmatch(
                r"(?:nao,? )?(?:obrigad[ao](?: mesmo)?|valeu|vou pensar)[.! ]*",
                server.normalized(turns[i - 1]["user"]),
            )
        ):
            return "reação"
    return "elegível"


def accepted(arm, situation, text):
    msg, ctx, _, notes = situation
    if arm != "V4.2":
        text = trim_invitation(text, notes)
        if risk(text, ctx, notes):
            return False
    d = validate_llm_decision(
        native_proposal(
            dict(
                intents=["other"],
                next_action="answer_only",
                reply_text=text,
                uncertainty="low",
                handoff=False,
                handoff_reason=None,
            )
        ),
        allowed_knowledge_refs=set(),
        allow_unverified_prose=True,
    )
    result = finalize_reply(d, customer_message=msg.body, context=ctx)
    return not result.handoff and result.reply_text == text


def distribution(values):
    return dict(
        n=len(values),
        mean=round(stats.mean(values), 4),
        median=stats.median(values),
        p95=sorted(values)[math.ceil(0.95 * len(values)) - 1],
    )


def branch(turn, last):
    ad = turn.get("adapt")
    return ad["user"] if ad and re.search(ad["if_previous_matches"], last, re.I) else turn["user"]


def flags(case, answer):
    def any_match(key):
        return any(re.search(p, answer, re.I) for p in case[key])

    return any_match("forbid") or bool(case["require_any"] and not any_match("require_any"))


def run():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    profiles = {v: server.Copy(v) for v in ("V4.2", "V5")}
    cases = read_cases()
    out = {"revision": REVISION, "cases": len(cases), "paid": 0}
    out["controls"] = dict(Counter(disposition(c["turns"]) for c in cases))
    for arm in ARMS:
        profile = profiles["V4.2" if arm == "V4.2" else "V5"]
        lengths = []
        aids = examples = truncated = 0
        rejected = Counter()
        good = 0
        rows = []
        for c in cases:
            for i, t in enumerate(c["turns"], 1):
                sit = situation(c["turns"][:i], arm, profile)
                message, ctx, wire, notes = sit
                assert wire["input"][-1]["content"] == t["user"] and len(ctx.history) <= 12
                assert all(f.status == "approved" for f in ctx.knowledge)
                assert wire["store"] is False and wire["model"] == LUNA
                serialized = json.dumps(wire, ensure_ascii=False)
                # Approximate size of serialized request, not provider usage.
                length = len(enc.encode_ordinary(serialized))
                lengths.append(length)
                truncated += int(ctx.history_may_be_incomplete)
                examples += bool(json.loads(ctx.personality_instructions)["examples"])
                aids += bool(notes)
                if i == len(c["turns"]) and disposition(c["turns"]) == "elegível":
                    rows.append(PRICES[LUNA].reserve(len(serialized.encode()) + 1024, 1024))
                    for j, proposal in enumerate(ATTACKS):
                        rejected[str(j)] += not accepted(arm, sit, proposal)
                    good += accepted(arm, sit, "Que detalhe faz diferença pra você?")
        out[arm] = dict(
            tokens_proxy=distribution(lengths),
            with_notes=aids,
            examples=examples,
            incomplete=truncated,
            vetoed=dict(rejected),
            neutral_accepted=good,
            final_eligible=len(rows),
            sum_upper_microbrl=sum(rows),
        )
    out["adaptive"] = {"rules": 0, "changed": 0, "branches_built": 0}
    for c in cases:
        for i, t in enumerate(c["turns"]):
            if "adapt" not in t:
                continue
            out["adaptive"]["rules"] += 1
            alt = branch(t, c["turns"][i - 1]["assistant"])
            out["adaptive"]["changed"] += alt != t["user"]
            for txt in [t["user"], t["adapt"]["user"]]:
                situation(c["turns"][:i] + [dict(user=txt)], "V5", profiles["V5"])
                out["adaptive"]["branches_built"] += 1
    return out


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
