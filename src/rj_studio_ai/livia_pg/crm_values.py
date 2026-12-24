"""Shared validation and text normalization without loading PostgreSQL or a store."""

import re
import unicodedata
from datetime import date

from fastapi import HTTPException

from .agenda_rules import require

# A purpose or time complement is not a beneficiary. Both the privacy
# filter and the scheduling gate must retain the rest of a mixed request.
PURPOSE = (
    r"(?:outro|(?:o )?proximo) (?:dia|mes|ano|periodo)|"
    r"(?:outra|(?:a )?proxima) (?:hora|semana|vez|data)|mais tarde|depois|"
    r"que (?:horas?|dia)|remarcar|confirmar|cancelar|marcar|fazer|agendar|cortar|"
    r"tirar|aparar|manter|saber|ver|entender|mudar|conferir|vender|comprar|"
    r"(?:[a-z]{3,}(?:ar|er|ir)) (?=(?:os?|as?|meu|minha|um|uma|mais|menos)\b)"
)


def _plain(text):
    return "".join(
        c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)
    )


def checked(field, value):
    """A year is optional. Day/month stays day/month; never infer a birth year."""
    if not value:
        return ""
    if field["type"] == "choice":
        require(value in field["options"], "Confira a opção escolhida.")
    elif field["type"] == "number":
        require(re.fullmatch(r"-?\d{1,12}(?:[,.]\d{1,6})?", value), "Informe um número.")
    elif field["type"] == "birthday":
        try:
            match = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", value)
            if not match:
                raise ValueError()
            day, month, year = match.groups()
            birth = date(int(year or 2000), int(month), int(day))
            if year and (birth > date.today() or birth.year < 1900):
                raise ValueError()
            value = birth.strftime("%d/%m/%Y" if year else "%d/%m")
        except ValueError:
            raise HTTPException(422, "Use dia/mês ou dia/mês/ano válidos.") from None
    return value
