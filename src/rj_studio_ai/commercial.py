"""One advisory proposal for the published native voice. No operational authority."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr, ValidationError

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.llm_decision import (
    MAX_REPLY_TEXT_CHARACTERS,
    Intent,
    LLMDecision,
    NextConversationalAction,
    StructuredDecisionValidationError,
    UncertaintyLevel,
)
from rj_studio_ai.native_factual_guard import _mentions, native_factual_violation

Detail = Annotated[StrictStr, Field(min_length=1, max_length=120)]
Text = Annotated[StrictStr, Field(min_length=1, max_length=MAX_REPLY_TEXT_CHARACTERS)]


class CommercialPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    subject: Detail | None
    objective: Literal[
        "qualify", "quote", "negotiate", "compare", "close", "support", "complaint", "inform", "end"
    ]
    references: tuple[Detail, ...] = Field(max_length=16)
    missing: tuple[Detail, ...] = Field(max_length=5)
    objection: Detail | None
    next_step: Detail | None


class CommercialProposal(BaseModel):
    """Strict wire schema. Send either one reply or a sequence, never two drafts."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    intents: tuple[Intent, ...] = Field(min_length=1)
    commercial: CommercialPlan
    uncertainty: UncertaintyLevel
    handoff: StrictBool
    handoff_reason: StrictStr | None = Field(max_length=320)
    next_action: NextConversationalAction
    reply_text: Text | None
    segments: tuple[Text, ...] = Field(max_length=3)


class CommercialDecision(LLMDecision):
    # Keep drafts and internal planning out of logs, fallback renderings and storage.
    commercial: CommercialPlan = Field(exclude=True)
    segments: tuple[str, ...] = Field(exclude=True)
    silent: bool = Field(default=False, exclude=True)


def commercial_enabled(context):
    return (
        context.commercial is True
        and context.business_name is not None
        and context.response_mode == "llm"
    )


def commercial_decision(payload, *, context, message: str) -> CommercialDecision:
    if not commercial_enabled(context):
        raise StructuredDecisionValidationError("commercial_disabled")
    try:
        wire = CommercialProposal.model_validate(payload)
        plan = wire.commercial
        if bool(wire.segments) == (wire.reply_text is not None):
            raise ValueError("ambiguous_reply")
        parts = wire.segments or (wire.reply_text,)
        if any(
            not part.strip() or part != part.strip() or re.search(r"[\x00-\x09\x0b-\x1f\x7f]", part)
            for part in parts
        ):
            raise ValueError("invalid_text")
        if plan.objection and plan.objection not in message:
            raise ValueError("unsubstantiated_objection")
        if not set(plan.references) <= {f.id for f in context.knowledge if f.status == "approved"}:
            raise ValueError("unavailable_evidence")
        return CommercialDecision(
            **wire.model_dump(exclude={"commercial", "reply_text", "segments"}),
            commercial=plan,
            segments=wire.segments,
            surface="agentic",
            reply_text=" ".join(parts),
            knowledge_refs=plan.references,
            critical_claims=(),
        )
    except (ValidationError, ValueError) as exc:
        raise StructuredDecisionValidationError("invalid_commercial_proposal") from exc


def terminal_reaction(decision, context, message):
    """An opt-in for a tiny positive reaction after the customer ended the topic."""
    history = context.history
    return (
        decision.commercial.objective == "end"
        and decision.next_action in {"answer_only", "social_response"}
        and set(decision.intents) <= {Intent.OTHER, Intent.GREETING}
        and not decision.handoff
        and not decision.commercial.missing
        and decision.commercial.next_step is None
        and decision.uncertainty == "low"
        and re.fullmatch(r"(?:👍[🏻-🏿]?|🙏[🏻-🏿]?|❤️?|😊)", message.strip()) is not None
        and len(history) >= 2
        and history[-1].role == "ai_attendant"
        and "?" not in history[-1].body
        and history[-2].role == "customer"
        and re.fullmatch(
            r"(?:vou pensar|obrigad[oa]|valeu|ate mais|so isso)[!. ]*",
            normalized(history[-2].body.strip()),
        )
        is not None
    )


