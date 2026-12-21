"""Limit historical fear handling to an explicitly scoped laboratory turn."""

import re
from contextlib import contextmanager

from rj_studio_ai.livia_persona import explicit_review, past_damage_only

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


def direct_request(text):
    # Only explicit requests. Never turn a commercial requirement into authority.
    if re.search(r"\b(?:nao|nem|nunca)\b[^.!?]*(?:conversar|falar)", text):
        return False
    return bool(
        re.search(
            r"\b(?:conversar|falar)(?: em particular)? com "
            r"(?:alguem|uma pessoa|a equipe|quem resolve|uma atendente)\b",
            text,
        )
    )


@contextmanager
def scope(enabled=True, *, direct=False):
    review = explicit_review.set(direct_request if direct else None)
    token = past_damage_only.set(past_only if enabled is True else None)
    try:
        yield
    finally:
        past_damage_only.reset(token)
        explicit_review.reset(review)
