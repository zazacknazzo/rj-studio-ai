"""Structured first-access request. The host owns credentials, transport and spend."""

import json

from fastapi import HTTPException

from .guide import ModelAnswer


def schema():
    document = ModelAnswer.model_json_schema()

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
        spec = dict(name="primeiro_acesso", strict=True, schema=schema())
        request = dict(
            model="gpt-4.1-mini",
            messages=[dict(role="system", content=prompt), dict(role="user", content=message)],
            store=False,
            temperature=0.3,
            response_format=dict(type="json_schema", json_schema=spec),
            max_completion_tokens=1600,
        )
        data = json.loads(message)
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
