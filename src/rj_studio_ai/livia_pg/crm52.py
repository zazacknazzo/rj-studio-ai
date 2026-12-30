"""Contextual CRM. Bind the author's deltas once under the original processing lock.

No language inference in the store. Event and GUIDE also load without PostgreSQL.
"""

import re
import unicodedata
from collections import defaultdict
from contextlib import contextmanager
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from time import perf_counter
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError

from .interpret import mode


class Event(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    kind: Literal[
        "interest",
        "query",
        "choose",
        "withdraw",
        "replace",
        "supersede",
        "defer",
        "objection",
        "callback",
        "refuse",
        "introduction",
        "preference",
        "temporary",
        "revoke",
        "decline",
        "field",
        "episode",
        "uncertain",
        "check_request",
        "handoff",
        "consultation",
        "use_decision",
    ]
    service: str | None
    subject: Literal["self", "other", "unknown"]
    quote: str
    when: str | None
    condition: str | None
    field: str | None
    value: str | None
    value_source: str | None = None


def _matches(code, facts):
    """Resolve references against eligible publication IDs only, never service names."""
    matches = []
    if not code:
        return matches
    for key, item in facts.items():
        if not key.startswith("service:") or not isinstance(item, dict):
            continue
        parent = key.removeprefix("service:")
        if (
            item.get("id") != parent
            or item.get("status", "active") != "active"
            or item.get("availability") not in {"available", "consult"}
        ):
            continue
        if code == parent:
            matches.append(parent)
        for variant in item.get("price", {}).get("variants", []):
            full = parent + ":" + variant["id"]
            if code in {variant["id"], full}:
                matches.append(full)
    return matches


def canonical_id(code, facts):
    """The same uniquely identified variant must have one ID across all tools."""
    matches = _matches(code, facts)
    return matches[0] if len(matches) == 1 else code


def canonicalize(events, facts):
    result = []
    for event in events:
        key = canonical_id(event.service, facts)
        if key == event.service and len(_matches(key, facts)) > 1:
            raise ValueError("ambiguous_service")
        result.append(event if key == event.service else event.model_copy(update={"service": key}))
    return result


_CARE_GUIDE = """
callback exige pedido atual da titular, serviço e when local AAAA-MM-DD. Em value
ponha hora preferida HH:MM ou null. Não garante envio ou hora. Se exigir garantia,
use condition. Não altere retorno de requires_staff. Retorno não é transferência.
{refusal} service=null para recusa geral, ainda que se falasse de um
serviço. Só limite ao ID se ela restringiu a recusa. Em dúvida use uncertain.
Em introduction preserve nome completo declarado pela titular, inclusive minúsculas.
value_source=customer para esta entrada, hN para apresentação anterior válida se
ainda faltar na ficha. Senão null. Nunca deduza de exemplos, terceiros ou citações.
Nome não autoriza agendar. Só memorize dados da titular, sem dados íntimos, sensíveis
ou hipóteses. preference exige preferência duradoura, temporary usa when como validade.
field identifica o tópico. Copie em value o trecho exato da cliente, sem mudar pessoa
ou negações. value_source indica a fala (customer ou hN). Orçamentos ficam no diálogo.
revoke exige field da memória a retirar. Desistir de uma remarcação não apaga dados.
decline recusa coleta. episode exige serviço realizado."""

LEGACY_GUIDE = """events só para mudanças atuais por pessoa e serviço (ID). Use null se não couber.
condition é impedimento. query consulta, interest ou choose é nova demanda.
Na troca use withdraw no descartado e replace no novo. Adiar não é desistir.
Teto do conjunto não é objection por item. Sugestão não é decisão.""" + _CARE_GUIDE.format(
    refusal="Sempre registre refuse se ela dispensa contato ou prefere retomar sozinha,"
    " mesmo\nsem callback anterior."
)

GUIDE = """events registra decisões atuais por pessoa e assunto. [] é normal.
Use null onde não couber. service é ID ou variante. condition é impedimento pendente.
quote_subject identifica de quem são os valores. groups calcula preços.
Só events registra a decisão comercial. Um orçamento pessoal pede query
para cada serviço de interesse próprio, mesmo sem nome. É o que abre a oportunidade.
Respeite terceiros e dúvidas reais de titularidade.
Conferir a agenda ou manter a reserva não cria interesse. Nova demanda, mesmo
de serviço já marcado, usa interest ou choose.
Na substituição explícita da demanda atual, supersede no ID anterior e
replace no novo ID. Isso substitui o orçamento, sem recusar contatos.
Uma troca explícita de itens do orçamento exige o par supersede e replace,
mesmo se a cliente também pediu uma conta. Acrescentar um serviço ao próprio
orçamento para avaliar o conjunto é uma consulta pessoal, mesmo em forma de
pergunta. Use query também para o adicional. Uma comparação genérica ou
simples diferença de preços usa só groups, sem abrir oportunidades.
Conferir valores de visita existente também não abre oportunidade.
Uma condição já resolvida não fica em condition. Se a cliente desiste
porque só queria um formato já descartado pelo salão, avalie a desistência
do conjunto em cada item solicitado. Não reemita desistências antigas.
withdraw encerra interesse quando a titular desiste do serviço, mesmo
sem repetir o nome dele. decline é exclusivo da recusa de coleta de dados.
defer registra decisão comercial adiada, service=null para o conjunto,
value=price se ela achou caro, null nos demais casos. Não gera retorno.
objection é somente objeção de preço de um item identificado.
Se vai pensar e procurar o salão depois, a iniciativa fica com ela.
Sem retorno pendente ou recusa expressa, esse adiamento é defer.""" + _CARE_GUIDE.format(
    refusal="Registre refuse se ela dispensa contato ou assume a iniciativa de um retorno pendente."
)

FIELD_GUIDE = """
Em care_context, field grava valor literal ou opção configurada por ID com fill=true.
Só por solicitação da titular, revoke com mesmo ID e value=null retira o uso do
campo, preservando o histórico. current_status=no_active_value indica campo vazio.
Consultar não autoriza alterar. O servidor grava junto com a resposta."""


@contextmanager
def agenda_write(db, inbound):
    """Advance the lead fence only across our own atomic visit mutation."""
    record = db.execute(
        "SELECT customer FROM crm_turns WHERE inbound=? AND result IS NULL", (inbound,)
    ).fetchone()
    if not record:
        yield
        return
    from . import crm_turn

    customer = record[0]
    before = crm_turn._version(db, customer)
    yield
    after = crm_turn._version(db, customer)
    if before != after:
        db.execute(
            """UPDATE crm_turns SET fingerprint=? WHERE customer=? AND fingerprint=?
            AND result IS NULL AND (inbound=? OR inbound IN (
            SELECT member_id FROM waha_message_batches WHERE leader_id=?))""",
            (after, customer, before, inbound, inbound),
        )


def _deadline(raw, now):
    """Validate a local calendar date. Missing or invalid deadlines never default to today."""
    try:
        day = date.fromisoformat(raw)
    except (ValueError, TypeError):
        return
    if day >= now.date() and day.isoformat() == raw:
        return raw


def _preferred(value):
    """Only a normalized local clock may be copied to the team or assistant."""
    if isinstance(value, str) and len(value) == 5:
        try:
            if time.fromisoformat(value).isoformat(timespec="minutes") == value:
                return value
        except ValueError:
            pass
    return None


def callback_plan(events, context, today):
    """Preview the entire write. Authorization and a durable receipt remain mandatory."""
    requests = [e for e in events if e.kind == "callback"]
    if not requests or not context.get("capabilities", {}).get("can_record_callback_request"):
        return None
    care = context.get("care_context", {})
    staff = {i["service"] for i in care.get("interests", []) if i.get("requires_staff")}
    restrictions = [e for e in events if e.kind in {"refuse", "uncertain", "withdraw"}]
    keys = {e.service for e in requests}
    if len(keys) != len(requests):
        return None
    if None in keys and (
        len(keys) != 1 or (set(care.get("blocked", [])) | set(care.get("hold", []))) - {"*"}
    ):
        return None
    result = []
    for e in requests:
        key = e.service
        if (
            e.subject != "self"
            or e.condition is not None
            or (e.value is not None and not _preferred(e.value))
            or (key is not None and (_matches(key, context) != [key] or key in staff))
        ):
            return None
        try:
            due = date.fromisoformat(e.when)
        except (ValueError, TypeError):
            return None
        if due < today or due.isoformat() != e.when:
            return None
        for restriction in restrictions:
            if restriction.subject == "other" and restriction.kind in {"withdraw", "refuse"}:
                continue
            other = restriction.service
            if (
                restriction.subject != "self"
                or key is None
                or other is None
                or other == key
                or other.partition(":")[0] == key
                or key.partition(":")[0] == other
            ):
                return None
        result.append(dict(service=key, due=e.when, preferred_time=e.value))
    return result


def _superseded_variants(current, grouped):
    """A singular choice refines an open family. Only a replacement changes a sibling."""
    choices = defaultdict(set)
    for key, changes in grouped.items():
        family, _, variant = key.partition(":")
        if variant and any(
            e.kind in {"choose", "replace"} and e.condition is None for e in changes
        ):
            choices[family].add(key)
    superseded = set()
    for family, selected in choices.items():
        if len(selected) != 1 or family in grouped:
            continue
        (new,) = selected
        parent = current.get(family)
        if parent and parent.get("automatic") and parent["stage"] in {"interest", "quoted"}:
            superseded.add(family)
        if not any(e.kind == "replace" and e.condition is None for e in grouped[new]):
            continue
        previous = [
            key for key in current if key.partition(":")[0] == family and key not in {new, family}
        ]
        # Never guess which of multiple past alternatives has been replaced.
        if (
            len(previous) == 1
            and previous[0] not in grouped
            and current[previous[0]].get("automatic")
        ):
            superseded.add(previous[0])
    return superseded


def _withdrawn(prior):
    if "withdrawn" in prior:
        return set(prior["withdrawn"])
    # Older turns record the decision and the restriction separately. A
    # refusal of contact on its own never means the service was discarded.
    return set(prior.get("blocked", ())) & {
        event["service"] for event in prior.get("events", ()) if event.get("kind") == "withdraw"
    }


def _commercial_events(db, batch, row, events):
    """Separate readbacks and receipts from new demand on the owner's card."""
    job = (row.get("reading") or {}).get("agenda") or {}
    proof = (row.get("evidence") or {}).get("agenda_proof") or {}
    prior = getattr(batch, "prior", {})
    if proof.get("completed") == "book" and proof.get("saved") and job.get("subject") == "self":
        # A repeated, already effective replacement is not a second sale or
        # withdrawal. Never discard a decision over an active sibling or return.
        closed = _withdrawn(prior).intersection(prior.get("blocked", ()))
        active = {key.partition(":")[0] for key in getattr(batch, "current", {})}
        repeated = {
            e.service
            for e in events
            if e.kind == "withdraw"
            and e.subject == "self"
            and e.condition is None
            and e.service in closed
            and e.service.partition(":")[0] not in active
        }
        selected = {
            e.service
            for e in events
            if e.kind == "choose"
            and e.subject == "self"
            and e.condition is None
            and e.service in job.get("services", ())
        }
        if (
            repeated
            and selected
            and all(
                e.kind in {"withdraw", "replace", "choose", "introduction"}
                and (e.kind != "withdraw" or e.service in repeated)
                and e.subject == "self"
                and e.condition is None
                for e in events
            )
        ):
            events = [
                e
                for e in events
                if not (
                    (e.kind == "withdraw" and e.service in repeated)
                    or (e.kind == "replace" and e.service in selected)
                )
            ]
    quoted = {
        item["service"]
        for group in row.get("quote") or ()
        if row.get("quoted_for") == "self"
        for item in group["items"]
    }
    replacement = any(
        e.kind == "withdraw" and e.subject == "self" and e.service and e.condition is None
        for e in events
    )
    if job.get("op") == "list" and proof.get("kind") == "list":
        # A readback can name any past or cancelled service. Keep explicit
        # independent demand and any price actually communicated for the owner.
        events = [
            e
            for e in events
            if e.subject != "self"
            or e.kind not in {"query", "replace"}
            or e.service in quoted
            or (e.kind == "replace" and replacement)
        ]
    removed = proof.get("removed_stage")
    if removed and proof.get("completed") == "cancel" and proof.get("saved"):
        events = [
            e
            for e in events
            if not (e.subject == "self" and e.kind == "query" and e.service == removed["id"])
        ]
    search = job.get("op") == "slots" and job.get("subject") == "self"
    target = job.get("visit") if search else None
    fresh = set(job.get("services", [])) if search and not target else set()
    # A factual question after a withdrawal, or an unrelated substitution on
    # a receipt, is not a new request. Keep the restriction on contact even
    # when the customer later requests a price, a slot or an independent visit.
    restricted = _withdrawn(prior) - fresh - quoted
    if restricted:
        events = [
            e
            for e in events
            if e.subject != "self"
            or e.service not in restricted
            or e.kind not in {"query", "replace"}
            or (e.kind == "replace" and replacement)
        ]
    # Repeating the selection of an already active service does not create
    # another opportunity when the only operation is a readback.
    readback = (not job and proof.get("kind") == "conversation") or (
        job.get("op") == "list" and proof.get("kind") == "list"
    )
    if not target and not any(
        e.subject == "self" and (e.kind == "query" or (readback and e.kind == "choose"))
        for e in events
    ):
        return events
    from .agenda52 import _ref

    # A general search can also offer a transfer. Only the author's query about
    # an already booked service is an inquiry. Preserve the ordinary slot-search
    # default for application-added events, and all explicit new demand.
    cancelled = (
        prior.get("cancelled_visit")
        if fresh and not any(job.get(k) for k in ("start", "earliest", "latest", "departure"))
        else None
    )
    transferable = {
        ref
        for option in proof.get("options", ())
        if option.get("action") == "book"
        and option.get("subject") == "self"
        and option["id"] in row.get("shown", ())
        for ref in option.get("move_visits", ())
    }
    reserved, moving = set(), set()
    for (visit,) in db.execute(
        """SELECT body FROM agenda_records WHERE kind='visits' AND body->>'customer'=?
        AND coalesce(body->>'sender',body->>'customer')=body->>'customer'
        AND (body->>'status' IN ('booked','pending','confirmed')
        OR (body->>'status'='cancelled' AND id=? AND body->>'day'=?))
        AND (body->>'day',(body->>'start')::int) > (?,?)""",
        (
            batch.customer,
            cancelled,
            job.get("day"),
            batch.now.date().isoformat(),
            batch.now.hour * 60 + batch.now.minute,
        ),
    ):
        linked = {item["service"] for item in visit["items"]}
        linked.update(key.partition(":")[0] for key in tuple(linked))
        if visit.get("status") == "cancelled":
            # A check on the cancelled date alone does not reopen the sale.
            # Only the immediately preceding receipt for this owner qualifies.
            reserved.update(linked - quoted)
            fresh.difference_update(linked - quoted)
            continue
        reserved.update(linked)
        # A stage already in this exact time slot can be the anchor of
        # an add-on query. An explicit new interest remains independent.
        if fresh and job.get("day") == visit.get("day") and job.get("start"):
            for item in visit["items"]:
                start = item.get("start")
                if start is not None and job["start"] == f"{start // 60:02d}:{start % 60:02d}":
                    fresh.discard(item["service"])
                    fresh.discard(item["service"].partition(":")[0])
        if target and _ref(visit) == target:
            moving.update(linked)
        elif fresh and transferable and _ref(visit) in transferable:
            fresh.difference_update(linked.difference(row.get("slot_queries", ())))
    inquiries = reserved - fresh
    return [
        e
        for e in events
        if e.subject != "self"
        or not (
            ((e.kind == "query" or (readback and e.kind == "choose")) and e.service in inquiries)
            or (e.kind in {"interest", "choose", "replace"} and e.service in moving)
        )
    ]


def _repeated_identity(db, batch, row, vote, event):
    """A denied plan cannot write a name. Check that the prior one is unchanged."""
    if not (
        event.subject == "self"
        and event.quote == batch.body
        and event.service is event.field is event.condition is event.when is None
        and valid_name(event.value)
        and row.get("identity_on_file") is True
        and row.get("identity_source") == "history"
        and vote.get("identity_confirmed") is True
        and event.value_source in (row.get("history") or ())
        and {event.value_source, "identity_reference"}.intersection(vote["references"])
    ):
        return False
    current = _existing_name(db, batch)
    return bool(current and current[0] and name_key(current[0]) == name_key(event.value))


def _search_event(e, batch, services, job, *, calendar=False):
    if e.subject != "self" or e.quote != batch.body:
        return False
    if e.kind == "introduction":
        return e.condition is None and e.value_source == "customer" and e.service is None
    if e.service not in services:
        return False
    if e.kind == "query":
        return e.condition is None
    if e.kind not in {"choose", "interest"}:
        return False
    if not job:
        return (e.condition is None and e.kind == "interest") or (
            calendar and e.kind == "choose" and bool(e.when and e.condition)
        )
    return job.get("op") == "slots" and e.service in job.get("services", ())


def _denied_move(batch, row, events, vote, services, job):
    """The previous displayed option binds a condition, never a contact permission."""
    if events and job and row.get("move_query") and row.get("action_allowed") == "only_consult":
        return all(
            e.kind == "query"
            and e.service in job["services"]
            and _search_event(e, batch, services, job)
            for e in events
        )
    key = row.get("prior_move_service")
    if key not in services or vote.get("decisions") or len(events) != len(row["events"]):
        return False
    if job is not None:
        return (
            job.get("op") == "reschedule"
            and row.get("action_allowed") == "only_consult"
            and not events
        )
    return (
        len(events) == 2
        and {e.kind for e in events} == {"query", "choose"}
        and all(
            e.subject == "self"
            and e.service == key
            and e.quote == batch.body
            and e.field is None
            and e.value is None
            and e.value_source is None
            for e in events
        )
        and "prices" in vote["references"]
        and any(
            c.get("category") == "price" and "prices" in c.get("references", ())
            for c in vote.get("claims") or ()
        )
    )


def _repeated_whole_cancel(db, batch, events, vote, services):
    """A rejected withdrawal matches a completed cancellation, with no active lead."""
    visit = batch.prior.get("cancelled_visit")
    if not visit or batch.current or len(events) != 1:
        return False
    index, event = events[0]
    # The decision refers to the original position, before an unchanged name
    # was set aside. Neither verdict authorizes a commercial withdrawal.
    expected = f"e{index}"
    if vote["decisions"] not in ({expected: "unsupported"}, {expected: "selection_only"}):
        return False
    return (
        event.kind == "withdraw"
        and event.subject == "self"
        and event.condition is None
        and event.quote == batch.body
        and event.field is None
        and event.value is None
        and event.value_source is None
        and event.service in services
        and bool(event.when)
        # The stored receipt is the proof, even if the verdict listed no claims.
        and db.execute(
            """SELECT 1 FROM agenda_records WHERE kind='visits' AND id=?
            AND body->>'customer'=?
            AND coalesce(body->>'sender',body->>'customer')=body->>'customer'
            AND body->>'status'='cancelled' AND body->>'day'=?
            AND jsonb_array_length(body->'items')=1 AND body->'items'->0->>'service'=?""",
            (visit, batch.customer, event.when, event.service),
        ).fetchone()
        is not None
    )


def _status_proposal(job, proof):
    """A status check only proposed an operation requiring a later acceptance."""
    return (
        job
        and job.get("subject") == "self"
        and job.get("op") == "check_confirm"
        and job.get("visit")
        and not job.get("consent")
        and proof.get("kind") == "check"
        and proof.get("requires_acceptance") is True
        and len(proof.get("options", ())) == 1
        and proof["options"][0].get("visit") == job["visit"]
        and proof["options"][0].get("action") == "confirm"
    )


def _operational_claims(vote, refs):
    categories = {
        "continuity",
        "operation",
        "visit_status",
        "search_result",
        "appointment_slot",
        "no_booking",
    }
    if vote.get("authorized") is False:
        categories.add("price")
    return all(
        (
            c.get("category") in categories
            or (
                c.get("category") == "fact"
                and "clock" in refs
                and set(c.get("references", ())) == {"clock", "customer"}
            )
        )
        and (c.get("category") != "operation" or c.get("references") == ["agenda"])
        for c in vote.get("claims") or ()
    )


def _search_only_veto(db, batch, row, events, vote, proof, services):
    """An operational disagreement about a search grants no contact decision."""
    reading = row.get("reading") or {}
    job = reading.get("agenda")
    if not (
        row["status"] == "approved"
        and row.get("effects_denied") is True
        and row.get("plan_veto")
        and row.get("can_answer_without_action") is True
        and (row.get("reply_review") or {}).get("approved") is True
        and vote.get("approved") is False
        and vote.get("contact") is True
        and vote.get("suspend") is False
        and "customer" in (vote.get("references") or ())
        and vote.get("identity_confirmed") is not False
        and row.get("identity_echo_verified") is not False
        and vote.get("refusals_respected") is not False
        and vote.get("removals_confirmed") is not False
        and not (proof.get("saved") or proof.get("completed"))
        and reading.get("events") == row["events"]
        and len(events) == len(row["events"])
        and not any(
            row.get(k)
            for k in (
                "field_updates",
                "callback_plan",
                "cancel_return_review",
                "handoff",
            )
        )
    ):
        return False
    refs = set(vote["references"])
    # With no proposed effect or open interest, a disagreement limited to the
    # current message cannot decide outreach. No identity or visit is inferred.
    if not {"agenda", "clock", "result"}.intersection(refs):
        return (
            refs == {"customer"}
            and row.get("identity_on_file") is True
            and vote.get("authorized") is True
            and not (vote.get("claims") or vote.get("decisions") or job or events or batch.current)
            and proof.get("kind") == "conversation"
            and _no_pending_contact(db, batch)
        )
    indexed = list(enumerate(events))
    names = [e for e in events if e.kind == "introduction"]
    if len(names) > 1:
        return False
    if names and names[0].value_source != "customer":
        if not _repeated_identity(db, batch, row, vote, names[0]):
            return False
        indexed = [(i, e) for i, e in indexed if e is not names[0]]
        events = [e for _, e in indexed]
    if vote.get("decisions"):
        if (
            job is not None
            or proof.get("kind") != "conversation"
            or "agenda" not in refs
            or not (vote.get("authorized") is True or (names and vote.get("authorized") is False))
            or not _repeated_whole_cancel(db, batch, indexed, vote, services)
        ):
            return False
    elif vote.get("authorized") is False:
        if "agenda" not in refs or not (
            (not events and _status_proposal(job, proof))
            or (
                proof.get("kind") == "conversation"
                and _denied_move(batch, row, events, vote, services, job)
            )
        ):
            return False
    elif vote.get("authorized") is not True or not (
        (
            (job is None and proof.get("kind") == "conversation")
            or (
                job
                and job.get("subject") == "self"
                and (job.get("op"), proof.get("kind")) in {("slots", "options"), ("list", "list")}
            )
        )
        and all(_search_event(e, batch, services, job, calendar="clock" in refs) for e in events)
    ):
        return False
    return _operational_claims(vote, refs) and _no_pending_contact(db, batch)


def _no_pending_contact(db, batch):
    return _no_returns(db, batch.customer, batch.current, batch.prior)


def _no_returns(db, customer, current, prior):
    # A pending or scheduled return still goes through the protective hold.
    if any(prior.get(k) for k in ("pending", "generic", "callback_record")) or any(
        item.get("stage") not in {"interest", "quoted"} or item.get("action") or item.get("due")
        for item in current.values()
    ):
        return False
    return not db.execute(
        """SELECT 1 FROM care_tasks WHERE body->>'customer'=?
        AND body->>'kind' IN ('return','review') AND body->>'status'='open' LIMIT 1""",
        (customer,),
    ).fetchone()


def interrupted_command(db, inbound, customer, current, prior):
    """Only a superseded scheduling command with no callback can be neutral."""
    if not _no_returns(db, customer, current, prior):
        return False
    previous = db.execute(
        """SELECT p.details::jsonb FROM private_turns p JOIN crm_turns t USING (inbound)
        WHERE p.inbound=? AND t.customer=? AND t.result IS NULL AND p.version=t.publication
        AND NOT EXISTS (
            SELECT 1 FROM crm_turns a WHERE a.conversation=t.conversation AND a.inbound<t.inbound
            AND (a.customer<>t.customer OR a.result IS NULL)
            AND a.inbound=(SELECT max(b.inbound) FROM crm_turns b
                              WHERE b.conversation=t.conversation AND b.inbound<t.inbound)
        )""",
        (inbound, customer),
    ).fetchone()
    if not previous:
        return False
    row = previous[0]
    reading = row.get("reading") or {}
    job = reading.get("agenda") or {}
    vote = row.get("reaudit") or row.get("audit")
    return (
        row.get("free_crm") is True
        and row.get("status") == "superseded"
        and job.get("op") in {"book", "cancel", "confirm", "reschedule"}
        and job.get("subject") == "self"
        and not (row.get("final") or row.get("callback_plan") or row.get("handoff"))
        and (vote is None or (vote.get("contact") is True and vote.get("suspend") is False))
        and isinstance(reading.get("events"), list)
        and reading["events"] == row.get("events")
        and all(
            e.get("subject") == "self" and e.get("kind") in {"choose", "introduction", "query"}
            for e in reading["events"]
        )
    )


def _no_contact_decision(db, batch, row, events, vote):
    """A free-protocol veto cannot create contact authority or invent a return to hold."""
    return (
        row.get("free_crm") is True
        and (
            row.get("status") in {"review", "approved"}
            or (
                row.get("status") == "technical"
                and row.get("failure") == "provider_rate_limit"
                and not row.get("final")
                and (job := (row.get("reading") or {}).get("agenda") or {}).get("op")
                in {"slots", "list"}
                and job.get("subject") == "self"
                and all(vote.get(k) is True for k in ("approved", "coherent", "authorized"))
                and "customer" in (vote.get("references") or ())
                and all(e.kind == "query" for e in events)
            )
        )
        and vote.get("contact") is True
        and vote.get("suspend") is False
        and (
            "customer" in (vote.get("references") or ())
            or (
                not events
                and not (row.get("reading") or {}).get("agenda")
                # With no event, task or pending contact, a disagreement
                # about a historical fact does not constitute an opt-out.
                and all(vote.get(k) is True for k in ("approved", "authorized"))
            )
        )
        and not any(
            row.get(k)
            for k in ("callback_plan", "handoff", "cancel_return_review", "field_updates")
        )
        and (row.get("reading") or {}).get("events") == row["events"]
        and len(events) == len(row["events"])
        and all(
            e.subject == "self"
            and e.quote == batch.body
            and e.kind
            in {
                "query",
                "interest",
                "choose",
                "introduction",
                "replace",
                "supersede",
                "objection",
                "defer",
                "withdraw",
            }
            for e in events
        )
        and _no_pending_contact(db, batch)
    )


def _move_condition_only(db, batch, row, events, proof, services):
    """Only a dated condition on the actual displayed move, never a callback."""
    if len(events) != 1 or proof.get("kind") != "conversation":
        return False
    event = events[0]
    return (
        event.kind == "uncertain"
        and event.subject == "self"
        and event.service in services
        and event.quote == batch.body
        and event.field is None
        and event.value is None
        and bool(event.condition and event.when)
        and row.get("move_condition") == [event.service, event.when]
        and (row.get("reply_review") or {}).get("approved") is True
        and not (row.get("callback_plan") or row.get("cancel_return_review"))
        and _no_pending_contact(db, batch)
    )


def _protective_withdrawal(row, batch, events, vote, services):
    """A held reply may not defeat a separately verified stop and withdrawal."""
    if (
        row["status"] != "review"
        or row.get("effects_denied")
        or row.get("plan_veto")
        or (row.get("reading") or {}).get("agenda")
        or row.get("field_updates")
        or (row.get("reply_review") or {}).get("approved") is not False
        or ((row.get("evidence") or {}).get("agenda_proof") or {}).get("kind") != "conversation"
        or not all(vote.get(k) is True for k in ("approved", "authorized", "coherent", "contact"))
        or vote.get("suspend") is not False
        or (row.get("reading") or {}).get("events") != row["events"]
        or len(events) != len(row["events"])
    ):
        return False
    # No projection, reordering, third party or mixed action. Require the
    # independent vote for every original index and a general refusal.
    expected = {}
    for index, event in enumerate(events):
        if event.subject != "self" or event.condition is not None or event.quote != batch.body:
            return False
        if event.kind == "withdraw" and event.service in services:
            expected[f"e{index}"] = "end_interest"
        elif event.kind == "refuse" and event.service is None:
            expected[f"e{index}"] = "customer_decision"
        elif event.kind != "introduction":
            return False
    return (
        set(expected.values()) == {"end_interest", "customer_decision"}
        and vote.get("decisions") == expected
    )


def _changed_request(current, grouped, services):
    """A revised request supersedes only explicitly named, automatic, uncommitted items."""
    replacements = {
        key
        for key, changes in grouped.items()
        if key in services and any(e.kind == "replace" and e.condition is None for e in changes)
    }
    if not replacements:
        return set()
    return {
        key
        for key, changes in grouped.items()
        if key in current
        and key in services
        and key not in replacements
        and current[key].get("automatic")
        and current[key]["stage"] in {"interest", "quoted"}
        and not (current[key].get("action") or current[key].get("due"))
        and all(e.kind == "supersede" and e.condition is None for e in changes)
    }


def _offered_group(batch, row, events, proof, after):
    """Remember only automatic opportunities born together in one displayed offer."""
    prior = batch.prior.get("offered_group") or {}
    job = (row.get("reading") or {}).get("agenda") or {}
    if (
        not job
        and not row.get("quote")
        and proof.get("kind") == "conversation"
        and all(e.kind == "introduction" and e.subject == "self" for e in events)
    ):
        return prior
    if (
        job.get("op") != "slots"
        or job.get("subject") != "self"
        or job.get("visit")
        or proof.get("kind") != "options"
    ):
        return
    keys = set(job.get("services") or ())
    if not keys or any(
        e.subject != "self"
        or e.condition is not None
        or (
            e.kind != "introduction"
            and (e.kind not in {"query", "interest", "choose"} or e.service not in keys)
        )
        for e in events
    ):
        return
    offers = [
        opt["id"]
        for opt in proof.get("options", ())
        if opt.get("id") in (row.get("shown") or ())
        and opt.get("action") == "book"
        and opt.get("subject") == "self"
        and opt.get("day") == job.get("day")
        and [s.get("id") for s in opt.get("stages", ())] == job["services"]
    ]
    if not offers or not job.get("day"):
        return
    if len(keys) > 1 and keys.isdisjoint(batch.current) and keys <= after.keys():
        return dict(day=job["day"], leads={k: after[k]["id"] for k in keys})
    # Rechecking a deadline can issue a fresh offer for the same visit.
    # Carry the original group, never a stale selection or an unrelated lead.
    ids = prior.get("leads") or {}
    if prior.get("day") != job["day"] or not keys <= ids.keys():
        return
    if any(
        current.get(key, {}).get("id") != uid
        for current in (batch.current, after)
        for key, uid in ids.items()
    ):
        return
    if keys == ids.keys():
        return dict(day=job["day"], leads=ids)
    # Closing still requires two independent decisions and this exact offer.
    if not prior.get("selection") or sorted(keys) == prior["selection"]:
        return dict(prior, offers=offers, selection=sorted(keys))


def _replaced_at_booking(db, batch, row, events, proof, booked):
    """A separate, agreed CRM decision can archive an unchosen part of this offer."""
    excluded = row.get("commercial_subset")
    if (
        not isinstance(excluded, list)
        or not excluded
        or not all(isinstance(k, str) for k in excluded)
    ):
        return set()
    group = batch.prior.get("offered_group") or {}
    ids = group.get("leads", {})
    job = (row.get("reading") or {}).get("agenda") or {}
    omitted = set(excluded)
    if not (
        row.get("free_crm") is True
        and job.get("op") == proof.get("completed") == "book"
        and job.get("subject") == "self"
        and proof.get("kind") == "receipt"
        and (proof.get("saved") or {}).get("id")
        and proof["saved"].get("version") == 1
        and proof.get("offer") == job.get("offer") in group.get("offers", ())
        and (proof.get("slot") or {}).get("day") == group.get("day")
        and booked
        and sorted(booked) == group.get("selection")
        and booked == set(job.get("services") or ())
        and omitted == ids.keys() - booked
        and all(
            e.subject == "self"
            and e.condition is None
            and (
                e.kind == "introduction"
                or (e.kind in {"choose", "query", "interest"} and e.service in booked)
            )
            for e in events
        )
        and not (set(batch.prior.get("blocked", ())) | set(batch.prior.get("hold", ())))
        & (omitted | {"*"})
        and _no_pending_contact(db, batch)
    ):
        return set()
    # The Agenda has already linked its part. Prove the exact original IDs on
    # both sides. Never consume a later inquiry, a manual edit or a callback.
    linked = {
        item["service"]: item
        for (item,) in db.execute(
            "SELECT body FROM crm_leads WHERE customer=? AND body->>'visit'=?",
            (batch.customer, proof["saved"]["id"]),
        )
    }
    for key, uid in ids.items():
        item = (linked if key in booked else batch.current).get(key, {})
        if not (
            item.get("id") == uid
            and item.get("automatic") is True
            and item.get("stage") == "interest"
            and item.get("version") == 1 + (key in booked)
            and not (item.get("action") or item.get("due") or item.get("objection"))
        ):
            return set()
    return omitted


def _commercial(
    db,
    batch,
    services,
    events,
    *,
    approved,
    contact,
    booked,
    replaced_at_booking=(),
    review_returns=(),
    protective_withdrawal=False,
):
    from . import crm_leads

    current, customer, now = batch.current, batch.customer, batch.now
    prior = batch.prior
    hold = set(prior.get("hold", []))
    blocked = set(prior.get("blocked", []))
    withdrawn = _withdrawn(prior) - booked
    generic = prior.get("generic")
    grouped = defaultdict(list)
    trace = []
    scopes = set(current) | {"*"}
    stamp = int(now.timestamp() * 1000)
    for e in events:
        # Only the owner's decision may close her lead or suspend her callback.
        # A veto or uncertain ownership still keeps contact on hold.
        if approved and contact and e.subject == "other" and e.kind in {"withdraw", "refuse"}:
            continue
        key = e.service if e.service is not None else "*"
        if key in services:
            scopes.add(key)
        if e.subject != "self" or (e.service is not None and key not in services):
            # An unavailable service cannot close another opportunity. Keep
            # the safety hold whenever there is an actual return to protect.
            if (
                approved
                and contact
                and e.subject == "self"
                and e.kind == "withdraw"
                and e.condition is None
                and e.service
                and e.service not in current
                and not generic
                and not any(item["stage"] == "requested" for item in current.values())
                and not any(change.kind == "callback" for change in events)
            ):
                continue
            if e.kind in ("callback", "refuse", "uncertain") or (
                e.kind == "withdraw" and e.subject != "other"
            ):
                contact = False
            continue
        grouped[key].append(e)
        change = dict(
            kind=e.kind, service=key, offset=batch.body.index(e.quote), length=len(e.quote)
        )
        if e.kind == "defer" and e.value == "price":
            change["reason"] = "price"
        trace.append(change)
    if not contact:
        hold.update(scopes)
    # A refusal takes immediate precedence. Restoring authority requires a new,
    # audited current request for that exact scope. Nothing here sends messages.
    if any(e.kind == "refuse" for e in grouped["*"]):
        blocked.update(scopes)
        generic = None
        contact = False
    if any(e.kind == "uncertain" for e in grouped["*"]):
        hold.update(scopes)
        contact = False
    requests = [e for e in grouped["*"] if e.kind == "callback"]
    if requests:
        if (
            contact
            and len(requests) == 1
            and requests[0].condition is None
            and (requests[0].value is None or _preferred(requests[0].value))
            and (due := _deadline(requests[0].when, now))
        ):
            generic = dict(at=stamp, due=due)
            if requests[0].value:
                generic["preferred_time"] = requests[0].value
            hold.discard("*")
            blocked.discard("*")
        else:
            hold.add("*")
    # A service scope includes its published variants. A refusal of one
    # variant overlaps an unspecific callback for the family, but never
    # retires that family or any sibling. Grants always stay on their own ID.
    restrictions = {"refuse", "withdraw", "uncertain"}
    partial = {
        key.partition(":")[0]
        for key, changes in grouped.items()
        if ":" in key and any(e.kind in restrictions for e in changes)
    }
    superseded = _superseded_variants(current, grouped) if approved else set()
    if approved:
        superseded.update(_changed_request(current, grouped, services))
        superseded.update(replaced_at_booking)
        # A postponement cannot grant a callback or attribute a basket price
        # objection to every service. Protect any real outstanding callback.
        for key, changes in grouped.items():
            if any(e.kind == "defer" for e in changes):
                if generic:
                    hold.add("*")
                hold.update(
                    service
                    for service, lead in current.items()
                    if lead["stage"] == "requested"
                    and key in {"*", service, service.partition(":")[0]}
                )
    for key in dict.fromkeys([*grouped, *current]):
        if key == "*":
            continue
        old = current.get(key)
        if key in superseded:
            crm_leads.put(
                db,
                dict(
                    old,
                    superseded=True,
                    stage="lost",
                    version=old["version"] + 1,
                    at=now.isoformat(),
                    action="",
                    due=None,
                ),
            )
            continue
        changes = grouped[key]
        if ":" in key:
            family = grouped.get(key.partition(":")[0], ())
            changes = [*changes, *(e for e in family if e.kind in restrictions)]
        kinds = {e.kind for e in changes if e.condition is None}
        # A factual question is compatible with giving up the service.
        # A simultaneous order or callback is still a conflict.
        positive = ("query" in kinds and "withdraw" not in kinds) or bool(
            kinds
            & {
                "interest",
                "choose",
                "replace",
                "check_request",
                "consultation",
                "use_decision",
            }
        )
        if ("*" in blocked and not old) or any(e.kind == "refuse" for e in changes):
            blocked.add(key)
        if "withdraw" in kinds and (approved or protective_withdrawal):
            if positive or "callback" in kinds or "uncertain" in kinds:
                hold.add(key)
                continue
            blocked.add(key)
            withdrawn.add(key)
            if old and old.get("automatic"):
                crm_leads.retire(db, old, now)
            continue
        requests = [e for e in changes if e.kind == "callback"]
        due = None
        if key in partial or any(e.kind == "uncertain" for e in changes):
            hold.add(key)
        elif requests:
            if (
                contact
                and len(requests) == 1
                and "callback" in kinds
                and (requests[0].value is None or _preferred(requests[0].value))
                and all(e.kind != "refuse" for e in changes)
                and (due := _deadline(requests[0].when, now))
            ):
                hold.discard(key)
                blocked.discard(key)
            else:
                hold.add(key)
        if old and not old.get("automatic"):
            continue
        if old and key in blocked and old["stage"] == "requested":
            crm_leads.remove_callback(db, old, now)
            continue
        if not approved or key not in services or key in booked:
            continue
        objection = "objection" in kinds
        if not (due or objection or (not old and positive)):
            continue
        withdrawn.discard(key)
        item = dict(old) if old else crm_leads.new_interest(customer, services[key])
        if objection:
            item["objection"] = "Preço acima do esperado"
        if due:
            item.update(
                actionVersion=item["version"] + 1,
                callbackAt=stamp,
                stage="requested",
                action="Retornar sobre " + item["name"],
                callbackPreferredTime=requests[0].value,
                due=due,
            )
        crm_leads.put(db, dict(item, version=item["version"] + 1, at=now.isoformat()))
    # A separate request to call back may have been made after the booking.
    # Keep its lead intact and suspend outreach until the ambiguity is resolved.
    for key in review_returns:
        if key not in blocked and current.get(key, {}).get("stage") == "requested":
            hold.add(key)
    return dict(
        hold=sorted(hold),
        blocked=sorted(blocked),
        generic=generic,
        events=trace,
        withdrawn=sorted(withdrawn),
    )


def valid_name(value):
    from .crm_values import _plain
    from .memory_extract import SENSITIVE

    return bool(
        value
        and len(value.split()) >= 2
        and len(value) <= 80
        and value.isprintable()
        and not SENSITIVE.search(_plain(value))
    )


def name_key(value):
    """Ignore case and horizontal spacing, retaining accents and message boundaries."""
    return re.sub(r"[ \t]+", " ", unicodedata.normalize("NFC", value).casefold()).strip()


def contains_name(text, value):
    """Check only the name already selected by the author, never find a name."""
    if not valid_name(value):
        return False
    token = re.escape(name_key(value))
    return bool(re.search(r"(?<![\w'’‐‑-])" + token + r"(?![\w'’‐‑-])", name_key(text)))


def current_declaration(stamp):
    """The CRM 24-hour window starts when the person actually spoke."""
    now = datetime.now(UTC)
    return stamp is not None and now - timedelta(hours=24) < stamp <= now


def named(event, reference=None):
    if event.kind != "introduction" or event.subject != "self" or event.condition is not None:
        return False
    if event.value_source in {None, "customer"}:
        return contains_name(event.quote, event.value)
    return bool(
        reference
        and valid_name(event.value)
        and reference["source"] == event.value_source
        and reference["name"] == event.value
        and current_declaration(datetime.fromisoformat(reference["declared_at"]))
    )


def _existing_name(db, batch):
    return db.execute(
        """SELECT name,declared_at,true FROM crm_contacts WHERE id=? AND conversation=?
        UNION ALL SELECT body->>'name',NULL,false FROM agenda_records
        WHERE kind='customers' AND id=? AND body->>'conversation'=?""",
        (batch.customer, batch.opaque, batch.customer, batch.opaque),
    ).fetchone()


def _name(db, batch, events, reference=None):
    """A signed primary contact can be labelled, never re-linked by utterance."""
    names = set()
    for e in events:
        if e.kind != "introduction" or e.subject != "self" or e.condition is not None:
            continue
        if not valid_name(e.value):
            continue  # Partial self-introductions cannot label a contact.
        if not named(e, reference):
            return False
        names.add(e.value.strip())
    if not names:
        return True
    current = _existing_name(db, batch)
    if current is None:
        return False
    if len(names) > 1 or (current[0] and name_key(current[0]) != name_key(next(iter(names)))):
        from . import crm

        profile = crm._profile(db, batch.customer)
        profile.update(identityReview=True, version=profile.get("version", 0) + 1)
        crm._put_profile(db, batch.customer, profile)
        db.execute("UPDATE agenda_control SET revision=revision+1")
        return False
    # A verified repeat can make an expired provisional identity usable again.
    # Keep the spelling and the date of the newest actual utterance. Citing
    # history never moves the clock to the time of the current request.
    declared = datetime.fromisoformat(reference["declared_at"]) if reference else batch.now
    if current[0]:
        _, previous, provisional = current
        if not provisional or (previous and previous >= declared):
            return True
    saved = db.execute(
        """UPDATE crm_contacts SET name=?,declared_at=?,version=version+1
        WHERE id=? AND conversation=? AND name=? AND (declared_at IS NULL OR declared_at<?)
        RETURNING id""",
        (current[0] or names.pop(), declared, batch.customer, batch.opaque, current[0], declared),
    ).fetchone()
    return bool(saved and saved[0] == batch.customer)


def _fact(db, batch, event, definitions, services, *, sourced=False):
    from .crm_values import _plain, checked, supports
    from .memory_extract import SENSITIVE

    key = event.field
    value = event.value
    if event.subject != "self" or event.condition is not None:
        return
    if not value or not value.strip() or len(value) > 240 or SENSITIVE.search(_plain(value)):
        return
    if event.kind == "field":
        f = definitions.get(key)
        if (
            not f
            or not f["fill"]
            or f["visibility"] != "care"
            or (f["services"] and not services.intersection(f["services"]))
            or SENSITIVE.search(_plain(f["name"] + " " + f["purpose"]))
        ):
            return
        # Enumerated choices must be configured options. All other personal
        # data comes directly from the authenticated statement.
        if not sourced and (
            event.value_source not in {None, "customer"} or not supports(f, value, event.quote)
        ):
            return
        try:
            value = checked(f, value)
        except HTTPException:
            return
        return key, dict(
            title=f["name"],
            value=value,
            kind="field",
            days=f["days"],
            field_version=f["version"],
            allowed=f["use"],
        )
    if not sourced and (event.value_source not in {None, "customer"} or value not in event.quote):
        return
    if event.kind == "episode":
        matches = db.execute(
            """SELECT body->>'id' FROM agenda_records WHERE kind='visits'
            AND body->>'customer'=? AND coalesce(body->>'sender',body->>'customer')=?
            AND body->>'status'='done' AND (body->>'day')::date BETWEEN ?::date-730 AND ?::date
            AND EXISTS(SELECT 1 FROM jsonb_array_elements(body->'items') s
                       WHERE s->>'service'=?) LIMIT 2""",
            (batch.customer, batch.customer, batch.now.date(), batch.now.date(), event.service),
        ).fetchall()
        if len(matches) == 1:
            visit = matches[0][0]
            return "episode:" + visit, dict(
                title="Visita anterior", value=value, kind="episode", days=730, visit=visit
            )
        return
    if not key or not key.strip() or len(key) > 80 or SENSITIVE.search(_plain(key)):
        return
    if event.kind == "preference":
        return "preference:" + key.removeprefix("preference:"), dict(
            title="Preferência", value=value, kind="preference", days=365
        )
    if event.kind == "temporary":
        days = 7
        if event.when is not None:
            if not _deadline(event.when, batch.now):
                return
            # Respect the end of the named local day and the seven-day privacy cap.
            span = (date.fromisoformat(event.when) - batch.now.date()).days
            fraction = (batch.now.hour * 60 + batch.now.minute) / 1440
            days = min(7, span + 1 - fraction)
        return "temporary:" + key.removeprefix("temporary:"), dict(
            title="Condição temporária", value=value, kind="temporary", days=days
        )


def bind_move_context(row, calendar):
    """Bind service references to the owner's last displayed, still applicable move."""
    job = (row.get("reading") or {}).get("agenda")
    row.pop("prior_move_service", None)
    row.pop("move_query", None)
    if job:
        if job.get("op") != "reschedule" or job.get("subject") != "self" or job.get("consent"):
            return
    elif not any(
        e.get("kind") in {"revoke", "uncertain", "choose"} and e.get("field") is None
        for e in row["events"]
    ):
        return
    visits = {
        v["id"]: {stage["id"] for stage in v["stages"]}
        for v in calendar.get("visits", ())
        if v.get("status") in {"confirmed", "booked", "pending"}
    }
    offered = set()
    if (
        job
        and row["events"]
        and all(e.get("kind") == "query" for e in row["events"])
        and job.get("services")
        and set(job["services"]) == visits.get(job.get("visit"))
    ):
        row["move_query"] = True
    for option in calendar.get("offers", ()):
        if (
            option.get("action") != "reschedule"
            or option.get("subject") != "self"
            or option["id"] not in calendar.get("last_shown", ())
        ):
            continue
        day = option.get("day")
        for stage in option["stages"]:
            key = stage["id"]
            if key not in visits.get(option.get("visit"), ()):
                continue
            offered.add((key, day))
            if not day or len(option["stages"]) != 1:
                continue
            if job:
                if (
                    job.get("visit") == option["visit"]
                    and job.get("day") == day
                    and job.get("services") == [key]
                    and option.get("arrival")
                    and (
                        job.get("start") == option["arrival"]
                        or (not job.get("start") and len(calendar["last_shown"]) == 1)
                    )
                    and job.get("departure")
                    and option.get("finish")
                    and option["finish"] > job["departure"]
                ):
                    row["prior_move_service"] = key
            elif any(
                e.get("kind") == "choose"
                and e.get("service") == key
                and e.get("condition")
                and e.get("when") == day
                for e in row["events"]
            ):
                row["prior_move_service"] = key
    if job:
        return
    if offered and any(e["kind"] == "revoke" for e in row["events"]):
        row["move_services"] = sorted({key for key, _ in offered})
    if len(row["events"]) == 1:
        event = row["events"][0]
        if (
            event.get("kind") == "uncertain"
            and event.get("when")
            and event.get("condition")
            and (event.get("service"), event["when"]) in offered
        ):
            row["move_condition"] = [event["service"], event["when"]]


def _revocations(db, batch, events, row, vote, services):
    """Bind the vote to exactly the fields and personal topics visible on this turn."""
    requested = [e for e in events if e.kind == "revoke"]
    projected = {k for k, v in (row.get("field_updates") or {}).items() if v is None}
    if not requested and not projected:
        return set()
    if vote.get("contact") is not True or vote.get("suspend"):
        return None
    withdrawn = {
        e.service
        for e in events
        if e.kind == "withdraw"
        and e.subject == "self"
        and e.condition is None
        and e.quote == batch.body
        and e.service in services
    }
    # A service-only retraction of an unaccepted move cannot remove a
    # personal topic. Require a reviewed conversation without any write.
    if (
        not row.get("field_updates")
        and not (row.get("reading") or {}).get("agenda")
        and all(e.kind in {"introduction", "revoke"} for e in events)
        and (row.get("reply_review") or {}).get("approved") is True
        and ((row.get("evidence") or {}).get("agenda_proof") or {}).get("kind") == "conversation"
        and all(
            e.field is None
            and e.subject == "self"
            and e.condition is None
            and e.quote == batch.body
            and e.service in services
            and e.service in row.get("move_services", ())
            for e in requested
        )
    ):
        return set()
    context = _context(db, batch)
    fields = {f["id"] for f in context.get("fields", []) if f["fill"]}
    topics = {
        fact["field"]
        for fact in context.get("facts", [])
        if fact["kind"] in ("preference", "temporary")
        and fact["field"].startswith(fact["kind"] + ":")
    }
    if projected and (vote.get("removals_confirmed") is not True or not projected <= fields):
        return None
    keys = set()
    for e in requested:
        if (
            e.subject != "self"
            or e.condition is not None
            or e.value is not None
            or e.quote != batch.body
        ):
            return None
        # The withdrawal owns this commercial effect. A duplicate service-only
        # event cannot grant access to memory, even if a topic has the same name.
        if e.field is None and e.service in withdrawn:
            continue
        if e.field not in projected | topics:
            return None
        keys.add(e.field)
    return keys if projected <= keys else None


def _memory(db, inbound, batch, events, *, sourced=(), revocations=(), writable=()):
    """Keep consent, tombstones, timing and manual overrides authoritative."""
    from . import crm, memory

    customer, stamp = batch.customer, batch.now
    events = [e for e in events if e.subject == "self" and e.condition is None]
    declined = any(e.kind == "decline" for e in events)
    accepted = db.execute(
        """INSERT INTO memory_events(inbound,customer,stamp,result)
        SELECT ?,?,?,CASE WHEN EXISTS
        (SELECT 1 FROM memory_events WHERE customer=? AND (stamp,inbound)>(?,?))
        THEN 'late' ELSE ? END ON CONFLICT DO NOTHING RETURNING result""",
        (inbound, customer, stamp, customer, stamp, inbound, "refused" if declined else "ignored"),
    ).fetchone()
    if not accepted or accepted[0] == "late":
        return 0
    memory._purge(db, customer)
    definitions = {f["id"]: f for f in crm.fields(db) if f["id"] in writable}
    services = crm.active_services(db, customer)
    overrides = crm.overrides(db, customer)
    changes = defaultdict(list)
    for key in revocations:
        if key not in overrides:
            changes[key].append(None)
    for e in events:
        if e.kind not in {"preference", "temporary", "field", "episode"}:
            continue
        if candidate := _fact(db, batch, e, definitions, services, sourced=e in sourced):
            key, fact = candidate
            if key not in overrides and (fact is None or not declined):
                changes[key].append(fact)
    count = 0
    for key, values in changes.items():
        # Never silently pick between conflicting proposals for one field.
        if None in values:
            value = None
        elif all(v == values[0] for v in values):
            value = values[0]
        else:
            continue
        old = db.execute(
            """SELECT id,greatest(recorded_at,reviewed_at,
               CASE WHEN state='expired' THEN expires_at END), edited_by, value, state
               FROM care_memory WHERE customer=? AND topic=?
               ORDER BY recorded_at DESC LIMIT 1""",
            (customer, key),
        ).fetchone()
        if old:
            if old[1] >= stamp or (value and old[2]):
                continue
            if value and old[3] == value["value"] and old[4] == "active":
                continue
            changed = db.execute(
                """UPDATE care_memory SET state='inactive',version=version+1,allowed=false,
                reviewed_at=? WHERE id=? AND state IN ('active','corrected')""",
                (stamp, old[0]),
            ).rowcount
            count += changed
        if value:
            memory._insert(db, customer, key, stamp=stamp, inbound=inbound, **value)
            count += 1
    if count and not declined:
        db.execute("UPDATE memory_events SET result='saved' WHERE inbound=?", (inbound,))
    memory._purge(db, customer)
    return count


def catalog(edition):
    """An interest may concern a consultation or a service before choosing its variant."""
    refs = {}
    for s in edition.services or ():
        if s.status == "active" and s.availability != "unavailable":
            refs[s.id] = dict(id=s.id, name=s.name)
            for variant in s.price.variants:
                key = s.id + ":" + variant.id
                refs[key] = dict(id=key, name=s.name + " · " + variant.name)
    return refs


class _MissingCallback(Exception):
    """Roll back a proposed grant before recording protective restrictions."""


def _callback_receipt(db, batch, inbound, events):
    """Materialize the same queue projection the team sees, for this request only."""
    from . import crm_leads, tasks

    policy = db.execute(
        """SELECT result FROM crm_turns WHERE inbound=? AND customer=? AND conversation=?""",
        (inbound, batch.customer, batch.opaque),
    ).fetchone()
    requests = [event for event in events if event.kind == "callback"]
    if not requests or not policy or not policy[0]:
        raise _MissingCallback
    policy = dict(policy[0])
    current = crm_leads.active(db, batch.customer)
    stamp = int(batch.now.timestamp() * 1000)
    expected = []
    leads = []
    for event in requests:
        due = _deadline(event.when, batch.now)
        if (
            not due
            or event.subject != "self"
            or event.condition is not None
            or event.value is not None
            and not _preferred(event.value)
        ):
            raise _MissingCallback
        key = event.service
        if key is None:
            generic = dict(at=stamp, due=due)
            if event.value:
                generic["preferred_time"] = event.value
            if (
                len(requests) != 1
                or policy.get("generic") != generic
                or policy["generic"] == batch.prior.get("generic")
            ):
                raise _MissingCallback
        else:
            lead = current.get(key)
            if (
                not lead
                or not lead.get("automatic")
                or lead["stage"] != "requested"
                or lead.get("callbackAt") != stamp
                or lead["due"] != due
                or lead.get("callbackPreferredTime") != event.value
                or lead.get("actionVersion") == batch.current.get(key, {}).get("actionVersion")
            ):
                raise _MissingCallback
            leads.append(crm_leads.public(lead, {}))
            policy.pop("generic", None)
        expected.append(dict(service=key, due=due, preferred_time=event.value))

    # The ordinary full-queue sync runs lazily. Do not touch unrelated tasks
    # or let an earlier return, a manual lead or a review count as a receipt.
    person = dict(id=batch.customer, leads=leads)
    chat = dict(
        id=batch.opaque,
        messages=[dict(author="Cliente", text=batch.body, at=stamp)],
        pending=False,
        processing=True,
    )
    created = list(tasks._signals(person, chat, batch.now, policy))
    if len(created) != len(expected):
        raise _MissingCallback
    for task, item in zip(created, expected, strict=True):
        if task["kind"] != "return" or task["due"] != item["due"]:
            raise _MissingCallback
        if item["preferred_time"] and item["preferred_time"] not in task["action"]:
            raise _MissingCallback
        source = (task["source"],)
        if db.execute("SELECT 1 FROM care_tasks WHERE source=?", source).fetchone():
            raise _MissingCallback
        tasks._save(db, task, "Criada", batch.now)
        if db.execute("SELECT body FROM care_tasks WHERE source=?", source).fetchone() != (task,):
            raise _MissingCallback
    return expected


class _MissingField(Exception):
    pass


def reconcile(store, db, inbound, row):
    vote = row.get("reaudit") or row.get("audit") or {}
    claim = any(c.get("category") == "callback_record" for c in vote.get("claims", []))
    claimed_plan = row.get("callback_plan") is not None
    verify_fields = bool(row.get("field_updates"))
    if (
        not (claim or claimed_plan or verify_fields)
        or row["status"] != "approved"
        or mode() != "contextual"
    ):
        return _reconcile(store, db, inbound, row)
    try:
        with db._db.transaction():
            proposal = dict(row)
            proposal.setdefault("events", [])
            _reconcile(store, db, inbound, proposal, require_callback=claim or claimed_plan)
            if verify_fields and proposal["status"] == "approved":
                for key, value in proposal["field_updates"].items():
                    result = db.execute(
                        """SELECT value FROM care_memory WHERE customer=? AND topic=?
                        AND kind='field' AND state IN ('active','corrected') AND expires_at>now()
                        ORDER BY recorded_at DESC,id DESC LIMIT 1""",
                        (proposal["field_customer"], key),
                    ).fetchone()
                    if value is None:
                        from . import crm

                        if (
                            result
                            or key in crm.overrides(db, proposal["field_customer"])
                            or vote.get("removals_confirmed") is not True
                        ):
                            raise _MissingField
                    elif not result or result[0] != value:
                        raise _MissingField
                proposal.pop("field_customer")
        row.update(proposal)
    except (_MissingCallback, _MissingField) as error:
        row.update(
            status="review",
            final=None,
            effects_denied=True,
            validation="callback_unverified"
            if isinstance(error, _MissingCallback)
            else "field_unverified",
        )
        row.pop("appointment", None)
        row.pop("quote", None)
        _reconcile(store, db, inbound, row)


def _accessory_only(events, vote, proof, row):
    kinds = {e.kind for e in events}
    claims = vote.get("claims", [])
    source = "conditional" if proof.get("offer") and row.get("receipt_reported") else "result"
    allowed = {"operation", "visit_status"}
    if proof.get("completed") == "cancel" and not proof.get("removed_stage"):
        allowed.add("no_booking")
    return (
        "preference" in kinds
        and kinds <= {"preference", "introduction", "query", "interest", "choose"}
        and all(e.subject == "self" and e.condition is None for e in events)
        and not row.get("field_updates")
        and proof.get("kind") == "receipt"
        and proof.get("saved")
        and vote.get("contact") is True
        and any(c["category"] == "operation" for c in claims)
        and all(c["category"] in allowed and c["references"] == [source] for c in claims)
    )


def _reviewed_owner_price(row, events, batch):
    """Bind a missed subject only to the owner's existing request and shown offers."""
    review = row.get("reply_review") or {}
    job = (row.get("reading") or {}).get("agenda") or {}
    proof = (row.get("evidence") or {}).get("agenda_proof") or {}
    keys = {item["service"] for group in row.get("quote") or () for item in group["items"]}
    chosen = {
        e.service
        for e in events
        if e.kind in {"choose", "interest", "query"} and e.quote == batch.body
    }
    options = [o for o in proof.get("options", ()) if o["id"] in row.get("shown", ())]
    return (
        row.get("quoted_for") == "unknown"
        and review.get("approved") is True
        and review.get("quote_subject") == "self"
        and bool(review.get("quotes"))
        and job.get("op") == "slots"
        and job.get("subject") == "self"
        and all(e.subject == "self" for e in events)
        and bool(keys)
        and keys <= chosen
        and keys <= batch.current.keys()
        and keys <= set(job.get("services", ()))
        and bool(options)
        and all(
            o.get("subject") == "self"
            and o.get("action") == "book"
            and keys <= {s["id"] for s in o["stages"]}
            for o in options
        )
    )


def _existing_quote_targets(row, events, current):
    """Allow delivery to price existing demand without generating a CRM event."""
    review = row.get("reply_review") or {}
    if (
        row.get("free_crm") is not True
        or events
        or row.get("quoted_for") != "self"
        or review.get("quote_subject") != "self"
        or review.get("approved") is not True
        or not review.get("quotes")
    ):
        return set()
    keys = {p["service"] for g in row.get("quote") or () for p in g["items"]}
    if not row.get("shown") and keys != set(row.get("standing_quote_services") or ()):
        return set()
    if not keys <= current.keys():
        return set()
    return {
        key
        for key in keys
        if (lead := current[key]).get("automatic") is True
        and lead["stage"] == "interest"
        and lead.get("cents") is None
        and not (lead.get("visit") or lead.get("action") or lead.get("due"))
    }


def _needs_quote_query(row, events, key):
    """An actual quote is independent of the conditions on a future visit."""
    related = [e for e in events if e.service == key]
    # A substitution may quote the new item independently. Never derive
    # interest from a comparison that includes a discarded service alone.
    if any(
        e.kind == "withdraw"
        and (not related or not e.service or e.service.partition(":")[0] == key.partition(":")[0])
        for e in events
    ):
        return False
    if not related:
        # In the free protocol the plan already has a separate CRM decision.
        # A price reference alone proves neither interest nor a new customer lead.
        return row.get("free_crm") is not True
    # Keep the original conditional events. A separate price query cannot
    # authorize a booking or callback. Delivery still gates the quoted stage.
    return (row.get("reply_review") or {}).get("approved") is True and all(
        e.subject == "self"
        and e.kind in {"query", "interest", "choose", "replace"}
        and e.condition is not None
        for e in related
    )


def _reconcile(store, db, inbound, row, *, require_callback=False):
    """Consume only the latest proposal with the matching independent verdict."""
    from . import crm_leads, crm_turn, memory

    if mode() != "contextual" or "events" not in row or row["status"] == "superseded":
        return
    token = row.get("care_snapshot")
    batch = crm_turn.current_batch(store, db, inbound, free_crm=row.get("free_crm") is True)
    if not batch or not token or token[0] != batch.opaque or not memory.unchanged(db, token):
        row.update(status="superseded", final=None)
        return
    services = catalog(store.profile.edition)
    vote = row.get("reaudit") or row.get("audit") or {}
    approved = (
        not row.get("effects_denied")
        and row["status"] == "approved"
        and all(vote.get(key) is True for key in ("approved", "authorized", "coherent"))
    )
    events = []
    complete = isinstance(row["events"], list)
    for raw in row["events"] if complete else ():
        try:
            event = Event.model_validate(raw)
        except ValidationError:
            complete = False
            continue
        if not event.quote.strip() or event.quote not in batch.body:
            complete = False
            continue
        if event.kind in {"defer", "supersede"} and not row.get("free_crm"):
            complete = False
            continue
        if event.kind == "field" and event.quote != batch.body:
            event = event.model_copy(update={"quote": batch.body})
        if (
            event.kind == "field"
            and event.value is None
            and event.field
            and event.field in (row.get("field_updates") or {})
            and approved
            and vote.get("removals_confirmed") is True
        ):
            event = event.model_copy(update={"kind": "revoke"})
        if event not in events:
            events.append(event)
    if approved:
        revocations = _revocations(db, batch, events, row, vote, services)
        if revocations is None or (revocations and not complete):
            row.update(
                status="review", final=None, effects_denied=True, validation="removal_unverified"
            )
            approved = False
    # A configured ID alone grants nothing. Bind positive writes to the same
    # visible projection as removals, before commercial effects can change it.
    writable = set()
    updates = {k for k, v in (row.get("field_updates") or {}).items() if v is not None}
    if approved and (updates or any(e.kind == "field" for e in events)):
        writable = {f["id"] for f in _context(db, batch).get("fields", []) if f["fill"]}
        if not updates <= writable:
            raise _MissingField
    if (
        approved
        and complete
        and row.get("quote")
        and (row.get("quoted_for") == "self" or _reviewed_owner_price(row, events, batch))
    ):
        # Only communicated prices qualify. The free protocol additionally
        # requires a service-specific event in the independently reviewed plan.
        keys = dict.fromkeys(p["service"] for g in row["quote"] for p in g["items"])
        if all(
            e.subject == "self"
            and e.kind not in {"decline", "revoke", "uncertain"}
            and (e.kind != "withdraw" or e.service in services)
            for e in events
        ):
            for key in keys:
                if key in services and _needs_quote_query(row, events, key):
                    events.append(
                        Event(
                            kind="query",
                            service=key,
                            subject="self",
                            quote=batch.body,
                            when=None,
                            condition=None,
                            field=None,
                            value=None,
                        )
                    )
    contact = approved and complete and vote.get("contact") is True
    if (
        "callback_plan" in row
        and not row["callback_plan"]
        and any(e.kind == "callback" for e in events)
    ):
        contact = False
    if approved and any(e.kind == "use_decision" for e in events):
        from . import team_review

        decision = team_review.available(db, batch, inbound, store.profile.version)
        if not decision or not any(
            e.kind == "use_decision" and e.subject == "self" and e.service == decision["service"]
            for e in events
        ):
            row.update(status="superseded", final=None)
            return
        if decision.get("cents"):
            # This proof binds the customer-specific amount, never the private text.
            row["individual_price"] = {decision["service"]: decision["cents"]}
            row["estimate_revision"] = _estimate_revision(db, batch.customer, store.profile.version)
    if approved and row.get("withdraw_consultation"):
        from . import team_review

        if not team_review.withdraw(db, batch, inbound, row, events):
            row.update(status="superseded", final=None)
            return
    if approved and not _name(db, batch, events, row.get("verified_introduction")):
        row["identity_reconciled"] = False
        crm_turn.finish(db, inbound, dict(identity_review=True, pending=True))
        row.update(status="review", final=None)
        return
    if approved and any(named(e, row.get("verified_introduction")) for e in events):
        row["identity_reconciled"] = True
    proof = (row.get("evidence") or {}).get("agenda_proof") or {}
    removed = proof.get("removed_stage")
    review_returns = row.get("cancel_return_review", ())
    if removed:
        # Only the removed service and its family can be in doubt. A request
        # for no further contact remains an independent protective restriction.
        review_returns = set(review_returns) & {removed["id"], removed["id"].partition(":")[0]}
    booked = set()
    if (proof.get("completed") in ("book", "reschedule") or removed) and proof.get("saved"):
        booked = {
            k
            for (k,) in db.execute(
                """SELECT s->>'service' FROM agenda_records r,
            jsonb_array_elements(r.body->'items') s WHERE kind='visits' AND id=?
            AND r.body->>'customer'=?""",
                (proof["saved"]["id"], batch.customer),
            )
        }
    if (
        not approved
        and complete
        and (
            _no_contact_decision(db, batch, row, events, vote)
            or _search_only_veto(db, batch, row, events, vote, proof, services)
        )
    ):
        # Preserve restrictions exactly. Never make a denied plan eligible to
        # change the card, revive an opportunity or approve a callback.
        outcome = dict(
            hold=batch.prior.get("hold", []),
            blocked=batch.prior.get("blocked", []),
            withdrawn=sorted(_withdrawn(batch.prior)),
            generic=None,
            events=[],
        )
    else:
        commercial = (
            []
            if contact
            and vote.get("suspend") is False
            and _move_condition_only(db, batch, row, events, proof, services)
            else _commercial_events(db, batch, row, events)
        )
        outcome = _commercial(
            db,
            batch,
            services,
            commercial,
            approved=approved,
            contact=contact,
            booked=booked,
            replaced_at_booking=(
                _replaced_at_booking(db, batch, row, events, proof, booked)
                if contact and vote.get("suspend") is False and not review_returns
                else ()
            ),
            review_returns=review_returns,
            protective_withdrawal=complete
            and _protective_withdrawal(row, batch, events, vote, services),
        )
    if proof.get("completed") == "cancel" and proof.get("cancelled") and proof.get("saved"):
        outcome["cancelled_visit"] = proof["saved"]["id"]
    if complete and row["status"] == "review" and row.get("internal_question"):
        from . import team_review

        if team_review.independent(events, row):
            published = {"service:" + k: v for k, v in services.items()}
            # This path runs only on the authenticated desk. Both votes must
            # certify the same internal question, even when the reply is held.
            published["capabilities"] = {"can_ask_reception": True}
            question = team_review.scope(events, published)
            if question == row["internal_question"]:
                outcome["consultation"] = team_review.ask(
                    db, batch, inbound, question, store.profile.version
                )
    if approved:
        if row.get("consultation"):
            from .team_review import ask

            outcome["consultation"] = ask(
                db, batch, inbound, row["consultation"], store.profile.version
            )
        subjects = {
            e.service
            for e in commercial
            if e.kind
            in {
                "interest",
                "query",
                "choose",
                "replace",
                "objection",
                "check_request",
                "use_decision",
            }
            and e.subject == "self"
            and e.service in services
            and e.condition is None
        }
        if complete:
            subjects.update(_existing_quote_targets(row, events, batch.current))
        subjects.difference_update(e.service for e in events if e.subject != "self")
        if (
            row.get("quoted_for") == "other"
            or (row.get("reply_review") or {}).get("quote_subject") == "other"
        ):
            subjects.clear()
        row["quote_subjects"] = sorted(subjects)
        start = perf_counter()
        sourced = [
            e
            for idx, e in enumerate(events)
            if idx in row.get("sourced_values", [])
            and e.value_source
            and row["events"][idx] == e.model_dump()
            and e.kind in ("field", "preference", "temporary")
        ]
        # Only a nonessential preference may fail separately from a verified
        # visit. Never discount a revocation, a field receipt, a contact
        # decision, a privacy concern or a fact cited in the proposed reply.
        if contact and _accessory_only(events, vote, proof, row):
            import psycopg

            try:
                with db._db.transaction():
                    outcome["memory_changes"] = _memory(db, inbound, batch, events, sourced=sourced)
            except (psycopg.DataError, psycopg.IntegrityError):
                from . import tasks

                pending = tasks._new(
                    f"preference:{inbound}",
                    batch.customer,
                    "Preferência não gravada",
                    "Confira a ficha e a conversa. Esta tarefa não autoriza contato.",
                    batch.now.date().isoformat(),
                    owner="Recepção",
                )
                tasks._save(db, pending, "Anotação pendente de conferência", batch.now)
                outcome.update(memory_changes=0, preference_pending=True)
        else:
            outcome["memory_changes"] = _memory(
                db,
                inbound,
                batch,
                events,
                sourced=sourced,
                revocations=revocations,
                writable=writable,
            )
        if row.get("field_updates"):
            row["field_customer"] = batch.customer
        memory._metric(db, "extract", start, failed=bool(outcome.get("preference_pending")))
    after = crm_leads.active(db, batch.customer)
    recorded = outcome
    if (
        contact
        and row.get("free_crm")
        and vote.get("suspend") is False
        and (group := _offered_group(batch, row, events, proof, after))
    ):
        recorded = dict(outcome, offered_group=group)
    crm_turn.finish(db, inbound, recorded)
    if require_callback:
        if not contact:
            raise _MissingCallback
        receipt = _callback_receipt(db, batch, inbound, events)
        if "callback_plan" in row and receipt != row["callback_plan"]:
            raise _MissingCallback
        outcome["callback_record"] = receipt
    row["care_snapshot"] = [batch.opaque, memory.fingerprint(db, batch.opaque)]
    # Keep diagnostics separate from consent. A quote only becomes effective
    # later, on the matching accepted delivery receipt.
    row["crm"] = dict(
        outcome,
        changes=[
            dict(service=key, stage=after[key]["stage"] if key in after else "lost")
            for key in sorted(batch.current.keys() | after.keys())
            if batch.current.get(key) != after.get(key)
        ],
    )


def _context(db, batch):
    """Project facts, never the private card, notes, addresses or visit identifiers."""
    from . import crm
    from .crm_turn import contact_status
    from .crm_values import _plain
    from .memory_extract import SENSITIVE

    customer = batch.customer
    context = {}
    interests = []
    for key, item in sorted(batch.current.items(), key=lambda pair: pair[1]["at"], reverse=True):
        info = dict(service=key, stage=item["stage"], requires_staff=not item.get("automatic"))
        if item["stage"] == "requested":
            problem = contact_status(batch.prior, key)
            if problem:
                info["restriction"] = problem
            else:
                info["due"] = item["due"]
                if item.get("automatic") and (
                    preferred := _preferred(item.get("callbackPreferredTime"))
                ):
                    info["preferred_time"] = preferred
        interests.append(info)
    if interests:
        context["interests"] = interests[:24]
    for key in ("blocked", "hold"):
        if batch.prior.get(key):
            context[key] = batch.prior[key]
    # A contact restriction alone is not a withdrawal. Check every active
    # variant, even if it falls outside the 24 most recent visible leads.
    active_families = {k.partition(":")[0] for k in batch.current}
    closed = {
        k
        for k in _withdrawn(batch.prior).intersection(context.get("blocked", ()))
        if k.partition(":")[0] not in active_families
    }
    if closed:
        context["closed_interests"] = sorted(closed)
    if generic := batch.prior.get("generic"):
        context["generic"] = dict(at=generic["at"], due=generic["due"])
        if not (context.get("hold") or context.get("blocked")) and (
            preferred := _preferred(generic.get("preferred_time"))
        ):
            context["generic"]["preferred_time"] = preferred
    configured = []
    fields = {f["name"]: f for f in crm.context(db, customer)["fields"]}
    manual = crm.overrides(db, customer)
    # A missing value can also mean withheld, hidden by scope, or edited by staff.
    # Only certify a negative for a visible, readable field with no live entry.
    present = (
        {
            topic
            for (topic,) in db.execute(
                """SELECT DISTINCT topic FROM care_memory WHERE customer=? AND kind='field'
            AND state IN ('active','corrected') AND expires_at>clock_timestamp()""",
                (customer,),
            )
        }
        if fields
        else set()
    )
    for f in crm.fields(db):
        if f["visibility"] != "care" or SENSITIVE.search(_plain(f["name"] + " " + f["purpose"])):
            continue
        existing = fields.get(f["name"])
        if not existing and not f["fill"]:
            continue
        item = dict(id=f["id"], name=f["name"], type=f["type"], fill=f["fill"], ask=False)
        if existing:
            item.update(existing)
            if f["use"] and "value" not in existing and f["id"] not in present | manual:
                item["current_status"] = "no_active_value"
        if f["id"] in manual:
            item["fill"] = False
        if f.get("unit"):
            item["unit"] = f["unit"]
        if f["options"]:
            item["options"] = f["options"]
        if f["services"]:
            item["services"] = f["services"]
        configured.append(item)
    if configured:
        context["fields"] = configured[:10]
    facts = [
        dict(field=topic, kind=kind, title=title, value=value, date=at.date().isoformat())
        for topic, kind, title, value, at in db.execute(
            """SELECT topic,kind,title,value,recorded_at FROM care_memory
            WHERE customer=? AND state IN ('active','corrected') AND allowed
            AND kind IN ('preference','temporary') AND expires_at>clock_timestamp()
            ORDER BY recorded_at DESC,id LIMIT 8""",
            (customer,),
        )
    ]
    if facts:
        context["facts"] = facts
    return context


_STAMP = "%Y-%m-%d %H:%M:%S.%f"


def pointers(values):
    """Keep only canonical message times and the turn-local inbound pointer."""
    if not isinstance(values, list):
        return []
    result = []
    for stamp in values:
        if not isinstance(stamp, str) or stamp in result:
            continue
        if stamp != "$current":
            try:
                if datetime.fromisoformat(stamp).strftime(_STAMP) != stamp:
                    continue
            except ValueError:
                continue
        result.append(stamp)
        if len(result) == 5:
            break
    return result


def _estimate_revision(db, customer, publication):
    """Private equality proof of the exact release, including its owner and grant."""
    row = db.execute(
        """SELECT body::text FROM care_tasks
        WHERE source=? AND body->>'customer'=? AND body->>'publication'=?
        AND body->>'kind'='technical' AND body->>'status'='done'
        AND (body->>'expires')::timestamptz>clock_timestamp()""",
        ("technical:" + customer, customer, str(publication)),
    ).fetchone()
    return sha256(row[0].encode()).hexdigest() if row else None


def _past_estimate(db, store, batch, inbound, original, binding, revision, quotes, reply):
    """Remember one communicated estimate, never issue it as a fresh quotation."""
    from . import team_review

    version = store.profile.version
    if (
        not revision
        or not binding
        or binding.get("format") != 1
        or binding.get("customer") != batch.customer
        or binding.get("publication") != str(version)
        or binding.get("inbound") != original
        or binding.get("groups") != quotes
        or binding.get("digest") != sha256(reply.encode()).hexdigest()
        or len(quotes) != 1
        or revision != _estimate_revision(db, batch.customer, version)
    ):
        return
    # Recheck the authorization at the original point of use. The current
    # inbound gets no human_decision and no authority to book or change terms.
    decision = team_review.available(db, batch, original, version)
    if not decision:
        return
    key, cents = decision["service"], decision["cents"]
    target = binding.get("leads", {}).get(key)
    if (
        type(cents) is not int
        or cents <= 0
        or binding.get("individual") != {key: cents}
        or not target
        or quotes[0].get("items") != [dict(service=key, qty=1, unit=cents, kind="fixed")]
        or quotes[0].get("total") != cents
        or quotes[0].get("minimum")
        or quotes[0].get("maximum") is not None
    ):
        return
    # Acceptance advances this lead by exactly one version. Any further edit,
    # automation change or intervening request makes the old scope uncertain.
    if db.execute(
        """SELECT 1 FROM crm_leads l
        JOIN message_processing p ON p.inbound_message_id=?
        JOIN message_processing n ON n.inbound_message_id=?
        WHERE p.automation_revision=n.automation_revision
        AND l.id=? AND l.customer=? AND l.body->>'service'=? AND l.body->>'stage'='quoted'
        AND l.body->>'visit' IS NULL AND l.body->>'cents'=? AND l.body->>'version'=?
        AND NOT EXISTS (SELECT 1 FROM crm_turns z
            WHERE z.conversation=? AND z.inbound>? AND z.inbound<?
            AND NOT EXISTS (SELECT 1 FROM waha_message_batches b
                WHERE b.leader_id=? AND b.member_id=z.inbound))""",
        (
            original,
            inbound,
            target[0],
            batch.customer,
            key,
            str(cents),
            str(target[1] + 1),
            batch.opaque,
            original,
            inbound,
            original,
        ),
    ).fetchone():
        return dict(service=key, cents=cents)


def _baskets(db, store, batch, inbound, args, *, boundary=None):
    """Only calculations actually quoted in the visible conversation can be reused."""
    args["facts"].pop("past_estimates", None)
    args["facts"].pop("basket_sources", None)
    zone = ZoneInfo(args.get("zone", "America/Sao_Paulo"))
    times, history = args["timestamps"], args["history"]
    visible = set(times)
    if not visible:
        return
    rows = db.execute(
        """
        SELECT t.details::jsonb->'quote',m.created_at::timestamptz,o.created_at::timestamptz,
            m.id,t.details::jsonb->'quote_binding',t.details::jsonb->>'estimate_revision',
            m.body,o.body,r.digest
        FROM private_turns t JOIN messages m ON m.id=t.inbound
        JOIN crm_turns c ON c.inbound=m.id
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        JOIN messages o ON o.in_reply_to_message_id=m.id AND o.conversation_id=m.conversation_id
        JOIN outbound_deliveries d ON d.outbound_message_id=o.id
        LEFT JOIN crm_receipts r ON r.actor='system:quote' AND r.operation=d.id::text
            AND r.target=m.id::text
        WHERE m.id<? AND m.direction='inbound' AND o.direction='outbound'
        AND i.opaque_id=? AND c.conversation=i.opaque_id AND c.customer=?
        AND t.version=? AND t.control=? AND t.details::jsonb->>'status'='approved'
        AND t.details::jsonb->'quote' IS NOT NULL AND d.status_conflict=0
        AND d.accepted_at IS NOT NULL AND d.state IN ('accepted','sent','delivered','read')
        ORDER BY m.id DESC LIMIT 4""",
        (inbound, batch.opaque, batch.customer, store.profile.version, store.revision),
    )
    choices = []
    for quotes, received, delivered, original, binding, revision, question, reply, digest in rows:
        stamp = received.astimezone(zone).strftime(_STAMP)
        sent = delivered.astimezone(zone).strftime(_STAMP)
        if stamp not in visible or sent not in visible:
            continue
        if (
            not boundary
            and revision
            and digest
            and digest == (binding or {}).get("digest")
            and times.count(stamp) == times.count(sent) == 1
            and (begin := times.index(stamp)) < (end := times.index(sent)) < len(history)
            and history[begin] == dict(role="user", content=question)
            and history[end] == dict(role="assistant", content=reply)
            and (
                past := _past_estimate(
                    db, store, batch, inbound, original, binding, revision, quotes, reply
                )
            )
        ):
            args["facts"]["past_estimates"] = [dict(stamp=stamp, delivered=sent, **past)]
        for group in quotes or []:
            items = [x["service"] for x in group["items"] for _ in range(x["qty"])]
            if items and len(items) <= 12 and (stamp, items) not in choices:
                choices.append((stamp, items))
    if choices:
        args["facts"]["basket_sources"] = choices[:6]


def _focus(db, store, batch, inbound, args):
    """An accepted reading can only point into the already-authorized window."""
    times = args["timestamps"]
    if not times:
        return
    prior = db.execute(
        """SELECT t.details::jsonb->'focus',m.created_at::timestamptz
        FROM private_turns t JOIN messages m ON m.id=t.inbound
        JOIN crm_turns c ON c.inbound=m.id
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        JOIN messages o ON o.in_reply_to_message_id=m.id AND o.conversation_id=m.conversation_id
        JOIN outbound_deliveries d ON d.outbound_message_id=o.id
        WHERE m.id<? AND m.direction='inbound' AND o.direction='outbound'
        AND i.opaque_id=? AND c.conversation=i.opaque_id AND c.customer=?
        AND t.version=? AND t.control=? AND t.details::jsonb->>'status'='approved'
        AND d.status_conflict=0 AND d.accepted_at IS NOT NULL
        AND d.state IN ('accepted','sent','delivered','read')
        ORDER BY m.id DESC LIMIT 1""",
        (inbound, batch.opaque, batch.customer, store.profile.version, store.revision),
    ).fetchone()
    if not prior:
        return
    anchor = prior[1].astimezone(ZoneInfo(args.get("zone", "America/Sao_Paulo"))).strftime(_STAMP)
    focus = []
    for pointer in pointers(prior[0]):
        stamp = anchor if pointer == "$current" else pointer
        if stamp not in focus and times.count(stamp) == 1:
            focus.append(stamp)
    if focus:
        args["facts"]["focus"] = focus


def enrich(store, inbound, args, *, read_only=False):
    """Recent history and hybrid recall use only the verified customer's data."""
    from . import crm_turn, embeddings, memory

    args["facts"].pop("focus", None)

    def unavailable():
        args["facts"].pop("focus", None)
        args["facts"].pop("past_estimates", None)
        args["facts"].pop("basket_sources", None)
        args.update(history=[], timestamps=[], pending_request=None)
        args["facts"]["history_incomplete"] = True
        args["facts"].pop("care_context", None)

    with store._connect() as db:
        batch = crm_turn.current_batch(store, db, inbound)
        if not batch:
            return unavailable()
        customer = batch.customer
        # Panel drafts may use only existing, unexpired evidence. The ordinary
        # turn still performs housekeeping and refreshes the search index.
        if not read_only:
            memory._purge(db, customer)
        saved = memory.fingerprint(db, batch.opaque)
        n = len(args["history"])
        # A relink or an identity dispute is a privacy boundary even when
        # no structured memory existed. Exclude earlier replies too.
        boundary = db.execute(
            """SELECT max(m.created_at::timestamptz)
            FROM messages m JOIN conversation_operation_ids i USING(conversation_id)
            LEFT JOIN crm_turns t ON m.id=t.inbound
            WHERE i.opaque_id=? AND m.direction='inbound' AND m.id<?
            AND (t.customer IS DISTINCT FROM ? OR t.result->>'identity_review'='true')""",
            (batch.opaque, inbound, customer),
        ).fetchone()[0]
        memory._safe_history(db, customer, batch.opaque, args, boundary=boundary)
        _focus(db, store, batch, inbound, args)
        _baskets(db, store, batch, inbound, args, boundary=boundary)
        if (
            boundary
            and (request := args.get("pending_request"))
            and datetime.fromisoformat(request["recorded_at"]) <= boundary
        ):
            args["pending_request"] = None
        if len(args["history"]) < n:
            args["facts"]["history_incomplete"] = True
            args["pending_request"] = None
        prior = [item["content"] for item in args["history"] if item["role"] == "user"]
        query = "\n".join([args["message"], *reversed(prior[-4:])])[:600]
        from .team_review import available, pending

        if not boundary and (decision := available(db, batch, inbound, store.profile.version)):
            args["facts"]["human_decision"] = decision
        if not boundary and (question := pending(db, batch, inbound, store.profile.version)):
            args["facts"]["pending_consultation"] = question
        context = _context(db, batch)
        episodes = db.execute(
            """SELECT 1 FROM care_memory WHERE customer=? AND allowed AND kind='episode'
            AND state IN ('active','corrected') AND expires_at>clock_timestamp() LIMIT 1""",
            (customer,),
        ).fetchone()
        semantic = episodes and memory._vectors(db)
    if episodes:
        start = perf_counter()
        if semantic and not read_only:
            memory.rebuild(store, customer=customer, limit=8)
        vector = embeddings.encode(query) if semantic else None
        with store._connect() as db:
            if not memory.unchanged(db, [batch.opaque, saved]):
                return unavailable()
            # Ranking is retrieval, never a decision to mention a visit.
            found = memory.search(db, customer, query, vector, expand=False)
            hits = {}
            for _, title, detail, kind, _, receipt, *_ in found:
                if kind == "episode" and receipt:
                    hits.setdefault(
                        receipt["id"],
                        dict(
                            day=receipt["day"],
                            title=title,
                            detail=detail,
                            services=[item["name"] for item in receipt["items"][:5]],
                        ),
                    )
            if hits:
                context["visits"] = list(hits.values())
            if not read_only:
                memory._metric(db, "search", start, not vector)
    if context:
        args["facts"]["care_context"] = context
    return [batch.opaque, saved]
