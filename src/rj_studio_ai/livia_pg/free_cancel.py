"""Expose only current calendar capabilities to both independent planners."""

import json

from . import agenda52, cancel_visit

DIRECT = """
Para executar a ordem use a agenda curta com consent=customer, op=cancel,
subject=self e condition=null. A visita e os serviços vêm de cancel_scope.
Com no_order, a forma curta é inválida. Use agenda null para uma
hipótese ou list para conferir o que consta na ficha.
Sem ordem, não execute. check_cancel com consent=null só propõe cancelar
a visita inteira. Inclua customer nas referências da ordem."""
CITATIONS = """
Separe a ordem da identificação do alvo. order=customer aponta para o
pedido completo. Em locator nunca copie a ordem inteira nem o verbo da
ação. Cite apenas a pista literal que distingue a visita. Se uma data
completa é suficiente, copie só a data. Em "Tira minha visita de 08/04,
tudo por favor", locator é ["08/04"]. Se precisar combinar pistas, copie
só as necessárias, na ordem original. Em “Tira a do fim da manhã de
05/03, a hidratação. A outra fica”, se data e serviço distinguem a
visita, locator é ["05/03", "hidratação"]. Confira cada trecho literal.
Se a data só estiver no histórico ou na ficha, deixe day=null e cite
apenas a pista atual. Se a hora veio antes da data, mantenha essa ordem.
Para uma etapa indicada por posição basta a expressão que indica essa
etapa. Se duas visitas correspondem às pistas, não escolha uma por
conta própria. Esclareça com a cliente antes de executar.
Se a titular indicou 12/01, preencha day com a data correspondente da visita.
Se deu também a hora, preencha start. Nunca complete horários pela ficha.
Se já citou o serviço em service_quotes, não precisa repeti-lo em
locator quando tem data ou hora para localizar a visita.
Em services e service_quotes informe só serviços nomeados nesta mensagem
e suas citações literais, em pares. Para a visita inteira sem nomes, use [].
Cada ID de visita é um compromisso independente. Cancelar um deles por
inteiro preserva os demais, inclusive no mesmo dia. Se uma visita tem um
serviço, retirar esse serviço retira a visita inteira. booked, pending e
confirmed são visitas ativas que admitem cancelamento."""
ATTENDANCE = """
cancel_scope também identifica presença. Quando a titular afirma agora que
vai comparecer a uma visita pendente ou agendada e a identifica, a decisão
é confirm_my_presence_now. O alvo vem da mensagem atual.
A operação correspondente é confirm sem nova busca ou oferta. A visita toda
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


def _status_acceptance(spec, request, offers):
    """A status order against an outstanding question must name its delivered ID."""
    pending = [o for o in offers if o["action"] == "cancel"]
    if not pending:
        return
    fields = request["properties"]
    fields["op"]["enum"].remove("cancel")
    # Keep every explicit coordinate for the regular offer and version checks.
    # A distinct first field also keeps this branch separate from a lookup.
    accept = {
        "offer": dict(type="string", enum=list(dict.fromkeys(o["id"] for o in pending))),
        **{
            key: {k: v for k, v in field.items() if k != "description"}
            for key, field in fields.items()
            if key != "offer"
        },
    }
    accept["op"] = dict(type="string", enum=["cancel"])
    accept["visit"] = dict(type="string", enum=list(dict.fromkeys(o["visit"] for o in pending)))
    spec["properties"]["agenda"]["anyOf"].insert(
        0, dict(request, properties=accept, required=list(accept))
    )


def status_options(result, shown, status_option):
    """Carry a reviewed status question, never an answer or a standing authorization."""
    if result.get("kind") != "check":
        return shown
    options = result.get("options") or ()
    if not (
        result.get("requires_acceptance") is True
        and len(options) == 1
        and options[0].get("action") in {"cancel", "confirm"}
        and options[0].get("subject") in (None, "self")
        and options[0].get("visit")
        and status_option
        and options[0].get("id") == status_option
        and (not shown or shown == [status_option])
    ):
        return []
    return [status_option]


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
    if "cancel" in fields["op"]["enum"]:
        _status_acceptance(spec, request, offers)
        payload["instructions"] += """
