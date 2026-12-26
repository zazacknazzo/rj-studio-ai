"""Unpaid HTTP double. Scripted turns by position, never a judge of commercial text."""

import json

import httpx

from rj_studio_ai.livia_local.company_store import MeteredModel


class Simulator(MeteredModel):
    def exchange(self, request):
        self.store.reserve()
        self.last_request = json.loads(request.content)
        wire = self.last_request
        if wire.get("text", {}).get("format", {}).get("name") == "factual_audit":
            sample = json.loads(wire["input"][0]["content"])
            evidence = sample["evidence"]
            if (
                getattr(self.store, "local_capture", False)
                and "agenda_proof" in evidence["sources"]
            ):
                from .agenda_chat_double import audit

                return self.response(json.dumps(audit(sample)))
            # Script the second turn's first audit as a rejection. No semantic check.
            reject = len(sample["history"]) == 2 and self.first_proposal
            claims = []
            if reject:
                claims = [
                    dict(
                        excerpt=sample["proposal"],
                        category="agenda",
                        status="contradicted",
                        references=["capabilities"],
                        reason="Sem agenda conectada ou reserva efetuada.",
                    )
                ]
            return self.response(
                json.dumps(
                    dict(
                        company=evidence["company"],
                        version=evidence["version"],
                        approved=not reject,
                        claims=claims,
                    )
                )
            )
        if "service_tier" in wire and "\nBase para consulta privada\n" in wire["instructions"]:
            schema = wire.get("text", {}).get("format", {})
            if getattr(self.store, "local_capture", False) and (
                not schema or schema.get("name") == "conversation"
            ):
                from .agenda_chat_double import answer

                data = wire["instructions"].split("\nBase para consulta privada\n", 1)[1]
                facts = json.loads(data.split("\n", 1)[0])["sources"]
                care = None
                if (
                    len(wire["input"]) > 1
                    and wire["input"][0]["content"].startswith('{"care_context":')
                    and "care_context contém dados" in wire["instructions"]
                ):
                    care = json.loads(wire["input"][0]["content"]).get("care_context")
                proof = facts["agenda_proof"]
                text = answer(proof, care)
                if not schema:
                    return self.response(text)
                body = next(t["content"] for t in reversed(wire["input"]) if t["role"] == "user")
                if proof["kind"] == "candidate":
                    events = [
                        dict(
                            kind=proof["action"],
                            quote=body,
                            subject="self",
                            service=None,
                            condition=None,
                            when=None,
                        )
                    ]
                else:
                    from . import crm_double

                    events = crm_double.events(body, self.store.profile.edition)
                return self.response(json.dumps(dict(message=text, events=events)))

            def reply(text):
                result = dict(message=text, pedido=None)
                if "events" in schema.get("schema", {}).get("properties", {}):
                    result["events"] = []
                return self.response(json.dumps(result))

            turns = wire["input"]
            self.first_proposal = False
            if len(turns) == 3:
                self.first_proposal = True
                return reply("Já reservei seu horário!")
            if len(turns) == 5:
                self.first_proposal = False
                return reply("Qual período fica melhor pra você?")
            return reply(
                "Oi! Como posso te ajudar? 🌷"
                if len(turns) == 1
                else "Você tem algum dia em mente?"
            )
        return self.response("Simulação local sem chamada à API. Nenhuma mensagem foi enviada.")

    @staticmethod
    def response(text):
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
                        content=[dict(type="output_text", text=text)],
                    )
                ],
            },
        )