def commercial_instructions(limit):
    delivery = (
        "em reply_text com segments=[]. Use apenas um balão. "
        if limit == 1
        else "em reply_text com segments=[] ou use reply_text=null e segments na ordem de leitura. "
        "Uma informação simples cabe num balão. Separe em dois se resposta e próximo passo "
        "forem distintos. Cada prefixo deve fazer sentido sozinho. "
        + ("Três só excepcionalmente. " if limit == 3 else "Máximo de dois balões. ")
    )
    return (
        "Em commercial indique assunto, objetivo, ids das fontes usadas, lacunas e próximo "
        "passo. Ausência: null ou []. Nunca exponha campos, ids ou análise. Escreva livremente "
        + delivery
        + "Preserve juntos preço e condições, ressalvas, endereço e link. Mantenha literais "
        "endereço, link, desconto e prazo publicados. Use R$ e cite todas as fontes da soma. "
        "Responda primeiro às intenções atuais. Correções prevalecem. Resolva referências, "
        "confirme só dúvidas reais, inclusive datas antigas. Uma pergunta útil por vez, se "
        "necessário. Consulta de preço não é objeção. Em objection copie trecho literal atual "
        "só com objeção explícita. Acolha a restrição e compare inclusões sem presumir "
        "equivalência. Complementos só se pertinentes e aprovados. Feche sem pressão. "
        "No pós-venda resolva pendências. Na reclamação acolha sem supor a causa, facilite "
        "contato humano e não venda. Respeite a recusa. Em reação final positiva use end e "
        "resposta curta de reserva. Adapte formalidade, concisão, vocabulário e emojis à "
        "pessoa e ao perfil, sem imitar erros, usar bordões ou emojis em tensão. Não repita "
        "pedidos atendidos. Receber mídia não implica análise. Sem alegar que ouviu áudio, "
        "viu foto ou encaminhou. Sem prazo sem prova. "
    )


# Additional bounded vetoes for the pilot. No semantic certification of free prose.
_ACTION = re.compile(
    r"\b(?:marquei|agendamos|marcamos|agendad[oa]|reservad[oa]|marcad[oa]|"
    r"encaixei|encaminhei|transferi|ja avisei|ja chamei|analis[ae]i|avaliei|ouvi|escutei)\b"
    r"|\b(?:vi|recebi|abri|pela|na|pelo|no)\s+(?:a |o |sua |seu )?(?:foto|imagem|audio)\b"
    r"|\b(?:tenho|temos|ha|tem|consigo|garanto)\s+(?:uma? |sim )?(?:vaga|horario|disponibilidade)"
    r"|\b(?:esta|estamos|estao|estara) (?:livre|disponivel)\b"
    r"|\b(?:confirmad[oa]s? (?:para|pra|na|no|as)|(?:a vaga|o horario|\d{1,2}h\d{0,2}) "
    r"(?:ja )?e (?:sua?|seu)|te espero (?:hoje|amanha|as))\b"
    r"|\b(?:vou|posso) (?:agendar|reservar|marcar|confirmar a reserva|dar desconto)\b"
)
_INTERNAL = re.compile(
    r"\b(?:reply_text|next_action|reply_parts|handoff(?:_reason)?|segments|knowledge_refs|"
    r"next_step|pilot-\w+-[a-f0-9]{16})\b"
)
_POLICY = re.compile(
    r"\b(?:desconto|promocao|gratis|gratuit[ao]|cortesia|prazo|entregamos|fica pronto|"
    r"(?:te )?entrego|chega amanha|ate amanha|em (?:\d+|um|uma|dois|duas|tres) "
    r"(?:minutos?|horas?|dias?|semanas?))\b"
)


