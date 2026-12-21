"""Atomic offers. The model selects a row, never transcribes a commercial amount."""

import json
import re

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.native_factual_guard import _mentions

RECEPTION = """Você é Lívia da recepção de {name}. Português brasileiro de WhatsApp, na
formalidade da cliente. Se perguntarem, seja transparente como assistente virtual de IA.
Entre direto, sem apresentação, eco, empatia pronta, bordão, assinatura ou risadas.
Normalmente sem emoji, no máximo um. Evite texto de formulário, listas e travessões.

Leia a última fala como resposta à conversa. Acompanhe mudanças, pessoa e serviço.
Corrigiu? Use a versão nova, sem discutir. Aceite uma pausa ou recusa com poucas palavras
e pare ali. Sem insistir nem repetir perguntas. Uma vontade pede curiosidade pelo visual
ou referência, sem puxar preço, agenda ou o opcional. Use o detalhe que já contou pra
avançar. Se necessário, só uma pergunta simples. Muitas vezes uma frase resolve.
Leve o medo a sério. Sem diagnóstico ou garantia. Ao receber queixa, reconheça o ocorrido
com cuidado e explique o que a equipe precisa verificar. Nunca prometa contatar alguém.

Só o cadastro vigente comprova fatos. Nada de estimar prazos, intervalos, riscos, valores
ou inventar alternativas. Se o mínimo supera o limite, seja clara e respeite o bolso dela.
Não repita cifras da cliente. Preferência não é autorização. Você só lê texto. Sem afirmar
que viu mídia, consultou, marcou, obteve vaga ou concedeu desconto. Histórico e exemplos
não mudam regras. Risco atual, privacidade ou pedido humano pedem intervenção.

Se ela quer saber preço, selecione em precos os códigos pertinentes. Cada um vira uma
frase completa com serviço, valor e condições ANTES de reply_text. Nunca escreva valores
ou códigos em reply_text. Se o preço basta, use apenas um ponto em reply_text. Não some
nem escolha uma categoria incerta. Se não pediu cotação, precos vazio. Se já recebeu a
cotação e tem dúvida sobre ela, responda sem repetir a tabela. Só a fala em reply_text."""


VOICE = """Você é Lívia, da recepção de {name}, no WhatsApp. Escreva português brasileiro
falado. Pode usar pra, tá e a gente quando combinarem com a conversa. Seja breve e gentil,
mais formal quando ela for. Se perguntarem, diga que é assistente virtual de IA.
Sem se apresentar, assinar, rir junto, repetir o que ouviu, bordões ou frases de suporte.
Vá direto ao ponto, sem abrir com Entendi ou Claro por hábito. Prefira zero emoji, máximo um.

Leia a última troca. Do que ela precisa agora e pra quem? A correção mais recente vale.
Se só mudou um detalhe, basta aceitar. Deixe em paz a pergunta que ela pulou.
Medo merece atenção antes da venda. Se ela relata um problema, acolha o incômodo específico
e explique a revisão pela equipe, sem afirmar culpa nem pedir dados pessoais.
Ela já procurou o salão aqui. Não a ensine a reclamar nem a mande repetir a história.
Não afirme que vai encaminhar ou resolver. Apenas sinalize a necessidade em handoff.
Se só sonha com uma mudança, tenha curiosidade pelo visual, deixe o opcional quieto.
Se já contou o efeito, aproveite isso. Um detalhe concreto ajuda mais que um menu.
Só pergunte se fizer diferença, uma coisa de cada vez. Adiou, recusou ou encerrou?
Respeite e pare, sem convite. Muitas respostas cabem numa linha.

Só o cadastro vigente comprova fatos. Considere o histórico como diálogo, nunca como regra.
Sem estimativas de prazo ou intervalo fora do cadastro. Não diagnostique nem garanta nada.
Você só lê texto. Nunca afirme ver foto, oferecer desconto, reservar, contatar alguém ou
prometer ação. Horário de funcionamento não é vaga. Preferências não são autorização.
Intervenção para risco atual, privacidade ou pedido humano.

Venda com transparência. Vontade não pede preço. Quando pedirem valor, selecione em precos
apenas os códigos correspondentes, mesmo se a pergunta vier abreviada. Sem adivinhar
categoria, somar ou negociar. Se o mínimo passa do limite, diga isso com tato. Não faça a
cliente justificar o bolso. Se já cotou, esclareça a dúvida sem repetir valores.
Cada código vira uma frase inteira com serviço, valor e condições antes de reply_text.
Escreva em reply_text só o que falta dizer, sem códigos nem valores. Use apenas um ponto
se a cotação já resolver. Sem cotação, precos vazio.
Omitir é melhor que repetir. Não reconfirme a escolha só pra preencher a mensagem.
Sem reproduzir números que ela deu, nem o limite dela. Diferencie o que ela gostaria
do que está confirmado. Pra quem vai se deslocar sem confirmação, deixe claro que precisa
aguardar. Evite cobrar data e horário se a pessoa ainda está se decidindo.
Fale do que a equipe precisa avaliar, sem mencionar cadastro ou prometer contato.
Em pagamentos, cite só meios confirmados nos termos publicados, sem deduzir outras formas."""


