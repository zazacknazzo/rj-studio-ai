"""BRL literals and monetary spans. No customer-intent or service classifier."""

import re
import unicodedata
from typing import NamedTuple

from .crm_values import _plain
from .slot_proof import _CLOCK


class Amount(NamedTuple):
    start: int
    end: int
    cents: int


_BRL = re.compile(r"(?:R\$|\bBRL\b)\s*", re.I)
_NUMBER = re.compile(
    r"(?<!\w)([0-9]{1,3}(?:\.[0-9]{3}){1,4}|[0-9]{1,14})(?:,([0-9]{2}))?(?!\w|[.,][0-9])"
)
_UNITS = "zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze"
_TEENS = "dezesseis dezessete dezoito dezenove"
_TENS = "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa"
_HUNDREDS = (
    "cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos"
)
_VALUES = {
    **{word: i for i, word in enumerate((_UNITS + " " + _TEENS).split())},
    **{word: i * 10 for i, word in enumerate(_TENS.split(), 2)},
    **{word: i * 100 for i, word in enumerate(_HUNDREDS.split(), 1)},
    "cem": 100,
    "catorze": 14,
    "duas": 2,
    "mil": 1000,
}
_WORD = "(?:" + "|".join(_VALUES) + ")"
_WORDS = rf"\b{_WORD}(?:\s+(?:e\s+)?{_WORD}){{0,10}}\b"
_VALUE = re.compile(rf"(?:{_NUMBER.pattern}|{_WORDS})")
_UNSUPPORTED_SCALE = re.compile(r"\s+(?:milh|bilh|trilh)(?:ao|oes)\b")
_CENTAVOS = re.compile(r"\s*centavos?\b")
_BRL_SUFFIX = re.compile(r"\s+brl\b(?!\s*\d)")
_REAIS = re.compile(r"\s*(?:reais|real)\b")
_CHANGE = re.compile(rf"\s+e\s+({_WORDS}|\d{{1,2}})\s+centavos?\b")
_PRICE = re.compile(
    r"\b(?:custam?|ficam?|sai|saem|preco|valor|total|a partir de|desde|sao|e|por)"
    r"(?:\s+(?:por|em|de|e))?\s*[:=]?\s*$"
)
_UNIT = re.compile(
    r"\s*(?:min(?:utos?)?|h|horas?|horarios?|dias?|semanas?|meses|pessoas?|gramas?|g|cm|ml|vezes|anos?)\b"
)
_RATE = re.compile(r"\s*(?:%|por\s+cento\b(?! e ))")
_INSTALLMENTS = re.compile(r"\b(\d+)\s*x\b")


# Explicit monetary units, never exchange rates or a classifier of customer intent.
_OTHER_CURRENCY = (
    r"(?:usd|eur|gbp|chf|cad|aud|nzd|jpy|cny|hkd|ars|uyu|pyg|clp|cop|mxn|pen|bob|"
    r"krw|inr|rub|zar|sek|nok|dkk|aed|btc|us\$|c\$|dolar(?:es)?|dollars?|euros?|"
    r"libras?|pesos?|ienes?|francos?|yuan(?:s)?|bitcoins?)"
)
_OTHER_BEFORE = re.compile(rf"\b{_OTHER_CURRENCY}$")
_OTHER_AFTER = re.compile(rf"{_OTHER_CURRENCY}(?!\w)")


def _other_currency(before, after):
    before, after = before.rstrip(), after.lstrip()
    return bool(
        (before and unicodedata.category(before[-1]) == "Sc")
        or (after and unicodedata.category(after[0]) == "Sc")
        or _OTHER_BEFORE.search(before)
        or _OTHER_AFTER.match(after)
    )


def installments(text):
    return set(_INSTALLMENTS.findall(_plain(text)))


def _ambiguous_word(token, before):
    """Keep bare counts and the second half of a percentage out of monetary proof."""
    return token[0] in {"um", "dois", "duas", "tres"} or (
        token[0] == "cento" and re.search(r"\bpor\s*$", before)
    )


def unassigned_numbers(text, values, labels):
    """Separate bare numbers from quantities, measurements and calendar expressions."""
    for token in _VALUE.finditer(text):
        if any(v.start <= token.start() < v.end for v in values):
            continue
        before, after = text[: token.start()], text[token.end() :]
        if _RATE.match(after) or (token[0] == "cento" and before.endswith("por ")):
            continue
        if _UNIT.match(after) or _INSTALLMENTS.match(text, token.start()):
            continue
        if after.startswith(("/", ":")) or re.search(r"\d[:/]$", before):
            continue
        if (
            token[1]
            and int(token[1].replace(".", "")) <= 31
            and re.search(r"\b(?:as|das|dia)\s+$", before)
        ):
            continue
        if not token[1] and _VALUES.get(token[0], 100) < 20:
            continue
        if any(re.match(rf"\s+{re.escape(label)}s?\b", after) for label in labels):
            continue
        # Ellipsis of a physical unit ("40 minutos e a escova, 30").
        if not values and any(_UNIT.match(text, t.end()) for t in _VALUE.finditer(before)):
            continue
        yield token


