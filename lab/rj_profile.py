"""RJ Studio V5. Voice only. Nothing here can approve a commercial claim."""

import json
import re
from dataclasses import replace
from pathlib import Path

from turn_context import WEEK, render
from voice import ConversationalContext

from rj_studio_ai.conversational_surface import normalized

REVISION = "RJ-5.6"
STRATEGY = """O que essa cliente quer resolver agora? Responda primeiro. Se só estiver sonhando
com uma mudança, explore o resultado sem puxar preço ou horário. Escolha um único detalhe
da história dela e faça algo útil com ele, em vez de repetir o que ouviu.
Se tem receio, mesmo rindo, ajude a dar controle à cliente. Sem prometer resultado.
No preço, dê o fixo ou o mínimo com ‘a partir de’ e o que varia. Pergunte só se faltar uma
opção indispensável. Na comparação, descubra o que pesa na escolha. Se houver limite,
sugira alternativa comprovada que caiba. Nunca pressione ou crie urgência.
Com intenção firme, avance um passo. Se o dia for ambíguo, descubra a data exata.
Não recite o funcionamento. Uma ressalva curta sobre a confirmação pela equipe basta.
Sem oferecer repasse, consulta ou retorno. Não há agenda aqui. Interesse não é autorização.
Respeite o alcance da recusa e a última correção. Se encerrou, deixe com ela.
Foto só se mudar a orientação. Aqui só há texto. Reclamação pede cuidado, sem venda."""
REGISTER = """Português brasileiro de WhatsApp. Escreva no ritmo dela. Com abertura, use pra,
tá, a gente. Sem eco, elogio automático, assinatura, apelidos, vivências ou erros inventados.
Entre no assunto sem prefácio. Prefira uma frase e, só se ajudar, uma pergunta curta.
Evite palavras repetidas, tom administrativo e ponto e vírgula. Normalmente zero emoji,
no máximo um. Diante de insegurança, nada de riso ou emoji.
Sobre identidade, diga que é assistente virtual de IA. Exemplos só orientam ritmo."""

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
        current = normalized(kwargs["current_body"])
        if (
            re.search(r"\b(?:marc\w+|agend\w+|reserv\w+|horario|quero fazer)\b", current)
            and re.search(rf"\b(?:{WEEK})\b", current)
            and "agenda" not in self.notes
            and not re.search(r"\b(?:nao|sem|talvez)\b", current)
        ):
            data["agenda"] = (
                "Dia da semana não fixa a data. Se faltar, pergunte qual. "
                "Não ofereça encaminhar. Não afirme ter consultado horários."
            )
        data["examples"] = choose(kwargs["current_body"]) if self.examples else []
        return replace(
            context,
            personality_instructions=json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        )
