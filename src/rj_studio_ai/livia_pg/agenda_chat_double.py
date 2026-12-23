"""Free deterministic doubles for author and auditor, never an external provider."""

import re


def answer(proof):
    kind = proof["kind"]
    if kind == "receipt":
        action = "Cancelamento registrado" if proof["cancelled"] else "Horário confirmado"
        return f"{action}! {proof['visit']}."
    if kind == "price":
        return "\n".join(f"{p['name']} · {p['price']}." for p in proof["prices"])
    if kind == "options":
        if not proof["options"]:
            return "Não encontrei uma opção para esse serviço. Quer tentar outro horário?"
        prefix = "Para remarcar" if proof["moving"] else "Para"
        lines = [f"{prefix} {proof['service']}, encontrei estas opções:"]
        for slot in proof["options"]:
            lines.append(f"{slot['time']} · {slot['code']}")
        lines.append("Qual funciona pra você? A vaga é conferida de novo na confirmação.")
        name = ", meu nome é Ana Silva" if proof["needs_name"] else ""
        lines.append(f"Exemplo de resposta: “Confirmo {proof['options'][0]['code']}{name}”.")
        if name:
            lines.append("Use seu nome e sobrenome se for para você. Para outra pessoa, me avise.")
        return "\n".join(lines)
    if kind == "need_name":
        return (
            f"Para você mesma? Envie “Confirmo {proof['code']}, meu nome é” com nome e sobrenome."
        )
    if kind == "check":
        action = "cancelar" if proof["cancel"] else "confirmar"
        return f"Quer {action} {proof['visit']}? Se sim, responda “Confirmo {proof['code']}”."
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
        return f"Pra {proof['service']}, qual o dia e o horário? Inclua o serviço na mensagem."
    if kind == "ask_parts":
        return (
            "Quais horários você prefere? Me diga o dia, o horário de cada serviço "
            "e com quem quer fazer cada um, na mesma mensagem."
        )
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
    approved = proposal == answer(proof)
    if re.search(r"Horário confirmado|Cancelamento registrado", proposal):
        approved = approved and bool(proof.get("saved"))
    return dict(
        company=evidence["company"],
        version=evidence["version"],
        approved=approved,
        claims=[
            dict(
                category="agenda",
                excerpt=proposal,
                references=["agenda_proof"],
                status="supported" if approved else "contradicted",
                reason="Conferido na agenda." if approved else "Diverge do comprovante.",
            )
        ],
    )
