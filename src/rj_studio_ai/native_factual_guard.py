"""Bounded vetoes for free prose, never a semantic certificate or wording engine.

Only approved, selected Knowledge supplies commercial numeric evidence. Model
references, examples and conversation history cannot authorize values. Recognized
operation confirmations are impossible in V1 (there is no booking/payment writer).
Unknown paraphrases and relationships between a value and a service still require
human review; this module deliberately does not claim to solve general entailment.
"""

import re
from decimal import Decimal, InvalidOperation

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.salon_knowledge import SalonKnowledgeCategory, SalonKnowledgeStatus

_NUMBER = r"\d+(?:[.,]\d+)*"
_MONEY = re.compile(
    rf"(?P<currency>r\$|brl|us\$|usd|€|eur|£|gbp)\s*(?P<prefix>{_NUMBER})"
    rf"|(?P<suffix>{_NUMBER})\s*(?P<unit>reais|real|dolares|euros)\b"
    rf"|\b(?:custa|custam|fica(?: em| por)?|valor (?:e|de)|preco (?:e|de))"
    rf"\s+(?P<implicit>{_NUMBER})\b"
)
_INSTALLMENTS = re.compile(rf"\b({_NUMBER})\s*(?:x\b|vezes\b|parcelas?\b)")
_PERCENT = re.compile(rf"\b({_NUMBER})\s*%")
_PAYMENT_TERMS = (
    r"\bsem juros\b",
    r"\bsem taxas?\b",
    r"\bpix\b",
    r"\bcartao\b",
    r"\bdinheiro\b",
)
_WORD_MONEY = re.compile(
    r"\b(?:um|dois|duas|tres|quatro|cinco|seis|sete|oito|nove|dez|vinte|trinta|"
    r"quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|cento|duzentos|trezentos|"
    r"quatrocentos|quinhentos|seiscentos|setecentos|oitocentos|novecentos|mil)"
    r"(?:\s+(?:e\s+)?[a-z]+){0,4}\s+reais\b"
)
_CONFIRMATION = re.compile(
    r"\b(?:tenho|tem|temos|ha) (?:uma? )?(?:vaga|horario)s? "
    r"(?:livre|disponivel|amanha|hoje|as? \d)\b"
    r"|(?<!nao )\b(?:vi|analisei|avaliei|recebi) (?:a |sua |a sua |essa )?(?:foto|imagem)\b"
    r"|(?<!nao )\b(?:consultei|conferi|verifiquei|chequei|olhei) (?:a |nossa |a nossa )?agenda\b"
    r"|\b(?:agendei|reservei|remarquei|cancelei|reservamos|temos vaga|temos horario|pode vir)\b"
    r"|\b(?:vaga|horario|agendamento|reserva|cancelamento|alteracao|pagamento|pix|reembolso)\b"
    r"[^.!?;\n]{0,55}\b(?:confirmad\w*|reservad\w*|agendad\w*|garantid\w*|disponiv(?:el|eis)|"
    r"realizad\w*|concluid\w*|efetuad\w*|recebid\w*|quitad\w*)\b"
    r"|\b(?:ja )?(?:esta|ficou|deixei|foi|tudo) (?:agendad\w*|reservad\w*|confirmad\w*|pago)\b"
    r"|\b(?:recebi|processei|efetuei|confirmei)\s+(?:seu |sua |o |a )?"
    r"(?:pagamento|pix|reembolso|agendamento|reserva)\b"
)
_UNIVERSAL_SAFETY = re.compile(
    r"\bnao (?:tem|ha|existem?) (?:nenhuma )?contraindicac\w*\b"
    r"|\b(?:totalmente seguro|sem (?:qualquer )?risco|nao causa dano|resultado garantido)\b"
)


def _amount(value):
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    elif value.count(".") > 1 or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", value):
        value = value.replace(".", "")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return None
    return amount if amount.as_tuple().exponent >= -2 else None


def _mentions(text):
    for match in _MONEY.finditer(text):
        currency = match["currency"] or match["unit"] or "brl"
        currency = {
            "r$": "brl",
            "real": "brl",
            "reais": "brl",
            "us$": "usd",
            "dolares": "usd",
            "€": "eur",
            "euros": "eur",
            "£": "gbp",
        }.get(currency, currency)
        value = _amount(match["prefix"] or match["suffix"] or match["implicit"])
        yield match, currency, value