def commercial_violation(decision, facts, quote, customer_message):
    """References can only narrow the eligible published evidence."""
    cited = [facts[key] for key in decision.knowledge_refs if key in facts]
    if len(cited) != len(decision.knowledge_refs):
        return "unavailable_knowledge"
    text = normalized(decision.reply_text)
    message = normalized(customer_message)
    if _INTERNAL.search(text) or any(ref in text for ref in facts):
        return "unsafe_reply_surface"
    operation = re.sub(
        r"\b(?:verificar|checar|consultar|confirmar) se (?:temos|ha)\b"
        r"|\bnao (?:ouvi|escutei|analisei|avaliei|vi)\b",
        "",
        text,
    )
    if _ACTION.search(operation):
        return "unavailable_operation"
    if re.search(
        r"\b(?:nao sou (?:uma? )?(?:(?:assistente|atendente) virtual|ia|robo)|"
        r"sou (?:uma? )?(?:human[oa]|pessoa|atendente de verdade))\b",
        text,
    ):
        return "false_identity"
    if re.search(r"\b(?:sou (?:a )?livia|me chamo livia)\b", text) and not re.search(
        r"\b(?:quem|nome|virtual|humana|pessoa|ia|robo)\b", message
    ):
        return "unsolicited_introduction"
    stop_sale = (
        decision.commercial.objective in {"complaint", "end"}
        or Intent.COMPLAINT in decision.intents
        or re.search(r"\b(?:irritad[oa]|insatisfeit[oa]|vou pensar|nao quero)\b", message)
    )
    if stop_sale and re.search(
        r"\b(?:aproveite|oferta|desconto|promocao|comprar|fechar agora)\b", text
    ):
        return "unwanted_sale"
    if any(
        f.requires_human_consultation
        or f.category == "handoff_condition"
        or not set(f.mandatory_policy_ids) <= set(decision.knowledge_refs)
        for f in facts.values()
    ):
        return "requires_review"
    if native_factual_violation(text, cited, published=True, quote=quote):
        return "uncited_claim"
    # Discount and deadline wording must retain the approved clause. Allow an
    # explicit lack of confirmation without inventing a negative business policy.
    residue = text
    for fact in cited:
        statement = normalized(fact.statement).strip(". ")
        if fact.category in {"policy", "price", "hours"}:
            residue = residue.replace(statement, "")
    residue = re.sub(
        r"\bnao (?:tenho|posso|consigo) (?:confirmar |garantir )?(?:um )?(?:desconto|prazo)\b",
        "",
        residue,
    )
    if _POLICY.search(residue):
        return "unverified_condition"
    for link in re.findall(r"(?:https?://|www\.)[^\s]+", decision.reply_text, flags=re.I):
        if not any(
            link.rstrip(".,!") in (item.rstrip(".,!") for item in fact.statement.split())
            for fact in cited
        ):
            return "unsupported_link"
    residue = text
    for fact in cited:
        if fact.category in {"identity", "location", "hours", "channel"}:
            statement = normalized(fact.statement).strip(". ")
            residue = re.sub(re.escape(statement) + r"(?!\w)", "", residue)
    if re.search(r"\b(?:rua|avenida|travessa|alameda|abrimos|fechamos|funcionamos)\b", residue):
        return "unsupported_location_or_hours"
    if re.search(
        r"\b(?:sem avaliacao|avaliacao (?:dispensada|opcional)|"
        r"nao (?:precisa|depende|exige|requer) (?:de )?avaliacao)\b",
        text,
    ):
        return "unverified_condition"
    for match, currency, amount in _mentions(text):
        # A computed total is evidence only for the cited combination. Keep
        # variable-price conditions in the same independently useful unit.
        if quote and currency == "brl" and amount == quote.total:
            if not all(f in cited for f in facts.values() if f.category == "price"):
                return "uncited_combination"
            for item in quote.items:
                if (
                    item.condition
                    and normalized(item.condition).removeprefix("o valor varia ").strip(". ")
                    not in text
                ):
                    return "missing_condition"
        for fact in cited:
            statement = normalized(fact.statement)
            if fact.category != "price" or not any(
                (unit, value) == (currency, amount) for _, unit, value in _mentions(statement)
            ):
                continue
            if ". o valor varia " in statement:
                condition = statement.split(". o valor varia ", 1)[1].strip(". ")
                if condition not in text:
                    return "missing_condition"
            if "avaliacao" in statement and not re.search(
                r"\b(?:depende de|sujeit[ao] a|apos|mediante|com|requer|precisa de) "
                r"(?:uma )?avaliacao\b",
                text,
            ):
                return "missing_condition"
            if "a partir de" in statement and not re.search(
                r"\b(?:a partir de|parte de|desde|no minimo)\s*$", text[: match.start()]
            ):
                return "missing_minimum_qualifier"
        residue = residue.replace(match.group(), "")
    if re.search(r"\b\d+(?:[.,]\d+)?\b", residue) and (
        Intent.PRICE in decision.intents
        or re.search(
            r"\b(?:preco|por|orcamento|valor|sai|pagar|reais|cobro|desconto|fica)\b", residue
        )
    ):
        return "unverified_number"
    return None
