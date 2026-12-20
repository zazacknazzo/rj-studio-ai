"""Compare requests offline; prints aggregate counts, never private salon facts.

Optional --versions-db opens an existing snapshot database READ ONLY. Install
tiktoken separately for the o200k_base token proxy; it is not a runtime dependency.
These are serialized-payload proxies, not server input-token counts or cache hits.
"""

import argparse
import json
import sqlite3
from pathlib import Path

import tiktoken

from rj_studio_ai.conversation_context import ConversationContext, ConversationTurn
from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.knowledge_versions import Personality, SnapshotKnowledge
from rj_studio_ai.providers.openai_contract import response_request
from rj_studio_ai.salon_knowledge import SalonKnowledgeRepository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--versions-db", type=Path)
    args = parser.parse_args()
    if args.versions_db:
        with sqlite3.connect(args.versions_db.resolve().as_uri() + "?mode=ro", uri=True) as c:
            row = c.execute(
                "SELECT document FROM versions WHERE id=(SELECT version FROM active)"
            ).fetchone()
        document = json.loads(row[0])
        facts = SnapshotKnowledge(document["facts"]).load()
        personality = Personality.model_validate(document["personality"])
    else:
        facts = SalonKnowledgeRepository(Path("knowledge/rj_studio.yaml")).load()
        personality = Personality(response_mode="llm")
    encoding = tiktoken.get_encoding("o200k_base")
    results = []
    scenarios = [
        ("greeting", (), "Oi!"),
        ("price", (), "Quanto custa o serviço para cabelo longo?"),
        (
            "clarification",
            (
                ConversationTurn("customer", "Quero saber o preço."),
                ConversationTurn("assistant", "Qual serviço você procura?"),
            ),
            "Como assim?",
        ),
        ("human", (), "Quero falar com uma pessoa da equipe."),
        ("technical_risk", (), "Meu couro cabeludo está ardendo."),
    ]
    for label, history, body in scenarios:
        context = ConversationContext(
            history, facts, response_mode="llm", personality_instructions=personality.instructions()
        )
        message = InboundMessage("synthetic", "one", "synthetic", "synthetic", body)
        row = {"case": label}
        for optimized in (False, True):
            request = response_request(
                message,
                context,
                model="gpt-6.1-sol",
                reasoning_effort="low",
                max_output_tokens=1024,
                optimize_native=optimized,
            )
            serialized = json.dumps(request, ensure_ascii=False, separators=(",", ":"))
            row["after" if optimized else "before"] = {
                "bytes": len(serialized.encode()),
                "token_proxy": len(encoding.encode(serialized)),
            }
        row["reduction_percent"] = round(
            100 * (1 - row["after"]["token_proxy"] / row["before"]["token_proxy"]), 2
        )
        results.append(row)
    print(
        json.dumps(
            {
                "facts_preserved": len(facts),
                "tokenizer": "o200k_base",
                "measurement": "offline serialized payload proxy; no provider calls",
                "cases": results,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
