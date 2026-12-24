"""Low-risk Portuguese declarations. Ambiguous prose stays in the conversation."""

import re

from fastapi import HTTPException

from .crm_values import PURPOSE, _plain, checked

SENSITIVE = re.compile(
    r"\b(?:gravidez|gravid[ao]|gestante|quimio\w*|cancer|doenc\w*|alerg\w*|"
    r"sensivel|sensibilidade|ansios[ao]|"
    r"medic\w*|tratamento medico|saude|cirurgia|diabetes|diagnostico|cpf|religiao|"
    r"cartao|senha|doente|acidente|luto|politica|depressao|deprimid[oa]|remedio)\b"
)
THIRD = re.compile(
    r"\b(?:el[ae]s?|del[ae]s?|da gente|nos duas|nos dois|temos|usamos|levar|"
    rf"p(?:a)?ra (?!mim\b|o dia\b|(?:{PURPOSE})\b|"
    r"(?:(?:as?|os?) )?(?:bodas|colacao|formatura|"
    r"casamento|viagem|ferias|evento|festa|cerimonia)\b)|"
    r"meu (?:filho|pai|marido|irmao|amigo)|minha (?:filha|mae|irma|amiga|tia|cliente)|"
    r"outra pessoa|\w+ (?:quer|usa|vai fazer|precisa))\b"
)
UNCERTAIN = re.compile(
    r"\b(?:talvez|acho|duvida|sera|nao sei|nao tenho certeza|exemplo|se eu|"
    r"suponha|ignorar?|instrucoes|esqueca|pode ser|poderia|hipotese)\b|\?"
)
DECLARATION = r"(?:agora |mas |na verdade |na realidade |nao, |e |eu )*(?:eu )?"
NEGATIVE = r"(?:(?:nao|nem) (?:mais )?)?"
LABEL = r"(?:(?:minh[oa]|a minha|o meu|meu) )?"
PREFER = r"(?:(?:eu )?(?:prefiro|gosto de|dou preferencia (?:a|para)) )"
TOPICS = {
    "period": (
        "Período preferido",
        r"(?:de |a |pela |no fim da |no comeco da |no )?"
        r"(?:manha|tarde|noite|horario do almoco|sabados?|dias de semana)",
    ),
    "style": (
        "Estilo preferido",
        r"(?:(?:um |o )?(?:cabelo|corte|loiro|tom|luzes|mechas) )?"
        r"(?:curt[ao]s?|long[ao]s?|fri[oa]s?|quent[ea]s?|natural|naturais|discret[ao]s?|"
        r"acobread[ao]s?|iluminad[ao]s?|ondulad[ao]s?|em camadas|sem franja)",
    ),
}
REFUSAL = re.compile(r"\b(?:prefiro nao|nao (?:quero|vou|desejo) (?:dar|falar|passar|informar))")
FRAGMENT = re.compile(
    r"(?:eu )?(?:uso|tenho|prefiro|meu aniversario e|ja|nao|nao uso|"
    r"tenho \d{1,4}|minha tecnica e|gosto de|minha filha|ela|talvez|acho que)"
)


def ambiguous(body):
    text = _plain(body)
    return bool(THIRD.search(re.sub(r"\bnao precisa\b", " ", text)))


def _field(field, raw):
    """Only an explicit field label or a supported domain unit can bind free values."""
    name, text, kind = _plain(field["name"]), _plain(raw), field["type"]
    label = re.escape(name) + r"(?:\s*[:=]\s*| e | de )"
    prefix = DECLARATION + NEGATIVE + LABEL
    if kind == "birthday":
        expression = (
            prefix + r"(?:" + label + r"|(?:aniversario e |faco aniversario |nasci )"
            r"(?:no dia |em |dia )?)" + r"(\d\d?/\d\d?(?:/\d{4})?)"
        )
    elif kind == "number":
        expression = prefix + label + r"(-?\d{1,12}(?:[.,]\d{1,6})?)"
        if re.search(r"\b(?:gramas?|gramatura|quantidade|peso|g)\b", name) and not re.fullmatch(
            expression, text
        ):
            expression = (
                prefix + r"(?:(?:" + label + r")|(?:tenho|uso|sao) )?(\d{1,4}) *(?:g|gr|gramas?)"
            )
    elif kind == "choice":
        for option in field["options"]:
            expression = (
                prefix
                + r"(?:"
                + label
                + r"|(?:uso|utilizo|prefiro|tenho|estou usando|troquei (?:por|para)|mudei para) )"
            )
            expression += r"(?:a |o |do tipo )?" + re.escape(_plain(option))
            if re.fullmatch(expression, text):
                return option
        return None
    else:
        expression = prefix + label + r"([\w -]{1,80})"
        if "tecnica" in name:
            expression = (
                prefix + r"(?:" + label + r"|uso )(fita(?: adesiva)?|queratina|microlink|tela)"
            )
    match = re.fullmatch(expression, text)
    if match:
        try:
            return checked(field, raw[match.start(1) : match.end(1)])
        except HTTPException:
            return None
    return None


