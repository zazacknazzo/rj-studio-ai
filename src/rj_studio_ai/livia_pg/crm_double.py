"""Unpaid local demonstration of the event format, never a real inference."""

from . import crm_leads
from .agenda_catalog import offers
from .agenda_chat import _identity, _plain


def events(body, edition):
    services = list(offers(edition))
    text = _plain(body)
    wanted = [s["id"] for s in crm_leads.interests(text, services)]
    removed = set(crm_leads.withdrawn(text, services)) - set(wanted)

    def item(kind, key):
        return dict(kind=kind, service=key, quote=body, when=None, condition=None, subject="self")

    simulated = [item("interest", k) for k in wanted] + [
        item("withdraw", k) for k in sorted(removed)
    ]
    if crm_leads.callback(text):
        simulated.extend(item("callback", k) for k in wanted or [None])
    if _identity(body):
        simulated.append(item("introduction", None))
    return simulated