def _money(text):
    return {(currency, amount) for _, currency, amount in _mentions(text)}


# Exact expressions for checking availability, never a general exception for
# sentences containing a question or a negation.
_PENDING_SLOT = re.compile(
    r"\b(?:ainda )?nao (?:tenho|temos) (?:uma? )?(?:vaga confirmada|horario confirmado)\b|"
    r"\b(?:verificar|checar|consultar|confirmar) se (?:temos|ha) "
    r"(?:horarios?|vagas?)(?: disponiveis| disponivel)?\b"
    r"|\b(?:horario|agendamento) (?:ainda )?nao esta confirmado\b"
    r"|\b(?:ver|verificar|checar|consultar|confirmar|saber|conferir|olhar) "
    r"(?:(?:se|quando) (?:temos|tem|ha|existe) )?(?:um |uma |os |as |o |a )?"
    r"(?:horarios?|vagas?) disponive(?:l|is)\b"
    r"|\b(?:ver|conferir|olhar|saber) se temos (?:horario|vaga)\b"
    r"|\b(?:ver|consultar|checar|verificar|conferir) (?:qual|quais) "
    r"(?:horarios?|vagas?) (?:temos|tem|esta|estao) disponive(?:l|is)\b"
    r"|\b(?:horario|vaga|agendamento|reserva) (?:ainda )?nao (?:foi|esta) "
    r"(?:confirmad[oa]|reservad[oa])\b"
)
_TOTAL = re.compile(r"\b(?:total|ao todo|juntos|juntas|somando|soma|os dois|as duas|combinados)\b")
_FLOOR = re.compile(r"\b(?:a partir de|no minimo|desde)\s*$")


def _quote_error(value, quote, approved_money):
    for match, currency, amount in _mentions(value):
        if currency != "brl":
            continue
        before = re.split(r"[.!?;\n]", value[: match.start()])[-1][-80:]
        total = _TOTAL.search(before) is not None or bool(
            re.match(r"\s+(?:no total|ao todo|juntos|juntas)\b", value[match.end() :])
        )
        if amount == quote.total and not total:
            return "unlabeled_total"
        if total and amount != quote.total:
            return "incorrect_total"
        if (
            not total
            and (currency, amount) in approved_money
            and not any(i.amount == amount for i in quote.items)
        ):
            return "wrong_price_variant"
        minimum = (
            quote.minimum if total else any(i.minimum and amount == i.amount for i in quote.items)
        )
        if minimum and not _FLOOR.search(before):
            return "missing_minimum_qualifier"
    return None


def native_factual_violation(text, facts, *, published=False, quote=None):
    """Return a finite veto reason, or None without certifying the remaining text."""
    value = normalized(text)
    # Negation is not generally understood: conservative false positives are
    # preferable to authorizing an invented executed operation. Normal next-step
    # wording such as 'a equipe vai confirmar a disponibilidade' remains free.
    if _CONFIRMATION.search(_PENDING_SLOT.sub(" ", value) if published else value):
        return "unavailable_operational_confirmation"
    if _UNIVERSAL_SAFETY.search(value):
        return "unsafe_universal_technical_claim"
    facts = tuple(facts)
    approved = [
        normalized(f.statement)
        for f in facts
        if f.status is SalonKnowledgeStatus.APPROVED
        and f.category in {SalonKnowledgeCategory.PRICE, SalonKnowledgeCategory.POLICY}
    ]
    approved_money = {amount for statement in approved for amount in _money(statement)}
    if published and quote is not None and hasattr(quote, "bounds"):
        # Only the pair of verified endpoints, together in a labelled total, is additive.
        for clause in re.split(r"(?<=[.!?;])\s+|\n", value):
            totals = _TOTAL.search(clause)
            if not totals or not _money(clause):
                continue
            tail = clause[totals.end() :]
            interval = re.search(rf"r\$\s*({_NUMBER})\s+(?:a|ate|e)\s*(?:r\$\s*)?({_NUMBER})", tail)
            if not interval or tuple(map(_amount, interval.groups())) != quote.bounds:
                return "incorrect_total"
            if _money(tail[: interval.start()] + tail[interval.end() :]):
                return "incorrect_total"
            value = value.replace(
                clause, clause[: totals.start()] + " " + tail[interval.end() :], 1
            )
        quote = None
    if published and quote is not None:
        if issue := _quote_error(value, quote, approved_money):
            return issue
        approved_money.add(("brl", quote.total))
    proposed_money = _money(value)
    if not proposed_money <= approved_money or any(amount is None for _, amount in proposed_money):
        return "unsupported_monetary_amount"
    if published:
        issue = _published_claim_error(value, facts, quote)
        if issue:
            return issue
    if any(match.group() not in "\n".join(approved) for match in _WORD_MONEY.finditer(value)):
        return "unsupported_monetary_amount"
    for pattern in (_INSTALLMENTS, _PERCENT):
        proposed = {_amount(m[1]) for m in pattern.finditer(value)}
        supported = {_amount(m[1]) for statement in approved for m in pattern.finditer(statement)}
        if not proposed <= supported or None in proposed:
            return "unsupported_payment_term"
    if any(
        re.search(pattern, value)
        and not any(re.search(pattern, statement) for statement in approved)
        for pattern in _PAYMENT_TERMS
    ):
        return "unsupported_payment_term"
    return None


