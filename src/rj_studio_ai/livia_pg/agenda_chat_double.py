"""Free deterministic doubles for author and auditor, never an external provider."""

import re


def answer(proof, care=None):
    kind = proof["kind"]
    if care and kind in {"ask_service", "conversation"}:
        if care.get("clarify"):
            return "Lembra a época ou algum detalhe do cabelo? Assim identifico a visita."
        if care.get("visits"):
            visit = care["visits"][0]
            day = "/".join(reversed(visit["day"].split("-")))
            style = ", ".join(visit["services"])
            return (
                f"Encontrei {style} na sua visita de {day}. "
                f"O registro diz “{visit['detail']}”. É dessa vez que você lembra?"
            )
        if kind == "ask_service" and any(f.get("value") for f in care.get("fields", [])):
            return "Entendi! O que você gostaria de fazer no cabelo desta vez?"
    if kind == "conversation":
        return "Estou por aqui se precisar!"
    if kind == "callback":
        if proof.get("recorded"):
            day = "/".join(reversed(proof["due"].split("-")))
            return f"Anotei seu pedido de retorno para {day}."
        if proof.get("received"):
            return "Recebi seu pedido de retorno."
        return "Entendi, você prefere falar mais tarde."
    if kind == "candidate":
        if proof["needs_name"]:
            return answer(dict(kind="need_name"))
        return answer(dict(proof, kind="receipt", cancelled=proof["action"] == "cancel"))
    if kind == "receipt":
        action = "Cancelamento registrado" if proof["cancelled"] else "Horário confirmado"
        return f"{action}! {proof['visit']}."
    if kind == "price":
        return "\n".join(f"{p['name']} · {p['price']}." for p in proof["prices"])
    if kind == "options":
        if not proof["options"]:
            return "Não encontrei uma opção para esse serviço. Quer tentar outro horário?"
        prefix = "Para remarcar" if proof["moving"] else "Para"
        lines = []
        if proof.get("conflict"):
            lines.append("O horário mudou e não consegui salvar.")
        if proof.get("ambiguous"):
            lines.append("Qual dessas opções você prefere?")
        lines.append(f"{prefix} {proof['service']}, encontrei estas opções")
        for slot in proof["options"]:
            lines.append(slot["time"])
        if not proof.get("ambiguous"):
            verb = "remarcar" if proof["moving"] else "reservar"
            lines.append(
                f"Quer {verb} esse horário?"
                if len(proof["options"]) == 1
                else f"Qual dessas opções quer {verb}?"
            )
        return "\n".join(lines)
    if kind == "need_name":
        return "Esse atendimento é para você? Se for, qual é seu nome e sobrenome?"
    if kind == "confirm_name":
        return f"{proof['name']} é seu nome e o horário é para você?"
    if kind == "check":
        action = "cancelar" if proof["cancel"] else "confirmar"
        return f"Quer {action} {proof['visit']}?"
    if kind == "conflict":
        retry = ", ".join(proof["alternatives"])
        return "O horário mudou e não consegui salvar." + (
            f" Posso tentar {retry}?" if retry else ""
        )
    if kind in ("which", "list"):
        if not proof["visits"]:
            return "Não encontrei próximas visitas vinculadas a esta conversa."
        lines = ["Seus horários:", *proof["visits"]]
        if kind == "which":
            lines.append("Qual deles? Inclua a data e a hora atuais no pedido.")
        return "\n".join(lines)
    if kind == "ask_time":
        question = "qual o dia e o horário"
        if not proof.get("needs_time"):
            question = "qual o dia"
        elif not proof.get("needs_day"):
            question = "qual o horário"
        return f"Pra {proof['service']}, {question}?"
    if kind == "ask_professional":
        return "Qual profissional você prefere? Se puder, me diga o nome completo."
    if kind == "ask_people":
        return "São horários para pessoas diferentes ou mais de um serviço para você?"
    if kind == "ask_parts":
        return "Como você prefere distribuir os horários entre os serviços?"
    if kind == "clarify":
        return "Mantive seus horários. O que deseja fazer? Informe o dia e a hora da visita."
    if kind == "expired":
        return "Me diga o serviço, dia e horário novamente ou peça “Meus horários”."
    return "Oi! Qual serviço, dia e horário? Por exemplo, “Corte amanhã às 13h”."


def audit(sample):
    """Reject additions to a scripted reply, including invented confirmation or code."""
    evidence = sample["evidence"]
    proof = evidence["sources"]["agenda_proof"]
    proposal = sample["proposal"]
    care = evidence["sources"].get("care_context")
    approved = proposal == answer(proof, care)
    if re.search(r"Horário confirmado|Cancelamento registrado", proposal):
        approved = approved and proof["kind"] == "receipt"
    return dict(
        company=evidence["company"],
        version=evidence["version"],
        approved=approved,
        claims=[
            dict(
                category="agenda",
                excerpt=proposal,
                references=["agenda_proof", "care_context"] if care else ["agenda_proof"],
                status="supported" if approved else "contradicted",
                reason="Conferido na agenda." if approved else "Diverge do comprovante.",
            )
        ],
    )