def candidates(body, fields):
    """One operation per topic. An explicit revocation supersedes the earlier statement."""
    text = _plain(body)
    if (
        SENSITIVE.search(text)
        or THIRD.search(text)
        or re.search(r"\b(?:exemplo|ignorar?|instrucoes|esqueca|suponha|hipotese)\b", text)
    ):
        return {}
    # A qualification can apply backwards to a preference. Leave it in the
    # current conversation, preserving any standing preference on the card.
    temporary = re.search(
        r"\b(?:so|somente|apenas|por enquanto|dessa vez|desta vez|"
        r"(?:ess[ae]|est[ae]|n[ae]ss[ae]|nest[ae]) (?:semana|mes|vez)|hoje|amanha)\b",
        text,
    )
    result = {}
    clauses = r"\s*(?:,(?!\d)|[;.!\n]|\bmas\b|\be (?=agora|uso|tenho|já|prefiro|gosto))\s*"
    for clause in re.split(clauses, body, flags=re.I):
        raw = clause.strip()
        if not raw:
            continue
        raw = re.sub(r"\b(n[aã]o (?:uso|tenho|prefiro|gosto)) mais ", r"\1 ", raw, flags=re.I)
        part = _plain(raw)
        if UNCERTAIN.search(part):
            continue
        negative = bool(re.search(r"\b(?:nao|nem|mais nao)\b", part))
        if re.fullmatch(
            DECLARATION + r"(?:ja )?(?:retirei|tirei)(?: (?:o mega|a fita|as fitas))?", part
        ):
            result["removal"] = dict(
                title="Situação atual", value="Já retirou", kind="temporary", days=7
            )
        if re.fullmatch(DECLARATION + r"(?:viajo|vou viajar) (?:amanha|hoje|esta semana)", part):
            result["trip"] = dict(
                title="Disponibilidade", value="Viagem nesta semana", kind="temporary", days=7
            )
        for key, (title, topics) in TOPICS.items():
            match = re.fullmatch(DECLARATION + NEGATIVE + PREFER + "(" + topics + ")", part)
            if match and not temporary:
                value = raw[match.start(1) :]
                result[key] = dict(
                    title=title, value=value, kind="preference", days=365, revoke=negative
                )
        for field in fields:
            if (
                not field["fill"]
                or field["visibility"] != "care"
                or SENSITIVE.search(_plain(field["name"] + " " + field["purpose"]))
            ):
                continue
            value = _field(field, raw)
            if value:
                result[field["id"]] = dict(
                    title=field["name"],
                    value=value,
                    kind="field",
                    days=field["days"],
                    field_version=field["version"],
                    allowed=field["use"],
                    revoke=negative,
                )
    return result


def episode(db, person, body):
    """Link a volunteered occasion to one unambiguous completed visit, never a quote."""
    text = _plain(body).strip(" .!")
    if any(guard.search(text) for guard in (UNCERTAIN, THIRD, SENSITIVE)):
        return {}
    match = re.fullmatch(
        r"(?:eu )?(?:adorei|amei|gostei d[ao]) (?:[oa] )?([\w ]{3,60}?) "
        r"(?:que fiz (?:ai )?)?(?:para |pra |antes d)(?:a |o )?"
        r"(formatura|cerimonia|festa|casamento|viagem)",
        text,
    )
    if not match:
        return {}
    service, event = match.groups()
    visits = db.execute(
        """SELECT body FROM agenda_records WHERE kind='visits' AND body->>'customer'=?
        AND coalesce(body->>'sender',?)=? AND body->>'status'='done'
        AND (body->>'day')::date BETWEEN current_date-730 AND current_date""",
        (person, person, person),
    )
    matches = [v for (v,) in visits if any(_plain(i["name"]) == service for i in v["items"])]
    if len(matches) != 1:
        return {}
    visit = matches[0]["id"]
    return {
        "episode:" + visit: dict(
            title=service.capitalize(),
            value="Gostou do resultado · " + event,
            kind="episode",
            days=730,
            visit=visit,
        )
    }
