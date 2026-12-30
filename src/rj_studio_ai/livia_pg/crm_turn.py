"""A single decision for opportunities and contact. Never a dispatch authority."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from rj_studio_ai.knowledge_versions import canonical

from . import crm_leads
from .agenda_catalog import mentions, offers
from .agenda_chat import _day, _plain, _third_party
from .interpret import mode


def migrate(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS crm_turns (
            inbound bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
            conversation text NOT NULL, customer text NOT NULL, received timestamptz NOT NULL,
            publication bigint NOT NULL, fingerprint text NOT NULL, result jsonb
        );
        CREATE INDEX IF NOT EXISTS crm_turn_conversation ON crm_turns(conversation,inbound DESC)
    """)


def _version(db, customer):
    # Closing, replacing or editing a lead (including an ABA change) invalidates
    # a proposal in flight. Store only the digest, never duplicate private notes.
    versions = db.execute(
        "SELECT id,body->>'version' FROM crm_leads WHERE customer=? ORDER BY id",
        (customer,),
    ).fetchall()
    profile = db.execute(
        "SELECT body->>'version' FROM crm_profiles WHERE id=?", (customer,)
    ).fetchone()
    return sha256(canonical([versions, profile]).encode()).hexdigest()


def receive(store, db, opaque, customer, inbound, now):
    """Fence every new inbound, including turns that never reach generation."""
    if mode() not in ("apply", "contextual") and (
        not db.execute("SELECT to_regclass('public.crm_turns')").fetchone()[0]
        or not db.execute(
            "SELECT 1 FROM crm_turns WHERE conversation=? LIMIT 1", (opaque,)
        ).fetchone()
    ):
        return False
    db.execute(
        """INSERT INTO crm_turns(inbound,conversation,customer,received,publication,fingerprint)
        VALUES(?,?,?,?,?,?)""",
        (inbound, opaque, customer, now, store.profile.version, _version(db, customer)),
    )
    # The queue can already be materialized when the next message arrives.
    # Preserve its ID, owner, date and history. No window for a stale callback.
    from . import tasks

    for (task,) in db.execute(
        """SELECT body FROM care_tasks WHERE body->>'customer'=? AND body->>'kind'='return'
        AND body->>'status'='open'""",
        (customer,),
    ).fetchall():
        tasks.await_contact(task)
        tasks._save(db, task, "Nova mensagem · retorno suspenso", now)
    return True


def policies(db):
    """Only managed conversations. Keep their fences when the flag rolls back."""
    if not db.execute("SELECT to_regclass('public.crm_turns')").fetchone()[0]:
        return {}
    return {
        opaque: (customer, result)
        for opaque, customer, result in db.execute(
            """SELECT DISTINCT ON (conversation) conversation,customer,result FROM crm_turns
            ORDER BY conversation,inbound DESC"""
        )
    }


def policy(policies, person):
    row = policies.get(person["conversation"])
    if not row:
        return None
    customer, decision = row
    if customer != person["id"] or not decision:
        return {"pending": True}
    return decision


def contact_status(policy, service):
    if not policy:
        return None
    if service in policy.get("blocked", ()):
        return "Contato recusado"
    if policy.get("pending") or service in policy.get("hold", ()):
        return "Retorno suspenso para conferência"
    return None


