"""Only the Responses HTTP boundary is simulated. The core still decides and renders."""

import json
import re

import httpx

from rj_studio_ai.livia_local.company_store import MeteredModel
from rj_studio_ai.salon_knowledge import _terms


class Simulator(MeteredModel):
    def exchange(self, request):
        response = super().exchange(request)
        payload = self.last_request
        text = payload["input"][-1]["content"]
        words = _terms(text)
        instructions = payload["instructions"]
        data = response.json()
        content = data["output"][0]["content"][0]
        proposal = json.loads(content["text"])
        candidates = []
        for ref, category, topic in re.findall(
            r"(?m)^id: (pilot-[a-z]+-[a-f0-9]{16})\ncategory: (\w+)\ntopic: ([^\n]+)", instructions
        ):
            specific = _terms(topic.split(" · ")[0]) & words
            relevant = _terms(topic) & words
            if category == "price" and not (
                specific
                - {"valor", "preco", "quanto", "custa", "para", "por", "com", "uma", "dos", "das"}
            ):
                continue
            if not relevant:
                continue
            price = category == "price" and bool(words & {"preco", "valor", "quanto", "custa"})
            candidates.append((int(price), len(specific), len(relevant), ref, category))
        candidates.sort(reverse=True)
        if candidates and (len(candidates) == 1 or candidates[0][:3] != candidates[1][:3]):
            _, _, _, ref, category = candidates[0]
            intent = {"hours": "hours", "service": "service_information", "price": "price"}.get(
                category, "other"
            )
            proposal.update(
                intents=[intent],
                knowledge_refs=[ref],
                reply_parts=[dict(kind="fact", knowledge_ref=ref)],
            )
        elif len(payload["input"]) == 1 and not candidates and '"tone":"elegante"' in instructions:
            proposal["reply_parts"] = [
                dict(kind="phrase", phrase="formal_greeting"),
                dict(kind="phrase", phrase="help"),
            ]
        content["text"] = json.dumps(proposal, ensure_ascii=False)
        return httpx.Response(200, json=data)
