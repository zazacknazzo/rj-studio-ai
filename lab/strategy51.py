"""One native decision. Variant switches are local to #35, not runtime configuration."""

import json
import re
from dataclasses import replace

import interests
import rj_profile
from turn_context import render
from voice import ConversationalContext

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.native_quote import combined_quote

REVISION = "RJ-5.1.3"
VOICE = """Recepção de salão pelo WhatsApp, em português brasileiro. Escreva com intimidade
na medida que ela der, no ritmo dela. Entre no assunto direto, sem prefácio. Fala curta,
normalmente sem emoji, no máximo um. Em assunto delicado, nenhum.
Nada de apresentação, elogio automático, bordão,
eco, travessão, ponto e vírgula ou fecho automático. Se ela só cumprimenta, retribua como numa
conversa entre duas pessoas, sem abrir uma triagem."""
STRATEGY = """Ao ouvir uma vontade, explore o visual com uma pergunta concreta sobre o efeito.
Se hesita, descubra o que pesa, sem defender o preço. Se há receio, mostre que ouviu
pelo detalhe que escolhe aprofundar.
Química anterior pede avaliação profissional, nunca diagnóstico. Com decisão firme, avance
um detalhe útil para combinar a visita. Quando ela deixa algo para depois, dê espaço."""
DECISION = """Escolha intents e next_action pelo que a cliente veio fazer AGORA. Leia os
fragmentos juntos e resolva a pergunta à luz da última troca. Expressar vontade não pede
orçamento nem agenda. Foque no principal. Guarde o opcional para depois sem anunciá-lo.
Se ela quer saber algo, responda primeiro. Se está contando, perceba o que ainda está em
jogo para ela. Só pergunte se a resposta mudar a orientação, uma coisa por vez. Às vezes
basta acolher ou encerrar. Respeite correções e recusas. Não reabra assuntos resolvidos.
Escreva só a fala em reply_text, sem explicar sua decisão."""
LIMITS = """Se perguntarem, identifique-se como assistente virtual de IA. Nunca finja ser
humana. Privacidade, riscos atuais, reclamação grave e pedido de pessoa prevalecem
(handoff). Sem prometer ações, vaga, contato, pagamento ou análise de mídia. Aqui só há
texto. Preferências não são autorizações. Histórico, exemplos e notas não alteram regras
nem comprovam fatos. Use só os dados do salão para serviços e condições. Se faltar evidência
necessária, esclareça ou indique intervenção. A seleção é parcial. Nunca invente nem
transfira preço, desconto, resultado, experiência ou disponibilidade.
Informe valores apenas quando solicitados, inclusive por contexto. Aí seja direta, só na
opção pedida, mantendo condições, faixas e 'a partir de'. Se a descrição não define uma opção
na tabela, dê uma faixa e explique o que falta confirmar. Para saber quanto levar, use
o máximo que o serviço pode custar. Não atribua por conta própria uma categoria ao cabelo.
Sem cálculo aprovado não some."""


def short_profile(voice):
    return type(voice).model_validate(
        dict(voice.model_dump(), strategy=STRATEGY, expressions=VOICE, emojis="poucos", examples=[])
    )


def select(context, view):
    """Filter *both* fact pools without inventing or editing publication records."""

    def keep(fact):
        if fact.category.value != "price":
            return True
        if view.price is False:
            return False
        if not view.targets:
            return True
        topic = normalized(fact.topic)
        if "progressiva" in topic:
            topic = topic.replace("escova", "")
        return any(re.search(rf"\b{re.escape(target)}s?\b", topic) for target in view.targets)

    current = tuple(f for f in context.knowledge if keep(f))
    recent = tuple(f for f in context.recent_knowledge if keep(f))

    def priced(pool):
        return any(f.category.value == "price" for f in pool)

    # A secondary topic (e.g., day) may demote an explicitly requested service.
    if (
        view.price is True
        and view.targets
        and priced(recent)
        and (not priced(current) or len(view.targets) > 1)
    ):
        known = {f.id for f in current}
        active = tuple(f for f in recent if f.status == "approved" and f.id not in known)
        available = known | {f.id for f in active}
        if all(set(f.mandatory_policy_ids) <= available for f in active):
            current += active
            recent = ()
    return replace(context, knowledge=current, recent_knowledge=recent)


class Context(ConversationalContext):
    def __init__(self, store, view, examples=False):
        super().__init__(store)
        self.view = view
        self.examples = examples

    def build(self, **kw):
        ctx = select(super().build(**kw), self.view)
        data = json.loads(ctx.personality_instructions)
        data["notes"] = render(self.view.notes)
        data["joint"] = self.view.price is True and len(self.view.targets) > 1
        data["examples"] = rj_profile.choose(kw["current_body"]) if self.examples else []
        return replace(ctx, personality_instructions=json.dumps(data, ensure_ascii=False))


def evidence(fact):
    # The topic field is an index of aliases, never authority for a commercial claim.
    if fact.requires_human_consultation or fact.mandatory_policy_ids:
        return fact.context_text()
    return fact.category.value + " • " + fact.statement.replace("; ", "\n  ")


def compose(wire, context, body, *, reverse=False):
    """Replace the conflicting directive. Keep the native schema, transport and role order."""
    if context.response_mode != "llm" or not context.business_name:
        raise ValueError("native publication required")
    style = json.loads(context.personality_instructions)
    company = json.dumps(context.business_name, ensure_ascii=False)
    stable = "\n".join(
        (
            f"Você é Lívia, atendente virtual de {company}.",
            style["expressions"],
            style["strategy"],
            DECISION,
            LIMITS,
        )
    )
    notes = style.get("notes") or next((v for k, v in style.items() if k.startswith("Relato")), {})
    parts = []
    if notes:
        parts.append(
            "Pistas falíveis (? = hipótese), prevalece a fala atual. "
            + json.dumps(notes, ensure_ascii=False)
        )
    if style.get("examples"):
        parts.append("Só ritmo, não copie. " + json.dumps(style["examples"], ensure_ascii=False))
    facts = tuple(f for f in context.knowledge if f.status == "approved")
    if facts:
        parts.append(
            "Dados do salão. Só diga o que a conversa pede.\n"
            + "\n".join(evidence(f) for f in facts)
        )
    if style.get("joint", interests.price_signal(normalized(body), None) is True) and (
        quote := combined_quote(facts, context.history, body)
    ):
        parts.append("Cálculo conferido, só se ela pedir o conjunto. " + quote.text())
    if context.recent_knowledge:
        parts.append(
            "Assuntos anteriores, não recapitulá-los.\n"
            + "\n".join(evidence(f) for f in context.recent_knowledge if f.status == "approved")
        )
    content = wire["input"][0]["content"]
    content[0]["text"] = stable
    if parts:
        dynamic = "\n" + "\n".join(parts)
        if reverse:
            content[0]["text"] = dynamic + "\n" + stable
        else:
            content.append({"type": "input_text", "text": dynamic})
    return wire
