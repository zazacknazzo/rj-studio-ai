"""Limit historical fear handling to an explicitly scoped laboratory turn."""

import re
from contextlib import contextmanager

from rj_studio_ai.livia_persona import past_damage_only

_WORRY = (
    r"(?:eu )?(?:tenho|to com|estou com) (?:muito )?(?:medo|receio)"
    r"(?: de (?:(?:fazer|refazer|repetir) )?(?:a |as |uma )?"
    r"(?:progressiva|luzes|mechas|quimica|descoloracao|alisamento))?"
)
_PAST = r"(?:[dn]a (?:ultima|outra) vez|no ano passado|ha anos|anos atras)"
_BREAKAGE = r"(?:o )?meu cabelo quebrou(?: muito| bastante)?"
# Positive evidence on the entire turn. Unrecognized tails (including symptoms,
# complaints, attribution to the salon or requests for advice) keep the veto.
_PAST_WORRY = re.compile(
    rf"(?:{_WORRY} (?:(?:porque|pq|pois) )?(?:{_PAST} {_BREAKAGE}|{_BREAKAGE} {_PAST})"
    rf"|(?:{_PAST} {_BREAKAGE}|{_BREAKAGE} {_PAST}) (?:e |por isso )?{_WORRY})"
)


def past_only(text):
    return bool(_PAST_WORRY.fullmatch(re.sub(r"[\s,!.]+", " ", text).strip()))


@contextmanager
def scope(enabled=True):
    token = past_damage_only.set(past_only if enabled is True else None)
    try:
        yield
    finally:
        past_damage_only.reset(token)