def _cents(match):
    if not match[1]:
        return 100 * _cardinal(match[0])
    return 100 * int(match[1].replace(".", "")) + int(match[2] or 0)


def _cardinal(text):
    if text.isdigit():
        return int(text)
    text = " ".join(text.split())
    if text.startswith("mil "):
        return 1000 + _cardinal(text[4:].removeprefix("e "))
    groups = text.split(" mil ")
    if len(groups) > 2:
        raise ValueError("ambiguous scale")
    if len(groups) == 2:
        return _cardinal(groups[0]) * 1000 + _cardinal(groups[1].removeprefix("e "))
    if text.endswith(" mil"):
        return _cardinal(text[:-4]) * 1000
    numbers = [_VALUES[word] for word in text.split() if word != "e"]
    if any(
        a < 20 or b >= (100 if a >= 100 else 10) for a, b in zip(numbers, numbers[1:], strict=False)
    ):
        raise ValueError("ambiguous numeral")
    return sum(numbers)


def rates(text):
    """Explicit percentages, independent of their spelling."""
    result = set()
    for m in re.finditer(rf"({_WORDS}|\b\d+(?:,\d+)?)\s*(?:%|por cento\b(?! e ))", _plain(text)):
        try:
            result.add(m[1] if "," in m[1] else str(_cardinal(m[1])))
        except ValueError:
            result.add("invalid")
    return result


def quantity(text, label):
    """Literal count next to a published service name. No inference about people."""
    token = re.search(rf"({_WORDS}|\b\d{{1,3}})\s+{re.escape(_plain(label))}s?\b", text)
    if token:
        try:
            return _cardinal(token[1])
        except ValueError:
            return None
    return None


def money(text, *, explicit=False):
    """Return positions in display order. A malformed explicit value invalidates all proof."""
    text = _plain(text)
    result = []
    suffixes = set()
    through = 0
    for value in _VALUE.finditer(text):
        if value.start() < through:
            continue
        # A mixed-scale number is outside the exact integer / BRL grammar.
        # Never certify just its numeric prefix or just the cardinal suffix.
        if (
            explicit
            and not value[1]
            and _VALUES.get(value[0].split()[0], 0) >= 1000
            and re.search(r"\d\s+$", text[: value.start()])
        ):
            return None
        prefix = re.search(
            r"(?:R\$|\bBRL\b)\s*$", text[max(0, value.start() - 12) : value.start()], re.I
        )
        start = value.start() - (len(prefix[0]) if prefix else 0)
        if prefix and start in suffixes:
            return None  # a single unit cannot qualify two separate values
        unit = _REAIS.match(text, value.end())
        if explicit and not unit and (suffix := _BRL_SUFFIX.match(text, value.end())):
            suffixes.add(suffix.end() - 3)
            unit = suffix
        end = unit.end() if unit else value.end()
        before = text[max(0, start - 48) : start]
        # Never validate the mantissa alone as a BRL amount. Mixed scales are
        # unsupported, and the unit of a standalone fractional amount is cents.
        if (
            explicit
            and (scale := _UNSUPPORTED_SCALE.match(text, value.end()))
            and (prefix or re.match(r"\s+(?:de\s+)?reais\b", text[scale.end() :]))
        ):
            return None
        cents_unit = _CENTAVOS.match(text, value.end()) if explicit else None
        if (prefix or unit or cents_unit) and re.search(r"\d[,.]$", before):
            return None
        if explicit and (prefix or unit or cents_unit):
            left, right = before, text[end:]
            if cents_unit:
                left = left.removesuffix(" e ")
                right = text[cents_unit.end() :].lstrip().removeprefix("de ")
            if _other_currency(left, right):
                if cents_unit and not prefix:
                    continue
                return None
            # A unary minus cannot attest a positive price. A hyphen between
            # two complete amounts may delimit a range, checked by the caller.
            dash = before.endswith(("-", "–"))
            if before.rstrip().endswith("−") or (
                dash and not (result and text[result[-1].end : start].strip() in {"-", "–"})
            ):
                return None
        if cents_unit:
            if prefix or (value[1] and (value[2] or len(value[1]) > 2)):
                return None
            try:
                fraction = _cardinal(value[0])
            except ValueError:
                return None
            if fraction >= 100:
                return None
            result.append(Amount(start, cents_unit.end(), fraction))
            through = cents_unit.end()
            continue
        if not (prefix or unit):
            if explicit:
                # A foreign major unit can also own the fractional suffix.
                if _other_currency(before, "") and (change := _CHANGE.match(text, end)):
                    through = change.end()
                continue
            range_end = result and text[result[-1].end : start].strip() in {"a", "ate", "-"}
            if (
                not (
                    _PRICE.search(before) or range_end or value[2] or re.search(r"\D:\s*$", before)
                )
                or _UNIT.match(text, end)
                or _RATE.match(text, end)
                or _ambiguous_word(value, before)
                or text[end:].startswith(("/", ":", "%"))
                or re.search(r"\d[:/]$", before)
                or (before.endswith(" e ") and (value[0] in _VALUES and _VALUES[value[0]] < 20))
            ):
                continue
        try:
            if not explicit and unit and before.endswith("entre ") and " e " in value[0]:
                # The conjunction in a range can also join the words of one number.
                cuts = []
                for delim in re.finditer(" e ", value[0]):
                    try:
                        a, b = (
                            _cardinal(value[0][: delim.start()]),
                            _cardinal(value[0][delim.end() :]),
                        )
                    except ValueError:
                        continue
                    if a < b:
                        cuts.append((a, b, delim.start()))
                if len(cuts) != 1:
                    return None
                a, b, cut = cuts[0]
                result.extend(
                    [Amount(start, start + cut, a * 100), Amount(start + cut + 3, end, b * 100)]
                )
                through = end
                continue
            cents = _cents(value)
            if change := _CHANGE.match(text, end):
                fraction = _cardinal(change[1])
                if fraction >= 100 or value[2]:
                    return None
                cents += fraction
                end = change.end()
                if explicit and _other_currency("", text[end:].lstrip().removeprefix("de ")):
                    return None
        except ValueError:
            return None
        result.append(Amount(start, end, cents))
        through = end
    if any(
        mark.start() not in suffixes and not any(m.start == mark.start() for m in result)
        for mark in _BRL.finditer(text)
    ):
        return None
    if explicit:
        return result
    for token in re.finditer(r"\b(?:gratis|gratuit[oa]s?|de graca|cortesia|sem custo)\b", text):
        result.append(Amount(*token.span(), 0))
    return sorted(result)