def _published_claim_error(text, facts, quote):
    """A price in another row is not evidence for the named service."""
    from rj_studio_ai.salon_knowledge import _terms

    statements = [normalized(f.statement) for f in facts if f.status == "approved"]
    if re.search(
        r"\b(?:informacao publicada|publicacao|cadastro|knowledge|base de dados|"
        r"nosso sistema|dados publicados|informacoes publicadas|nao consta)\b",
        text,
    ):
        return "internal_process"
    if re.search(
        r"\b(?:vou|posso|ja) (?:confirmar|verificar|ver|checar|consultar|confirmei|falei|"
        r"consultei|verifiquei|perguntar|perguntei) (?:isso )?(?:com|pra|para) (?:a )?equipe\b"
        r"|\b(?:ja )?(?:avisei|acionei|consultei|chamei) a equipe\b",
        text,
    ):
        return "unsupported_team_action"
    for clause in re.split(r"[.!?;\n]", text):
        if not re.search(r"\b(?:cuticula\w*|esmaltacao|pintura|pintar)\b", clause):
            continue
        if re.search(
            r"\b(?:confirmar se|nao sei se|nao consigo confirmar|ver se|checar se|"
            r"verificar se|preciso confirmar|nao tenho certeza)\b",
            clause,
        ):
            continue
        if (
            _money(clause)
            and re.search(r"\b(?:cuticulas?|pintura|pe|pedicure)\b", clause)
            or re.search(
                r"\b(?:inclu\w*|ja com|vem com|fazemos|cobre|contem|a parte|"
                r"separad\w*|direito a|sem custo|com (?:a )?cuticula)\b",
                clause,
            )
        ) and not any(clause.strip() == row.strip(". ") for row in statements):
            return "unsupported_inclusion"
    if re.search(r"\b(?:dou|consigo|temos|garanto|faco|concedo) (?:um )?desconto\b", text):
        return "unsupported_discount"
    for duration in re.findall(r"\b\d+\s*(?:dias?|semanas?|meses|minutos?|horas?)\b", text):
        if not any(duration in s for s in statements):
            return "unsupported_duration"
    if not _money(text):
        return None
    prices = [f for f in facts if f.status == "approved" and f.category == "price"]
    # Separate names from conditions. Common phrases such as "varia conforme"
    # cannot associate a monetary claim with a different service.
    labels = [
        _terms(re.split(r":| custam? | por | r\$", normalized(f.statement), maxsplit=1)[0])
        for f in prices
    ]
    from rj_studio_ai.native_quote import _items, service_terms

    for label, fact in zip(labels, prices, strict=True):
        if ";" not in fact.statement:
            for item in _items(fact.statement):
                label.update(_terms(item.label))
    for clause in re.split(r"(?<=[.!?;])\s+|\n", text):
        money = _money(clause)
        if not money:
            continue
        # Check independently priced clauses even when joined by a comma or "e".
        parts = []
        for part in re.split(r"(?<=\d)(?:,\s*(?:e )?| e )(?=[a-z])(?!r\$)", clause):
            # A trailing condition belongs to the preceding range, not a third item.
            if parts and not _money(part):
                parts[-1] += ", " + part
            else:
                parts.append(part)
        if len(parts) > 1 and all(
            _money(part)
            and (_TOTAL.search(part) or any(service_terms(part) & label for label in labels))
            for part in parts
        ):
            for part in parts:
                if error := _published_claim_error(part, facts, quote):
                    return error
            continue
        if re.search(r"\b(?:retoque|retocar)\b.{0,25}\bprogressiva\b", clause) and not any(
            "retoque" in row and "progressiva" in row for row in statements
        ):
            return "ambiguous_service_price"
        if _TOTAL.search(clause):
            if quote is None:
                return "unverified_total"
            continue
        keys = service_terms(clause)
        scores = [
            (
                len(label & keys),
                bool(label) and label <= keys,
                len(_terms(f.topic) & keys),
            )
            for label, f in zip(labels, prices, strict=True)
        ]
        if not any(score[0] or score[2] for score in scores):
            if len(prices) > 1:
                return "unscoped_price"
            scores = [(1, True, 1)] * len(prices)
        evidence = [
            normalized(f.statement)
            for f, score in zip(prices, scores, strict=True)
            if score and score == max(scores)
        ]
        if (
            evidence
            and not money <= set().union(*map(_money, evidence))
            and not (
                quote and len(money) > 1 and all(service_terms(i.label) & keys for i in quote.items)
            )
        ):
            # Two separately named services in the same clause may each have a price.
            return "wrong_price_variant"
        if (
            len(evidence) > 1
            and len(money) == 1
            and any(not money <= _money(row) for row in evidence)
        ):
            return "ambiguous_service_price"
        if len(evidence) == 1:
            items = _items(evidence[0])
            if items:
                interval = re.search(
                    rf"(?:entre |de |da |dos )?(?:r\$\s*)?({_NUMBER})\s+"
                    rf"(?:a|ate|e)\s+(?:r\$\s*)?({_NUMBER})",
                    clause,
                )
                if interval and ";" in evidence[0]:
                    amounts = [i.amount for i in items]
                    if (_amount(interval[1]), _amount(interval[2])) != (
                        min(amounts),
                        max(amounts),
                    ):
                        return "unsupported_price_range"
                options = [(service_terms(i.label) & keys, i) for i in items]
                matches = [i for hit, i in options if not any(hit < other for other, _ in options)]
                if (
                    len(matches) == 1
                    and len(money) == 1
                    and ("brl", matches[0].amount) not in money
                ):
                    return "wrong_price_variant"
                if any(i.minimum for i in matches) and not re.search(
                    r"\b(a partir de|desde|no minimo)\b", clause
                ):
                    return "missing_minimum_qualifier"
    return None


