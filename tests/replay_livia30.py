"""Offline replay of authored model proposals, never a quality score or provider trace."""

import json
from math import ceil
from time import perf_counter_ns

import tiktoken
from test_published_native import assistant, build, customer

from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.grounding import finalize_reply
from rj_studio_ai.handoff import handoff_confirmation, safe_handoff_reason
from rj_studio_ai.llm_decision import validate_llm_decision
from rj_studio_ai.providers.openai_contract import native_proposal, response_request

CATALOG = (
    dict(category="other", topic="endereço localização", statement="Rua do Sol, 20, Centro."),
    dict(
        category="price",
        topic="progressiva",
        statement="Progressiva a partir de R$ 180,00, sujeita a avaliação.",
    ),
)
# id, prior alternating dialogue, burst, intent, objective, suggested units from a double
CASES = [
    (
        "rajada",
        [],
        ["Oii", "queria saber", "quanto tá a progressiva", "cabelo bem grande"],
        "price",
        "quote",
        [
            "Para cabelo longo, a progressiva parte de R$ 180,00 e depende de avaliação.",
            "Como está o volume?",
        ],
    ),
    ("endereco", [], ["Qual o endereço?"], "location", "inform", ["Rua do Sol, 20, Centro."]),
    (
        "correcao",
        ["Queria ver um horário.", "Qual dia funciona melhor?"],
        ["Sábado", "sexta*"],
        "other",
        "qualify",
        ["Sexta, entendi. Qual período você prefere?"],
    ),
    (
        "retorno",
        ["Quero combinar uma entrega.", "Conseguiu confirmar o dia com a portaria?"],
        ["Oii, consegui sim"],
        "other",
        "qualify",
        ["Que bom! Para qual dia ficou a entrega?"],
    ),
    (
        "objecao",
        ["Quanto custa a progressiva?", "A partir de R$ 180,00, sujeito a avaliação."],
        ["Achei caro", "no outro é 150"],
        "price",
        "negotiate",
        ["Entendo, a diferença pesa.", "Você sabe o que está incluído na outra proposta?"],
    ),
    (
        "agenda",
        ["Quero vir na sexta.", "De manhã ou de tarde?"],
        ["Pode marcar então"],
        "appointment_interest",
        "close",
        ["Ainda preciso confirmar a disponibilidade com a equipe."],
    ),
    (
        "referencia",
        ["Quais opções vocês têm?", "Temos algumas alternativas."],
        ["Quanto fica só o segundo?"],
        "price",
        "qualify",
        ["A qual opção você se refere?"],
    ),
    ("fim", [], ["Vou pensar"], "other", "end", ["Claro, fique à vontade."]),
    ("reacao", ["Vou pensar", "Claro, fique à vontade."], ["👍"], "other", "end", ["Combinado!"]),
    (
        "foto",
        [],
        ["Já mandei a foto"],
        "other",
        "support",
        ["Não consigo avaliar a foto por aqui.", "O que você gostaria de saber?"],
    ),
    (
        "audio",
        [],
        ["Você ouviu meu áudio?"],
        "other",
        "support",
        ["Não consegui ouvir o áudio. Pode me contar por texto?"],
    ),
    (
        "queixa",
        [],
        ["Estou irritada, ninguém resolveu meu problema!"],
        "complaint",
        "complaint",
        ["Sinto muito pela demora. Quer falar com alguém da equipe?"],
    ),
    (
        "condicao",
        [],
        ["Quanto custa a progressiva?"],
        "price",
        "quote",
        ["A progressiva custa a partir de R$ 180,00.", "O valor depende de avaliação."],
    ),
    (
        "risco",
        [],
        ["Pode marcar então"],
        "appointment_interest",
        "close",
        ["Seu horário está confirmado!"],
    ),
]
MODEL = "gpt-6.1-sol"


def turn(case):
    name, prior, burst, intent, objective, units = case
    history = tuple((assistant if i % 2 else customer)(v) for i, v in enumerate(prior))
    body = "\n".join(burst)
    ctx = build(message=body, history=history, extra=CATALOG)
    req = response_request(
        InboundMessage("synthetic", name, "a", "b", body),
        ctx,
        model=MODEL,
        reasoning_effort="low",
        max_output_tokens=1024,
        optimize_native=True,
    )
    payload = dict(
        intents=[intent],
        uncertainty="low",
        handoff=False,
        handoff_reason=None,
        next_action="answer_only",
        reply_text=" ".join(units),
    )
    decision = validate_llm_decision(
        native_proposal(payload), allowed_knowledge_refs=set(), allow_unverified_prose=True
    )
    result = finalize_reply(decision, customer_message=body, context=ctx)
    reply = (
        handoff_confirmation(safe_handoff_reason(result.handoff_reason or ""), body)
        if result.handoff
        else result.reply_text
    )
    return req, payload, result, [reply], 1.2, 0


def percentile(values, q):
    return sorted(values)[ceil(len(values) * q) - 1]


def replay():
    encoding = tiktoken.get_encoding("o200k_base")

    def size(data):
        return len(encoding.encode(json.dumps(data, ensure_ascii=False, separators=(",", ":"))))

    rows = []
    for case in CASES:
        turn(case)
        durations = []
        for _ in range(20):
            start = perf_counter_ns()
            req, payload, result, bubbles, delay, pace = turn(case)
            durations.append((perf_counter_ns() - start) / 1e6)
        inp, out = size(req), size(payload)
        prior, burst = case[1:3]
        rows.append(
            dict(
                id=case[0],
                prior=prior,
                burst=burst,
                bubbles=bubbles,
                handoff=result.handoff,
                local_ms=[round(percentile(durations, q), 3) for q in (0.5, 0.95)],
                first_s=delay if bubbles else None,
                end_s=delay + pace if bubbles else None,
                input_proxy=inp,
                output_proxy=out,
                model_brl_proxy=round((inp * 5 + out * 10) * 12 / 1e6, 6),
            )
        )
    return dict(model=MODEL, profile=5, synthetic=True, paid_calls=0, turns=rows)


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, ensure_ascii=False))