Se a titular agora aceita o cancelamento integral oferecido, inclusive
repetindo a ordem, use op=cancel com offer=id da proposta cancel em offers,
visit=visit dessa proposta e consent=customer. Confira o alvo, a composição
e todas as condições da mensagem atual. Uma pergunta, recuo, troca de alvo,
condição ou retirada de só uma etapa não aceita essa proposta."""
    payload["instructions"] += SEARCH
    return payload


def constrain(payload, agenda):
    """Narrow only the executable branch. Authorization still runs under lock."""
    spec = payload["text"]["format"]
    scope = spec["schema"]["properties"].get("cancel_scope")
    if not scope or not cancel_visit.available(agenda or {}, free=True):
        return payload

    # Both readers still see every visit. Uniqueness is checked against all
    # of them, including the target of any unanswered cancellation question.
    visits = cancel_visit.direct_targets(agenda)
    if len(visits) != len(agenda["visits"]):
        payload["instructions"] += """
Se há proposta de cancelamento pendente, ela só serve para aquela visita.
Uma ordem explícita para OUTRA visita tem alvo e consentimento próprios.
Use cancel_scope e a forma curta para essa nova ordem. A proposta antiga
não autoriza mudar nenhuma visita. Para aceitar a proposta antiga use
o ID dela em offer e deixe cancel_scope sem nova ordem."""
    fields = scope["anyOf"][0]["properties"]
    fields["locator"] = dict(
        type="array",
        items=dict(type="string"),
        minItems=1,
        maxItems=16,
        description="Pistas literais mínimas, em ordem. Se data e serviço bastam, cite só os dois.",
    )
    # Ground the labels in the current message before mapping them to the calendar.
    fields["service_quotes"]["description"] = (
        "Nomes de serviços literalmente presentes em customer. "
        "Se só há data, quantidade ou referência ao conjunto, use []."
    )
    fields["services"] = fields.pop("services")
    fields["services"]["description"] = "IDs das citações acima, na mesma ordem. Sem citações, []."
    scope["anyOf"][0]["required"] = list(fields)
    fields["visit"]["enum"] = list(dict.fromkeys(v["id"] for v in visits))
    services = dict.fromkeys(s["id"] for v in visits for s in v["stages"])
    if services:
        fields["services"]["items"]["enum"] = list(services)
    else:
        fields["services"]["maxItems"] = 0

    choices = fields["decision"]["enum"]
    fields["order"]["enum"] = ["customer"]
    choices.remove("cancel_my_stage_now")
    removable = dict.fromkeys(
        stage["id"] for visit in visits if len(visit["stages"]) > 1 for stage in visit["stages"]
    )
    if removable:
        choices.extend(cancel_visit.STAGE_PREFIX + key for key in removable)
        payload["instructions"] += """
Para retirar uma etapa de uma visita composta, escolha a ação de retirada
com o ID do serviço em decision. Escolha a etapa pelo sentido da conversa,
mesmo quando indicada pela posição. Cite o alvo literalmente em locator.
A retirada mantém as outras etapas nos mesmos horários. start pode ser a
hora da etapa que sai. Se não souber qual retirar, use no_order."""
    pending = any(v.get("status") in {"booked", "pending"} for v in visits)
    # The free planner replaces the default prompt, including the scope guide.
    # The independent plan audit already has its own cancellation instructions.
    if spec["name"] == "reading52":
        payload["instructions"] += cancel_visit.GUIDE + DIRECT
        if pending:
            branches = spec["schema"]["properties"]["agenda"]["anyOf"]
            short = next(
                b["properties"]
                for b in branches
                if set(b.get("properties", {})) == {"consent", "op", "subject", "condition"}
            )
            short["op"]["enum"].append("confirm")
    if spec["name"] == "audit52":
        payload["instructions"] += """
Na revisão cega da ordem de presença ou cancelamento, apenas op fica
visível. Visita, etapa, consent, subject e condition ficam ocultos de
propósito. Não deduza que faltaram no plano. Leia a mensagem completa
e determine o alvo e a autorização de forma independente.
Se identificou uma ordem clara de cancelar, registre em cancel_scope
a decisão e o alvo, inclusive quando outra visita deve ser preservada.
Dúvida, recuo, condição ou incerteza sobre o alvo impedem a ação."""
    if pending:
        choices.append("confirm_my_presence_now")
        payload["instructions"] += ATTENDANCE
    payload["instructions"] += CITATIONS
    return payload
