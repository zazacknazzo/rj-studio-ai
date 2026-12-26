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


_INTEGER_PLACES = 12
_FRACTION_PLACES = 6
_DECIMAL = rf"-?\d{{1,{_INTEGER_PLACES}}}(?:[,.]\d{{1,{_FRACTION_PLACES}}})?"
_BIRTHDAY = r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?"
_DATE_TOKEN = re.compile(rf"(?<![\w/+−-])(?<!\d[.,:]){_BIRTHDAY}(?!\w|\s*/|[.,:-]\d)")


def _birthday(value):
    """Canonicalize day/month without completing, discarding or changing a year."""
    match = re.fullmatch(_BIRTHDAY, value)
    if not match:
        return None
    day, month, year = match.groups()
    try:
        birth = date(int(year or 2000), int(month), int(day))
    except ValueError:
        return None
    if year and (birth > date.today() or birth.year < 1900):
        return None
    return birth.strftime("%d/%m/%Y" if year else "%d/%m")


def input_format(field):
    if field["type"] != "number":
        return dict(format=field["type"])
    return dict(
        format="decimal",
        source="numeric_literal",
        decimal_separators=[",", "."],
        max_integer_digits=_INTEGER_PLACES,
        max_decimal_places=_FRACTION_PLACES,
        unit=measurement_unit(field),
        rounding=False,
    )


def checked(field, value):
    """A year is optional. Day/month stays day/month; never infer a birth year."""
    if not value:
        return ""
    if field["type"] == "choice":
        require(value in field["options"], "Confira a opção escolhida.")
    elif field["type"] == "number":
        require(re.fullmatch(_DECIMAL, value), "Informe um número.")
    elif field["type"] == "birthday":
        value = _birthday(value)
        if value is None:
            raise HTTPException(422, "Use dia/mês ou dia/mês/ano válidos.")
    return value


# Unit symbols are part of the data type, independent of service and intent.
# No implicit conversion or rounding, including the sign or decimal suffix.
_UNITS = {
    "g": "grama",
    "kg": "quilograma",
    "mg": "miligrama",
    "cm": "centímetro",
    "mm": "milímetro",
    "ml": "mililitro",
    "m": "metro",
    "min": "minuto",
}
_QUANTITY = re.compile(r"(?<![\w+−-])(?<!\d[.,:/])(-?[0-9]+(?:[.,][0-9]+)?)(?![0-9]|[.,:/]\d)")


def measurement_unit(field):
    unit = field.get("unit")
    if not unit:
        # Existing installations identify some dimensions only in the field title.
        title = field.get("name", "").casefold().split()
        unit = next((k for k, v in _UNITS.items() if v in title or v + "s" in title), None)
    return unit


def rejection(field, source):
    """Distinguish a missing literal in a source from a disabled capability."""
    reason = "value_not_verified"
    if field.get("type") == "number" and source is not None and not _QUANTITY.search(source):
        reason = "missing_numeric_literal_in_customer_text"
    return dict(field=field["id"], required=input_format(field), reason=reason, writable=True)


def scalar(field, value, source=None):
    """Accept a typed scalar or the same quantity with an explicit matching dimension."""
    if field.get("type") == "birthday" and value:
        # Keep a rejected proposal distinct from a request to remove the field.
        return _birthday(value) or value
    unit = measurement_unit(field)
    if field.get("type") == "number" and value and unit in _UNITS:
        selected = value.strip()
        match = re.match(
            rf"({_DECIMAL})\s*(?:{unit}|{_UNITS[unit]}s?)(?=\s|$)",
            selected,
            re.I,
        )
        if match:
            tail = selected[match.end() :]
            if not tail:
                return match[1]
            # A description must be a literal excerpt with a single explicit
            # measurement, never a model-generated expression or another unit.
            # supports() still checks the complete source, including boundaries.
            if (
                source
                and selected in source
                and not any(c.isnumeric() for c in tail)
                and not tail.lstrip().startswith(("/", "²", "³"))
            ):
                return match[1]
    return value


def supports(field, value, body):
    if field.get("type") == "birthday":
        expected = _birthday(value)
        return expected is not None and any(
            _birthday(token[0]) == expected for token in _DATE_TOKEN.finditer(body)
        )
    if field.get("type") == "choice":
        return value in field.get("options", ())
    if field.get("type") != "number":
        return value in body
    unit = measurement_unit(field)
    for match in _QUANTITY.finditer(body):
        if value != match[1] or body[: match.start()].rstrip().endswith(
            ("$", "€", "£", "−", "-", "+")
        ):
            continue
        suffix = body[match.end() :]
        if unit:
            if unit in _UNITS and re.match(
                rf"\s*(?:{unit}|{_UNITS[unit]}s?)(?![\w/²³])", suffix, re.I
            ):
                return True
        elif not re.match(r"\w|\s*[%/]", suffix):
            return True
    return False
