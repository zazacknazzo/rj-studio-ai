"""Offer both independent planners the same owner-scoped cancellation keys."""

from . import cancel_visit

DIRECT = """
Para executar a ordem use a agenda curta com consent=customer, op=cancel,
subject=self e condition=null. A visita e os serviços vêm de cancel_scope.
Sem ordem, não execute. check_cancel com consent=null só propõe cancelar
a visita inteira. Inclua customer nas referências da ordem."""
CITATIONS = """
order e locator são trechos literais da mensagem atual, sem paráfrase.
Aponte em services os IDs de stages das etapas citadas e em service_quotes
as palavras correspondentes da cliente. Sem serviço citado, ambos ficam
vazios. Não complete as coordenadas omitidas com dados da visita."""


def constrain(payload, agenda):
    """Narrow only the executable branch. Authorization still runs under lock."""
    spec = payload["text"]["format"]
    scope = spec["schema"]["properties"].get("cancel_scope")
    if not scope or not cancel_visit.available(agenda or {}):
        return payload

    visits = agenda["visits"]
    fields = scope["anyOf"][0]["properties"]
    fields["visit"]["enum"] = list(dict.fromkeys(v["id"] for v in visits))
    services = dict.fromkeys(s["id"] for v in visits for s in v["stages"])
    if services:
        fields["services"]["items"]["enum"] = list(services)
    else:
        fields["services"]["maxItems"] = 0

    # The free planner replaces the default prompt, including the scope guide.
    # The independent plan audit already has its own cancellation instructions.
    if spec["name"] == "reading52":
        payload["instructions"] += cancel_visit.GUIDE + DIRECT
    payload["instructions"] += CITATIONS
    return payload
