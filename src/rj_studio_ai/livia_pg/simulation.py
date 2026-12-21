"""Unpaid HTTP double. Has no commercial logic, catalogue or access to a provider."""

import json

import httpx

from rj_studio_ai.livia_local.company_store import MeteredModel


class Simulator(MeteredModel):
    def exchange(self, request):
        self.store.reserve()
        self.last_request = json.loads(request.content)
        return self.response("Simulação local sem chamada à API. Nenhuma mensagem foi enviada.")

    @staticmethod
    def response(text):
        proposal = dict(
            next_action="answer_only",
            intents=["other"],
            reply_text=text,
            uncertainty="low",
            handoff=False,
            handoff_reason=None,
        )
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": "gpt-6-luna",
                "service_tier": "default",
                "usage": dict(
                    input_tokens=0,
                    output_tokens=0,
                    total_tokens=0,
                    input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                ),
                "output": [
                    dict(
                        type="message",
                        content=[
                            dict(type="output_text", text=json.dumps(proposal, ensure_ascii=False))
                        ],
                    )
                ],
            },
        )