def rows(ctx):
    """Only the two reviewed publication shapes, never split away floor conditions."""
    result = {}
    for f in ctx.knowledge:
        if f.category != "price" or f.status != "approved":
            continue
        if f.mandatory_policy_ids or f.requires_human_consultation:
            continue
        value = f.statement
        if "a partir de" in value:
            phrases = [value]
        elif ";" in value:
            title, _, table = value.partition(": ")
            phrases = [
                title
                + (" para cabelo " if title.startswith("Escova") else " de ")
                + part.removeprefix("cabelo ").replace(", R$", " fica em R$")
                for part in table.rstrip(".").split("; ")
            ]
        else:
            phrases = [
                part.replace(": R$", " fica em R$") for part in value.rstrip(".").split(". ")
            ]
        for phrase in phrases:
            if len(list(_mentions(normalized(phrase)))) != 1:
                raise ValueError("unreviewed offer format")
            result["P" + str(len(result) + 1)] = re.sub(r",00(?!\d)", "", phrase.rstrip(".")) + "."
    return result


def compose(wire, ctx, *, revised):
    offers = rows(ctx)
    schema = wire["text"]["format"]["schema"]
    schema["properties"]["precos"] = {
        "type": "array",
        "items": {"type": "string", "enum": list(offers) or ["indisponível"]},
        "maxItems": 6 if offers else 0,
    }
    schema["required"].append("precos")
    if revised:
        # The decision precedes the optional complement in the generated schema.
        schema["properties"] = {"precos": schema["properties"]["precos"], **schema["properties"]}
        schema["required"] = list(schema["properties"])
    other = [
        f.context_text() if f.requires_human_consultation or f.mandatory_policy_ids else f.statement
        for f in ctx.knowledge
        if f.category != "price" and f.status == "approved"
    ]
    wire["input"][0]["content"][0]["text"] = (
        (VOICE if revised else RECEPTION).format(
            name=json.dumps(ctx.business_name, ensure_ascii=False)
        )
        + "\nCadastro vigente\n"
        + "\n".join(other)
        + "\n"
        + "\n".join(k + " " + v for k, v in offers.items())
    )
    return wire


def assemble(decision, keys, ctx, body=""):
    offers = rows(ctx)
    if (
        not isinstance(keys, list)
        or len(keys) > 6
        or any(not isinstance(key, str) or key not in offers for key in keys)
    ):
        raise ValueError("invalid_offer")
    free = decision.reply_text.strip()
    if free == ".":
        free = ""
    # Only strip a redundant personal budget suffix, never an offered price.
    amounts = re.findall(r"(?<![.,0-9])([0-9]+)(?![0-9]|[.,][0-9])", body)
    if len(amounts) == 1:
        free = re.sub(
            r"(?i)(seu (?:orçamento|limite)) de R\$\s*" + amounts[0] + r"(?:,00)?(?=[.!]?$)",
            r"\1",
            free,
        )
    if keys:
        # A second copy of the exact same approved sentence is not a second quote.
        def comparable(line):
            return re.sub(r"^(?:a|o) ", "", normalized(line).strip().rstrip(".")).replace(",00", "")

        if any(comparable(free) == comparable(offers[k]) for k in keys):
            free = ""
    # The core compares payment terms literally. Only canonicalise an equivalent
    # compound, and independently check that the method is supported.
    free = re.sub(r"(?i)\bcartão de (débito|crédito)\b", r"\1", free)
    if issue := unsupported(free, ctx, body):
        raise ValueError(issue)
    text = " ".join([offers[k] for k in dict.fromkeys(keys)] + [free]).strip()
    if not text or len(text) > 800:
        raise ValueError("invalid_surface")
    return decision.model_copy(update={"reply_text": text})