def _prior(db, opaque, first, customer, current, *, free_crm=False):
    last = db.execute(
        """SELECT inbound,customer,result FROM crm_turns
        WHERE conversation=? AND inbound<? ORDER BY inbound DESC LIMIT 1""",
        (opaque, first),
    ).fetchone()
    if not last:
        return {}
    if last[1] == customer and last[2]:
        return last[2]
    # A skipped, failed or out-of-order interpretation cannot be erased by
    # the next "thank you". Require new explicit authority for these scopes.
    earlier = db.execute(
        """SELECT result FROM crm_turns WHERE conversation=? AND inbound<? AND customer=?
        AND result IS NOT NULL ORDER BY inbound DESC LIMIT 1""",
        (opaque, first, customer),
    ).fetchone()
    policy = earlier[0] if earlier else {}
    if free_crm and last[1] == customer and last[2] is None:
        from . import crm52

        if crm52.interrupted_command(db, last[0], customer, current, policy):
            # Never carry a cancelled appointment or a contact grant across a gap.
            return dict(
                hold=policy.get("hold", []),
                blocked=policy.get("blocked", []),
                withdrawn=sorted(crm52._withdrawn(policy)),
            )
    policy["hold"] = sorted(set(policy.get("hold", [])) | set(current) | {"*"})
    return policy


_CONTACT = re.compile(r"\b(?:retorn\w*|contato|cham\w*|lig\w*|avis\w*|falo|falar)\b")
conditional = re.compile(r"\b(?:se|caso|talvez|desde que|so quando|depend\w*)\b").search


def _request(event, body, now, services, key):
    """Positive contact authority needs the unabridged, unconditional request.

    The quote may omit a negation or an earlier condition. Inspect the actual
    customer clause as well. The model cannot choose the date or recipient.
    """
    raw = _plain(body)
    excerpt = _plain(event["quote"])
    if not crm_leads.callback(excerpt) or event.get("condition"):
        return
    # Split only at sentence boundaries, never at a comma before a condition.
    if conditional(raw) or _third_party(raw, services):
        return
    clauses = re.split(r"[.!?;]+", raw)
    for part in clauses:
        if re.search(r"\b(?:nao|nem|nunca|dispenso)\b", part) and (
            _CONTACT.search(part) or not any(mentions(part, services))
        ):
            return
        if re.search(r"\beu\s+(?:chamo|aviso|falo|retorno)\b", part):
            return
    requests = [part for part in clauses if crm_leads.callback(part)]
    if len(requests) != 1:
        return
    targets = {s["id"] for _, s in mentions(requests[0], services) if s}
    if targets and key not in targets:
        return
    when = event.get("when")
    if when and when not in body:
        return
    declared = _day(_plain(when), now.date()) if when else None
    proved = _day(requests[0], now.date())
    if not proved:
        # "Today" is safe only for a bare, immediate request. A missing
        # date parser result does not mean an unknown condition is met.
        if not crm_leads.CONTACT_REQUEST.fullmatch(requests[0].strip()):
            return
        following = [p.strip() for p in clauses[clauses.index(requests[0]) + 1 :] if p.strip()]
        if following:
            if len(following) != 1 or (
                len(following[0].split()) > 1 and following[0] != _plain(when or "")
            ):
                return
            proved = _day(following[0], now.date())
            if not proved:
                return
    if when and (not declared or declared != proved):
        return
    due = proved or now.date().isoformat()
    return due if due >= now.date().isoformat() else None


