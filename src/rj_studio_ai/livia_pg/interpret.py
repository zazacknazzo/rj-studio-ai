"""Subject-level observations from the author. No credentials, destinations or permissions."""

import os
from typing import Literal

from pydantic import BaseModel, ConfigDict


def mode():
    value = os.environ.get("LIVIA_INTERPRETATION", "off")
    if value not in ("off", "observe", "apply", "contextual"):
        raise ValueError("interpretation_mode")
    return value


class Observation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    kind: Literal[
        "interest",
        "objection",
        "withdraw",
        "callback",
        "refuse",
        "query",
        "compare",
        "hypothesis",
        "choose",
        "replace",
        "uncertain",
        "book",
        "reschedule",
        "cancel",
        "confirm",
        "introduction",
        "check_request",
        "preference",
        "revoke",
        "temporary",
    ]
    service: str | None
    quote: str
    when: str | None
    condition: str | None
    subject: Literal["self", "other", "unknown"]


class Conversation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    message: str
    events: list[Observation]


GUIDE = """
Escreva a fala inteira em message. Em events registre só o que a cliente expressou
neste turno, por assunto. [] é normal. Nada disso executa uma operação.
quote é um trecho literal da fala ATUAL que inclua negações e condições. when e
condition são trechos literais ou null. subject identifica de quem se trata.
service é o id publicado sem prefixo, ou null para escopo geral ou desconhecido.
Histórico esclarece referências, nunca renova consentimento.
Diferencie query, compare, interest, choose, hypothesis e uncertain. Na troca
use withdraw para o que saiu e replace para o novo. Uma recusa de contato
(refuse) não desfaz o interesse. callback só se ela pediu que a chamemos,
um por assunto pertinente. Se ela diz que ela mesma vai procurar o salão, use refuse para proteger
a iniciativa dela. Isso por si só não retira o serviço.
objection só para objeção de preço explícita, nunca por silêncio.
Represente a parte decidida do pedido mesmo que outro detalhe esteja em dúvida.
uncertain é incerteza sobre o assunto ou a ação, não receio de um resultado.
introduction indica apresentação pelo próprio nome, nunca profissão ou descrição.
Ao preencher pedido para a equipe conferir, registre check_request com o trecho
atual que pede a conferência ou muda uma preferência. Separe preference, revoke e temporary.
book, reschedule, cancel e confirm exigem autorização expressa da visita
inteira já oferecida. Preferência de horário e pergunta não são autorizações.
Se houver condição ou dúvida, preserve-a. Nunca invente um dado para preencher campos."""


def grounded(proposals, message):
    """Never turn an invented excerpt or a partial model failure into a no-op approval."""
    unique = []
    for item in proposals:
        parts = [item.quote, *(p for p in (item.when, item.condition) if p is not None)]
        if any(not p.strip() or p not in message for p in parts):
            return None
        event = item.model_dump()
        if event not in unique:
            unique.append(event)
    return unique


def reconcile(desk, db, inbound, row):
    """Caller still owns the newest inbound and holds the channel fence."""
    if mode() == "contextual":
        from . import crm52

        return crm52.reconcile(desk, db, inbound, row)
    if mode() != "apply" or "events" not in row or row["status"] == "superseded":
        return
    from . import crm, memory

    token = row.get("care_snapshot")
    if token and not memory.unchanged(db, token):
        row.update(status="superseded", final=None)
        return
    applied = crm.resolve(desk, db, inbound, row["events"], approved=row["status"] == "approved")
    if applied and row["status"] == "approved":
        crm.apply_introduction(db, inbound, row["events"])
    if token:
        # A lead can change the set of applicable fields. Only the same, locked
        # transaction may advance this snapshot. Never mask a prior human edit.
        row["care_snapshot"] = token[0], memory.fingerprint(db, token[0])