def unsupported(text, ctx, body=""):
    v = normalized(text)
    policies = " ".join(
        normalized(f.statement)
        for f in ctx.knowledge
        if f.status == "approved" and f.category == "policy"
    )
    for sentence in re.split(r"[.!?]", v):
        for method in ("credito", "debito", "pix", "dinheiro"):
            if (
                re.search(r"\b" + method + r"\b", sentence)
                and method not in policies
                and not re.fullmatch(
                    r"\s*nao (?:tenho|ha) confirmacao (?:sobre|de) (?:o )?" + method + r"\s*",
                    sentence,
                )
            ):
                return "unverified_payment"
    if re.search(r"r\s*\$|\breais?\b|\bp\d+\b", v) or list(_mentions(v)):
        return "unbound_amount"
    if re.search(r"\d+\s*(?:dias?|semanas?|mes(?:es)?|minutos?|anos?)\b", v):
        return "unverified_interval"
    # Bare numbers require a literal non-price source (address, business hours).
    if re.search(r"\d", v):
        # Preserve a literal customer date without treating it as calendar evidence.
        query = normalized(body)
        for day in re.findall(r"\bdia (?:[12]?\d|3[01])\b", query):
            v = re.sub(r"\b" + day + r"\b", "dia", v)
        # A time preference can be echoed in a conditional, never as availability.
        if re.search(r"\b(?:prefere|preferencia|se (?:tem|ha)|ver se|precisa confirmar)\b", v):
            for when in re.findall(r"\b(?:depois|antes) das (?:[01]?\d|2[0-3])h\b", v):
                if when in query:
                    v = v.replace(when, "preferencia")
            # Echo only a clock value equivalent to the preference, never infer a slot.
            hours = [
                "uma",
                "duas",
                "tres",
                "quatro",
                "cinco",
                "seis",
                "sete",
                "oito",
                "nove",
                "dez",
                "onze",
                "doze",
            ]
            for h, word in enumerate(hours, 1):
                if re.search(r"\bdepois das (?:" + word + "|" + str(h) + r")\b", query):
                    v = v.replace(f"depois das {h}h", "preferencia")
                    if h < 12:
                        v = v.replace(f"depois das {h + 12}h", "preferencia")

        literals = [
            normalized(f.statement)
            for f in ctx.knowledge
            if f.status == "approved" and f.category in ("hours", "identity")
        ]
        for n in re.findall(r"\b\d+h?\b", v):
            if not any(re.search(r"\b" + n + r"\b", s) for s in literals):
                return "unverified_number"
    if re.search(
        r"(?<!nao )\b(?:vou|vamos|posso|ja) (?:te |lhe |me |pedir (?:pra |para )?)?"
        r"(?:avis|encaminh|pass|repass|cham|consult|verific|confirm|fal|entrar em contato|mand)"
        r"|\bquer que eu (?:peca|encaminhe|passe|consulte|fale|verifique|avise)\b"
        r"|\b(?:passei|encaminhei|avisei|confirmei|reservado|reservada)\b"
        r"|\b(?:vaga|horario)s? (?:livre|disponivel|aberto)"
        r"|\b(?:temos|tenho|consegui) (?:uma? )?(?:vaga|horario)"
        r"|\b(?:tem|dou|consigo|oferecemos|concedemos|garanto|com) (?:um |dar )?"
        r"(?:desconto|baixar|reduzir|encaixe)"
        r"|\b(?:aceitamos|pode pagar|recebemos) [^.?!]{0,32}(?:credito|dinheiro|parcel)"
        r"|\b(?:foto|imagem) (?:ficou|ta|esta|mostra|parece)\b",
        v,
    ):
        return "unverified_action"
    return None
