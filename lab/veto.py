"""Additional finite V5 vetoes, never a positive authorization."""

import re

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.native_factual_guard import _FLOOR, _mentions


def risk(text, context, notes, *, contextual=False):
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
        lead = value[: m.start()]
        if amount in floors and not (
            _FLOOR.search(lead)
            or (contextual and re.search(r"\b(?:parte|partem|comeca|comecam) de\s*$", lead))
            or re.search(r"\b(?:comeca|comecam|inicia|iniciam) em\s*$", lead)
        ):
            return "missing_floor"
    return None


def trim_invitation(text, notes):
    """Drop only detachable trailing invitations unsupported in this text lab.

    Do not split on decimals. Preserve all qualifications, warnings and numbers.
    The retained response still goes through the full native verifier.
    """
    # The lab cannot contact the team. Never remove the actual core handoff.
    offer = re.fullmatch(
        r"(.+[.!?])\s+(?:quer que eu (?:te )?|posso (?:te )?)"
        r"(?:encaminh(?:e|ar)|pass(?:e|ar)|repass(?:e|ar))"
        r"(?: (?:seu pedido|sua preferencia|voce|isso))?"
        r"(?: (?:para|pra|pro) (?:eles|a equipe|equipe|a recepcao|recepcao|o pessoal))?\?",
        normalized(text),
        re.S,
    )
    if offer and len(text) == len(normalized(text)):
        text = text[: offer.end(1)]
    if not notes.get("foto", "").startswith(("adiada", "não pedir", "envio relatado")):
        return text
    match = re.fullmatch(
        r"(.+[.!?])\s+((?:pode |voce pode |se quiser,? pode |me )?"
        r"(?:me )?(?:manda|mandar|envia|enviar) (?:uma |a |sua )?(?:foto|imagem|referencia)"
        r"\b[^.?!;:\n$%0-9]{0,155}[?.!]?)",
        normalized(text),
        re.S,
    )
    if not match or len(text) != len(normalized(text)):
        return text
    if re.search(
        r"\b(?:valor|prec\w*|varia\w*|custo|depende|condi\w*|risco|cuidado|"
        r"avali\w*|obrigat\w*|agend\w*|marc\w*|confirm\w*|pag\w*|se nao|mas|porem)\b",
        match[2],
    ):
        return text
    return text[: match.end(1)]