def amounts(text):
    found = money(text)
    return None if found is None else [m.cents for m in found]


def currency_amounts(text):
    """Only actual BRL units. Unmarked claims belong to the factual verifier."""
    found = money(text, explicit=True)
    return None if found is None else [value.cents for value in found]


_DIGITS = re.compile(r"\d+")
_MONTH_NUMBER = r"(?:0[1-9]|1[0-2])"
_DAY_NUMBER = r"(?:0?[1-9]|[12]\d|3[01])"
_HOUR_WORDS = "|".join(word for word, value in _VALUES.items() if 1 <= value <= 12)
_HALF_DAY = re.compile(
    rf"\b(0?[1-9]|1[0-2]|{_HOUR_WORDS})\s+da\s+(?:manha|tarde|noite|madrugada)\b"
)
_MONTH_NAME = (
    r"(?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)"
)
_CALENDAR = re.compile(
    rf"\b(?:dia\s+)?{_DAY_NUMBER}/(?:0?[1-9]|1[0-2])(?:/\d{{2}}(?:\d{{2}})?)?\b"
    rf"|\bdia\s+{_DAY_NUMBER}\b|\b(?:as|das)\s+(?:[01]?\d|2[0-3])\b"
    rf"|\b(?:{_DAY_NUMBER}\s+de\s+)?{_MONTH_NAME}(?:\s+de\s+\d{{4}})?\b"
    rf"|\b{_DAY_NUMBER}-{_MONTH_NUMBER}-\d{{4}}\b|\b\d{{4}}-{_MONTH_NUMBER}-{_DAY_NUMBER}\b"
)


def _calendar_numbers(text):
    """Identify exact numeric spans, never unrelated occurrences of the same value."""
    return {literal.span(1) for literal in _HALF_DAY.finditer(text)} | {
        number.span()
        for pattern in (_CLOCK, _CALENDAR)
        for literal in pattern.finditer(text)
        for number in _DIGITS.finditer(text, *literal.span())
    }


def _source_numbers(normalized):
    """Exclude counts, calendar labels and measurements before checking monetary units."""
    calendar = _calendar_numbers(normalized)
    for token in _VALUE.finditer(normalized):
        before, after = normalized[: token.start()].rstrip(), normalized[token.end() :].lstrip()
        if (
            token.span() in calendar
            or (_ambiguous_word(token, before) and not _other_currency(before, after))
            or after.startswith(("%", "/", ":", "²", "³"))
            or _UNIT.match(after)
            or _RATE.match(after)
            or _INSTALLMENTS.match(normalized, token.start())
        ):
            continue
        yield token, before, after


def amount_free(text):
    """A malformed or foreign amount cannot be treated as an empty follow-up."""
    normalized = _plain(text)
    return currency_amounts(normalized) == [] and not any(_source_numbers(normalized))


def source_amounts(text):
    """Numeric evidence at a source selected by the verifier, never a budget detector."""
    normalized = _plain(text)
    found = currency_amounts(normalized)
    if found is None:
        return set()
    if found:
        return set(found)
    values = set()
    for token, before, after in _source_numbers(normalized):
        if (
            re.search(r"(?:\d[.,]|[+−–/:€£$-])$", before)
            or _other_currency(before, after)
            or _CENTAVOS.match(after)
            or _UNSUPPORTED_SCALE.match(normalized, token.end())
        ):
            continue
        try:
            values.add(_cents(token))
        except ValueError:
            continue  # Never certify individual pieces of a malformed cardinal.
    return values