def _resolve(db, customer, services, current, body, events, now, prior, approved):
    keys = {s["id"]: s for s in services}
    mentioned = {s["id"] for _, s in mentions(_plain(body), services) if s}
    stamp = int(now.timestamp() * 1000)
    hold = set(prior.get("hold", []))
    blocked = set(prior.get("blocked", []))
    generic = prior.get("generic")
    grouped = defaultdict(dict)
    trace = []
    uncertain = set()
    scopes = set(current) | mentioned | {"*"}
    if not approved:
        hold.update(scopes)
    for event in events:
        kind = event["kind"]
        if kind == "temporary":
            hold.update([event["service"]] if event["service"] in keys else scopes)
            continue
        if kind not in {
            "interest",
            "objection",
            "query",
            "choose",
            "replace",
            "withdraw",
            "callback",
            "refuse",
            "uncertain",
            "hypothesis",
            "compare",
        }:
            continue
        key = event["service"] or "*"
        if kind == "objection" and key == "*" and not mentioned and len(current) == 1:
            key = next(iter(current))
        quote = event["quote"]
        if (
            not quote.strip()
            or quote not in body
            or event["subject"] != "self"
            or (key != "*" and key not in keys)
        ):
            uncertain.update(scopes)
            continue
        if event["condition"] or kind == "uncertain":
            guard = hold if kind == "callback" else uncertain
            guard.update(scopes if key == "*" else [key])
            continue
        # An implicit subject can point at the sole open interest. It never
        # borrows another service's contact decision.
        if key != "*" and key not in mentioned and not (not mentioned and set(current) == {key}):
            uncertain.add(key)
            continue
        quoted = {s["id"] for _, s in mentions(_plain(quote), services) if s}
        if key != "*" and quoted and key not in quoted:
            uncertain.add(key)
            continue
        if kind == "withdraw":
            # Losing an opportunity needs evidence about that service. A
            # callback refusal cannot double as withdrawal, even with exactly
            # one open interest. A distinct service clause may support both
            # changes in the same turn.
            independent = key in quoted and any(
                not _CONTACT.search(clause)
                and (clause in _plain(quote) or _plain(quote) in clause)
                and any(s and s["id"] == key for _, s in mentions(clause, services))
                for clause in crm_leads._BOUNDARY.split(_plain(body))
            )
            if not independent:
                hold.update(scopes if key == "*" else [key])
                continue
        if kind in grouped[key] and grouped[key][kind] != event:
            uncertain.add(key)
        grouped[key][kind] = event
        trace.append(dict(kind=kind, service=key, offset=body.index(quote), length=len(quote)))
    if _third_party(_plain(body), services):
        # A third-party conversation can suspend a callback, never alter
        # the card. A refusal still suppresses all related contact actions.
        if "refuse" in grouped["*"]:
            blocked.update(scopes)
        return dict(prior, hold=sorted(hold | scopes), blocked=sorted(blocked), events=[])
    if "refuse" in grouped["*"]:
        blocked.update(scopes)
    elif "callback" in grouped["*"]:
        choices = {
            k
            for k, v in grouped.items()
            if k != "*" and {"interest", "choose", "query", "replace"} & v.keys()
        }
        if not mentioned and len(current) == 1:
            choices = set(current)
        event = grouped["*"]["callback"]
        if choices:
            for key in choices:
                grouped[key].setdefault("callback", event)
        elif mentioned or current:
            uncertain.update(scopes)
        elif (
            approved and (due := _request(event, body, now, services, "*")) and "*" not in uncertain
        ):
            generic = dict(at=stamp, due=due)
            hold.discard("*")
            blocked.discard("*")
        else:
            uncertain.add("*")
    if "*" in blocked:
        generic = None
    # A missing/partial event on a possible reversal is not renewed authority.
    text = _plain(body)
    contact_event = any("refuse" in g or "callback" in g for g in grouped.values())
    if not contact_event and _CONTACT.search(text):
        hold.update(scopes)
    # No inferred withdrawal is needed to suspend a conflicting callback.
    # A coherent withdrawal of one service leaves the others alone.
    if crm_leads._DOUBT.search(text) and not contact_event:
        revoked = {k for k, group in grouped.items() if "withdraw" in group}
        if not revoked:
            hold.update(mentioned or scopes)
        elif not revoked <= mentioned:
            hold.update(scopes)
    if any("replace" in group for group in grouped.values()):
        # A new target cannot silently inherit or validate earlier obligations.
        hold.update(set(current) - set(mentioned))
    for key, group in grouped.items():
        if key == "*":
            continue
        old = current.get(key)
        positive = bool({"interest", "query", "choose", "replace"} & group.keys())
        if "refuse" in group:
            blocked.add(key)
        if "withdraw" in group:
            if (
                positive
                or "hypothesis" in group
                or "callback" in group
                or conditional(_plain(group["withdraw"]["quote"]))
            ):
                uncertain.add(key)
            else:
                blocked.add(key)
                if old and old.get("automatic") and key not in uncertain:
                    crm_leads.retire(db, old, now)
                continue
        due = None
        if "callback" in group and "refuse" not in grouped["*"] and "refuse" not in group:
            due = _request(group["callback"], body, now, services, key)
            if not due or "hypothesis" in group or "compare" in group:
                hold.add(key)
                due = None
            elif approved and key not in uncertain:
                hold.discard(key)
                blocked.discard(key)
        if not approved or key in uncertain or (old and not old.get("automatic")):
            continue
        objection = "objection" in group and crm_leads.price_objection(
            _plain(group["objection"]["quote"])
        )
        if not old and not (positive or due or objection):
            continue
        if old and not due and not objection:
            continue
        item = dict(old) if old else crm_leads.new_interest(customer, keys[key])
        if objection:
            item["objection"] = "Preço acima do esperado"
        if due:
            item.update(
                actionVersion=item["version"] + 1,
                callbackAt=stamp,
                stage="requested",
                action="Retornar sobre " + item["name"],
                due=due,
            )
        crm_leads.put(db, dict(item, version=item["version"] + 1, at=now.isoformat()))
    for key, old in current.items():
        if key in blocked and old.get("automatic") and old["stage"] == "requested":
            if "withdraw" in grouped[key]:
                continue
            crm_leads.remove_callback(db, old, now)
    hold.update(uncertain)
    return dict(hold=sorted(hold), blocked=sorted(blocked), generic=generic, events=trace)


