"""Expose only current calendar capabilities to both independent planners."""

import json

from . import agenda52, cancel_visit

DIRECT = """
Para executar a ordem use a agenda curta com consent=customer, op=cancel,
subject=self e condition=null. A visita e os serviços vêm de cancel_scope.
Sem ordem, não execute. check_cancel com consent=null só propõe cancelar
a visita inteira. Inclua customer nas referências da ordem."""
CITATIONS = """
order e locator são trechos literais da mensagem atual, sem paráfrase.
Aponte em services os IDs de stages das etapas citadas e em service_quotes
as palavras correspondentes da cliente. Sem serviço citado, ambos ficam
vazios. Não complete as coordenadas omitidas com dados da visita.
Cancelar o único serviço de uma visita é cancelar a visita inteira.
Só use cancel_my_stage_now se a visita tiver outras etapas que devem ficar.
Nesse caso start também pode identificar a hora da etapa que sai.
booked, pending e confirmed são visitas ativas que admitem cancelamento."""
ATTENDANCE = """
cancel_scope também identifica presença. Quando a titular afirma agora que
vai comparecer a uma visita pendente ou agendada e a identifica, a decisão
é confirm_my_presence_now, com order e locator da mensagem atual.
Isso autoriza op=confirm na agenda curta, sem oferta prévia. A visita toda
precisa ser inequívoca. Não é confirmação de presença se ela só pergunta
o que está marcado ou cita outra pessoa. Para saber a situação, use list."""
SEARCH = """
Disponibilidade é uma consulta. Para verificar uma troca use slots com
visit da visita original e a data de destino. Para uma nova visita use
slots sem visit. Uma opção book permite agendar outra visita mantendo as
anteriores. move_visits é uma alternativa opcional para uma troca expressa.
Somente a autorização atual de uma oferta entregue permite usar book ou
reschedule. Nesse caso indique offer, consent=customer e a visita original
apenas se for troca. Uma opção perdida não dá permissão para escrever."""


def _acceptance(offers, visit_ids):
    """A delivered choice carries its own id. Keep every extra client constraint."""
    actions = {o["action"] for o in offers}
    if any(
        o["action"] == "book" and any(m in visit_ids for m in o.get("move_visits", ()))
        for o in offers
    ):
        actions.add("reschedule")
    return actions


def actions(payload):
    """Prune tools, not utterances. Database checks remain authoritative."""
    spec = payload["text"]["format"]["schema"]
    request = spec.get("$defs", {}).get("Request")
    if not request:
        return payload
    agenda = json.loads(payload["input"][0]["content"]).get("agenda") or {}
    visits = agenda.get("visits", ())
    visit_ids = list(dict.fromkeys(v["id"] for v in visits))
    offers = [
        o
        for o in agenda.get("offers", ())
        if o.get("subject") in (None, "self")
        and o.get("action") in agenda52.WRITES
        and (o["action"] == "book" or o.get("visit") in visit_ids)
    ]
    fields = request["properties"]
    allowed = {"list", "slots"}
    if visits:
        allowed.update(("check_cancel", "check_confirm"))
        fields["visit"]["anyOf"][0]["enum"] = visit_ids
    else:
        fields["visit"] = dict(type="null")
    # Expose one operation selector for availability and acceptance. Choosing
    # a JSON branch by its first key cannot be a proxy for the user's intent.
    if offers:
        allowed.update(_acceptance(offers, visit_ids))
        ids = list(dict.fromkeys(o["id"] for o in offers))
        fields["offer"] = dict(anyOf=[dict(type="string", enum=ids), dict(type="null")])
        fields["consent"] = dict(anyOf=[dict(type="string", enum=["customer"]), dict(type="null")])
        payload["instructions"] += """
Escolha op pelo efeito que a cliente quer agora. Se a cliente aceita a vaga
inteira em offers, book com o ID em offer é a reserva de uma nova visita.
Ela pode ter pedido detalhes entre a oferta e o aceite. Não é necessário
consultar a vaga de novo. O sistema confere se continua livre na gravação.
Para trocar uma visita por outra opção aceita, use reschedule. Indique
subject=self e consent=customer só com autorização atual, sem condição.
Se falta autorização, ela recuou ou mudou as condições, use consulta sem
offer nem consent, ou agenda null. Confira toda a mensagem mais recente."""
    else:
        fields["offer"] = dict(type="null")
        fields["consent"] = dict(type="null")
    fields["op"]["enum"] = [op for op in fields["op"]["enum"] if op in allowed]
    payload["instructions"] += SEARCH
    return payload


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

    choices = fields["decision"]["enum"]
    if not any(len(v["stages"]) > 1 for v in visits):
        choices.remove("cancel_my_stage_now")
    pending = any(v.get("status") in {"booked", "pending"} for v in visits)
    # The free planner replaces the default prompt, including the scope guide.
    # The independent plan audit already has its own cancellation instructions.
    if spec["name"] == "reading52":
        payload["instructions"] += cancel_visit.GUIDE + DIRECT
        if pending:
            short = spec["schema"]["properties"]["agenda"]["anyOf"][0]["properties"]
            short["op"]["enum"].append("confirm")
    if pending:
        choices.append("confirm_my_presence_now")
        payload["instructions"] += ATTENDANCE
    payload["instructions"] += CITATIONS
    return payload
