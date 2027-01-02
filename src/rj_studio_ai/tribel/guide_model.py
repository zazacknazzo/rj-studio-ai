"""Structured first-access request. The host owns credentials, transport and spend."""

import json

from fastapi import HTTPException

from .guide import Dialogue, ModelAnswer


def schema(output=ModelAnswer):
    document = output.model_json_schema()

    def visit(node):
        if isinstance(node, list):
            for item in node:
                visit(item)
        if not isinstance(node, dict):
            return
        node.pop("title", None)
        node.pop("default", None)
        if node.get("type") == "object":
            node["required"] = list(node["properties"])
            node["additionalProperties"] = False
        for child in node.values():
            visit(child)

    visit(document)
    return document


def structured(transport):
    def generate(prompt, message):
        data = json.loads(message)
        writing = data.get("stage") == "redacao"
        document = schema(Dialogue if writing else ModelAnswer)
        if writing:
            choices = ["dialogo", *data["pendencias"]]
            if not data["pendencias"]:
                choices.append("revisao")
            if "servicos" in choices and data["facts"].get("services"):
                choices.append("tempos")
            document["properties"]["foco"] = {"type": "string", "enum": choices}
        spec = dict(name="primeiro_acesso", strict=True, schema=document)
        request = dict(
            model="gpt-5.4-mini",
            messages=[dict(role="system", content=prompt), dict(role="user", content=message)],
            store=False,
            reasoning_effort="low",
            response_format=dict(type="json_schema", json_schema=spec),
            max_completion_tokens=1600 if writing else 3200,
        )
        while True:
            request["messages"][1]["content"] = json.dumps(
                data, ensure_ascii=False, separators=(",", ":")
            )
            payload = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()
            if len(payload) <= 16000:
                break
            if not data.get("recent"):
                raise HTTPException(422, "Resuma a mensagem ou envie menos serviços.")
            del data["recent"][:2]
        return transport(payload)

    return generate