@dataclass(frozen=True)
class Batch:
    customer: str
    opaque: str
    now: datetime
    body: str
    current: dict
    prior: dict


def current_batch(store, db, inbound, *, free_crm=False):
    """Resolve only a complete, current batch once, under the responder's fence."""
    from . import crm

    rows = db.execute(
        """SELECT m.id,i.opaque_id,t.customer,t.received,t.publication,t.fingerprint,m.body,
        m.conversation_id,a.zone,t.result FROM messages m
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        LEFT JOIN crm_turns t ON t.inbound=m.id AND t.conversation=i.opaque_id
        CROSS JOIN agenda_control a
        WHERE m.id=? OR m.id IN (SELECT member_id FROM waha_message_batches WHERE leader_id=?)
        ORDER BY m.id""",
        (inbound, inbound),
    ).fetchall()
    if not rows:
        return
    last, opaque, customer, received, publication, token, _, conversation, zone, _ = rows[-1]
    if not customer or publication != store.profile.version or crm.person(db, opaque) != customer:
        return
    if any(
        r[1:3] != (opaque, customer) or r[4:6] != (publication, token) or r[9] is not None
        for r in rows
    ):
        return
    if (
        _version(db, customer) != token
        or db.execute(
            "SELECT 1 FROM messages WHERE conversation_id=? AND direction='inbound' AND id>?",
            (conversation, last),
        ).fetchone()
    ):
        return
    now = received.astimezone(ZoneInfo(zone))
    current = crm_leads.active(db, customer)
    prior = _prior(db, opaque, rows[0][0], customer, current, free_crm=free_crm)
    body = "\n".join(r[6] for r in rows)
    return Batch(customer, opaque, now, body, current, prior)


def finish(db, inbound, outcome):
    db.execute(
        """UPDATE crm_turns SET result=?::jsonb WHERE inbound=? OR inbound IN
        (SELECT member_id FROM waha_message_batches WHERE leader_id=?)""",
        (canonical(outcome), inbound, inbound),
    )


def resolve(store, db, inbound, events, *, approved):
    if mode() != "apply" or not isinstance(events, list):
        return
    batch = current_batch(store, db, inbound)
    if not batch:
        return
    outcome = _resolve(
        db,
        batch.customer,
        list(offers(store.profile.edition)),
        batch.current,
        batch.body,
        events,
        batch.now,
        batch.prior,
        approved,
    )
    finish(db, inbound, outcome)
    return True
