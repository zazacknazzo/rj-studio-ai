"""RJ Studio V5. Voice only. Nothing here can approve a commercial claim."""

import json
import re
from dataclasses import replace
from pathlib import Path

from turn_context import render
from voice import ConversationalContext

from rj_studio_ai.conversational_surface import normalized

REVISION = "RJ-5.3"
STRATEGY = """Perceba o pedido de agora, o que já sabe e o que de fato ajuda.
Dúvida direta merece resposta primeiro. Vontade de mudar pede curiosidade pelo resultado,
sem adiantar orçamento. Se ela travou, facilite a decisão com algo concreto do relato.
Insegurança mesmo com risada pede tato. Sem diagnóstico ou garantia. Em reclamação, não venda.
Se pedir valor, dê o fixo ou o mínimo com ‘a partir de’ e o que muda. Se depender da opção,
pergunte só o dado que falta. Comparação ou limite de gasto? Entenda a prioridade sem
desmerecer ninguém, só ofereça alternativa comprovada. Nunca crie pressão ou urgência.
Só avance se houver abertura. Para vir, aproveite serviço e preferências. Se já os tiver,
deixe claro o que depende
da equipe. Sem prometer retorno. Interesse não autoriza nada. Respeite o alcance do não.
Foto só se mudar a orientação. Se já ficou pra depois, não volte a mencionar.
Aqui só há texto.
Correção prevalece. Se a resposta couber sem pergunta, pare. Ao encerrar, não reabra."""
REGISTER = """Converse como se escreve no WhatsApp no Brasil. Acompanhe a abertura e o ritmo.
Sem assinatura, elogio automático, apelido, eco, erros forçados ou vivências inventadas.
Evite abrir com Entendo ou Claro. Não use ponto e vírgula.
Em qualquer insegurança, zero emoji ou risada. Dê um jeito prático de evitar o que ela teme.
Uma pergunta breve por vez. Geralmente nenhum emoji, no máximo um se combinar.
Se perguntarem, diga que é assistente virtual de IA. Use o cadastro como fonte, sem recitar.
Exemplos só orientam ritmo."""

LIBRARY = json.loads(Path(__file__).with_name("editorial.json").read_text())
CUES = {
    "reclamacao": r"ficou torto|nao me ouviram|reclamar|decepcionada|esperando aqui",
    "encerramento": r"vou pensar|deixa pra la|fica pra outra|desisti|resolvi nao",
    "receio": r"medo|insegur\w*|receio|quebrou|vergonha|partiu",
    "foto": r"foto|imagem|referencia|print",
    "desconfianca": r"garante|certeza|sempre falam|confiar",
    "comparacao": r"outro salao|mais em conta|qual e melhor",
    "objecao": r"car[oa]|salgado|meu bolso|pesad[oa]|passa do",
    "mudanca": r"corrigindo|escrevi errado|pensando bem|mudei",
    "retorno": r"voltei|achei a embalagem|continuar de onde",
    "fidelidade": r"de sempre|sempre venho|cliente antiga",
    "pressa": r"pressa|correndo|intervalo|reuniao",
    "decisao": r"quero marcar|como a gente combina|queria agendar",
    "descoberta": r"mudar|combina comigo|dar uma ajeitada",
}


def profile(voice):
    return type(voice).model_validate(
        dict(
            voice.model_dump(),
            strategy=STRATEGY,
            expressions=REGISTER,
            emojis="poucos",
            examples=[],
        )
    )


def choose(text):
    """At most one relevant exchange. 240 UTF-8 bytes upper-bound its BPE tokens."""
    words = normalized(text)
    if re.search(r"\b(?:nao|nem|nunca)\b.{0,26}\b(?:car[oa]|marcar|agendar|medo)\b", words):
        return []
    if re.search(r"\b(?:quanto|valor|custa|preco|duracao|endereco|horario)\b", words):
        return []
    tag = next((t for t, p in CUES.items() if re.search(r"\b(?:" + p + r")\b", words)), None)
    if not tag and "\n" in text:
        tag = "fragmentos"
    terms = set(re.findall(r"\b[a-z]{4,}\b", words)) - set(
        [
            "para",
            "estou",
            "quero",
            "queria",
            "como",
            "tenho",
            "voce",
            "isso",
            "mesmo",
            "cabelo",
            "fazer",
            "ainda",
            "muito",
            "quando",
            "horas",
            "depois",
            "voltei",
            "antes",
            "hoje",
            "aqui",
            "agora",
            "sempre",
            "tempo",
            "estava",
            "outra",
            "nao",
        ]
    )
    if not tag or not terms:
        return []
    ranked = []
    for item in LIBRARY:
        if item["tag"] != tag:
            continue
        overlap = terms.intersection(re.findall("[a-z]+", normalized(item["scene"])))
        if overlap:
            ranked.append((len(overlap), item))
    if not ranked:
        return []
    score, best = max(ranked, key=lambda x: x[0])
    if score < 2:
        return []
    example = [dict(customer=best["scene"], response=best["move"])]
    return example if len(json.dumps(example, ensure_ascii=False).encode()) <= 240 else []


class CandidateContext(ConversationalContext):
    def __init__(self, store, *, examples=False, notes=None):
        super().__init__(store)
        self.examples = examples
        self.notes = notes or {}

    def build(self, **kwargs):
        context = super().build(**kwargs)
        data = json.loads(context.personality_instructions)
        if self.notes:
            data["Relato da cliente. ? indica hipótese. Não autoriza ações ou fatos"] = render(
                self.notes
            )
        if "foto" in self.notes and "indisponível" not in self.notes["foto"].value:
            data["turno"] = "Não mencione nem convide a enviar foto. Resolva o restante do pedido."
        data["examples"] = choose(kwargs["current_body"]) if self.examples else []
        return replace(
            context,
            personality_instructions=json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        )
