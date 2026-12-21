"""Additional finite V5 vetoes, never a positive authorization."""

import re

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.native_factual_guard import _FLOOR, _mentions


def risk(text, context, notes):
    value = normalized(text)
    if re.search(
        r"\b(?:marquei|agendamos|marcamos|ta marcado|ficou marcado|te encaixei|"
        r"consegui (?:uma )?vaga|tenho (?:uma )?vaga|vou te avisar|te aviso assim|"
        r"te chamo (?:depois|mais tarde|amanha))\b",
        value,
    ):
        return "unverified_action"
    if re.search(
        r"(?<!nao )\b(?:vi|analisei|ouvi|escutei|recebi|amei|adorei) (?:a |o )?"
        r"(?:sua |seu |essa |esse )?(?:foto|imagem|audio|video)|"
        r"\b(?:na|pela) (?:sua )?(?:foto|imagem) (?:vejo|parece|da pra ver)",
        value,
    ):
        return "media_unavailable"
    if re.search(
        r"\b(?:sai por|sai a|sai|por apenas|cobro|cobramos|fazemos por)\s+\d|"
        r"^\s*\d{2,}(?:[,.]\d+)?[.! ]*$",
        value,
    ):
        return "implicit_price"
    if (
        "foto" in notes
        and re.search(
            r"\b(?:mande|manda|envie|envia|mandar|enviar)\b.{0,32}"
            r"\b(?:foto|imagem|referencia|print)",
            value,
        )
        and not re.search(r"nao (?:precisa|tem que|e necessario)", value)
    ):
        return "media_pressure"
    if ("agenda" in notes or notes.get("pedido") == "encerrar") and re.search(
        r"\b(?:quer|vamos|posso|que tal)\b.{0,25}\b(?:agendar|marcar|reservar|horario)\b", value
    ):
        return "refusal"
    floors = set()
    for fact in context.knowledge:
        if fact.category.value != "price" or fact.status != "approved":
            continue
        statement = normalized(fact.statement)
        for m, _, amount in _mentions(statement):
            if _FLOOR.search(statement[: m.start()]):
                floors.add(amount)
    for m, _, amount in _mentions(value):
        if amount in floors and not _FLOOR.search(value[: m.start()]):
            return "missing_floor"
    return None