# Closed vocabulary. Neither model-provided reasons nor rejected prose become instructions.
CORRECTIONS = {
    "unsupported_monetary_amount": "Valor sem comprovação para o pedido.",
    "wrong_price_variant": "Valor de outra modalidade. Confira serviço e variante.",
    "incorrect_total": "Soma ou extremos incorretos. Use só o cálculo conferido.",
    "unverified_total": "Não há soma autorizada. Esclareça as opções antes de somar.",
    "unlabeled_total": "Diferencie o total do preço individual.",
    "ambiguous_service_price": "Há mais de uma interpretação. Esclareça a modalidade.",
    "unscoped_price": "Indique a qual serviço corresponde o preço.",
    "unsupported_price_range": "Os limites da faixa não conferem.",
    "missing_minimum_qualifier": "O valor é inicial, não fixo.",
    "unsupported_duration": "Não há prazo comprovado.",
    "unsupported_discount": "Não há desconto comprovado.",
    "unavailable_operational_confirmation": "Não confirme operações. Colete só preferências.",
    "unsupported_inclusion": "A inclusão não está comprovada. Expresse a dúvida sem presumir.",
    "unsupported_team_action": "Não ofereça nem relate contato com a equipe.",
    "internal_process": "Explique a incerteza sem mencionar processos internos.",
}


def contextual_issue(text, history, message):
    from rj_studio_ai.native_quote import root_question

    value = normalized(text)
    if root_question(history, message) and _money(value):
        return "ambiguous_service_price"
    return None
