"""D only. Revocable service observations, never authority for an action or claim."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from rj_studio_ai.conversational_surface import normalized


class Change(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    pessoa: Literal["cliente", "mãe", "irmã", "filha", "outra", "incerta"]
    servico: Literal["luzes", "corte", "escova", "progressiva", "coloração", "manicure", "pedicure"]
    estado: Literal["interesse", "hipótese", "cancelado", "correção"]
    trecho: str = Field(min_length=2, max_length=110)


def extend(wire, observations):
    schema = wire["text"]["format"]["schema"]
    schema["properties"]["mudancas"] = {
        "type": "array",
        "maxItems": 5,
        "items": Change.model_json_schema(),
    }
    schema["required"].append("mudancas")
    wire["input"][0]["content"][0]["text"] += """
Em mudancas, só alterações de interesse explícitas na última fala da cliente, com trecho
literal contendo o serviço. Nada novo ou dúvida sobre o sentido, use []. Em transferência,
cancele o anterior e corrija o destino. Hipótese nunca é decisão. Notas anteriores são
falíveis, não comprovam fatos nem autorizam ações. Correção atual e diálogo prevalecem."""
    if observations:
        wire["input"][0]["content"].append(
            dict(
                type="input_text",
                text="Notas anteriores " + json.dumps(observations, ensure_ascii=False),
            )
        )
    return wire


def supported(changes, body):
    if not isinstance(changes, list) or len(changes) > 5:
        return []
    valid = []
    for raw in changes:
        try:
            c = Change.model_validate(raw)
        except ValidationError:
            continue
        if c.trecho not in body or normalized(c.servico) not in normalized(c.trecho).split():
            continue
        if c.pessoa in {"mãe", "irmã", "filha"} and normalized(c.pessoa) not in normalized(body):
            continue
        valid.append(c.model_dump())
    return valid


def recall(db, cid, profile, now):
    # Lab chat has one immutable participant. Discard invalidated or partial turns.
    rows = db.execute(
        """select t.id,t.trace,t.body from turns t join origins o on t.id=o.tid
    where t.chat=? and o.revision=? and o.profile='D' and o.at>? and o.at<=?
    and t.answer is not null and t.issue is null order by t.rowid desc limit 32""",
        (cid, profile.version, now - 14 * 86400, now),
    ).fetchall()
    state = {}
    for tid, raw, body in reversed(rows):
        trace = json.loads(raw or "{}")
        if trace.get("business") != profile.name or trace.get("source") != tid:
            continue
        for c in supported(trace.get("changes"), body):
            key = (c["pessoa"], c["servico"])
            state[key] = c["estado"]
    return [[*key, status] for key, status in state.items()]
