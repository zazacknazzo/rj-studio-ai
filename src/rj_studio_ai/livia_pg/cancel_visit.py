"""An explicit, current order may identify a visit independently of a prior offer."""

import re
from copy import deepcopy
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PrivateAttr

GUIDE = """
Em cancel_scope avalie só o cancelamento. Leia customer até o fim. Uma
pergunta pode ser um pedido cortês de ação imediata ou só de informação.
Julgue pelo sentido, sem decidir pela pontuação. A titular precisa pedir
a retirada agora, de forma explícita e incondicional.
cancel_my_stage_now retira UMA etapa e mantém as demais nos horários atuais.
Confira se isso atende ao que ela quer preservar. cancel_my_whole_visit_now
retira UMA visita inteira. Sem pedido de execução use no_order com information
para dúvida sobre possibilidade ou consequência, unclear para ambiguidade,
condição ou recuo, other para citação, remarcação ou outro assunto.
Para executar, copie de customer em order o pedido e em locator apenas o alvo.
Separe trechos descontínuos por ; na ordem original. Em visit use o ID da
visita identificada em agenda.visits. Ser a única visita não basta.
Em day e start use só data local AAAA-MM-DD (inclusive mês por extenso) e
chegada HH:MM que ela indicou, senão null. Não copie da ficha.
Em services e service_quotes vincule cada ID à expressão literal em customer.
No parcial, apenas o serviço a retirar. Na visita inteira, a composição se
nomeada, senão []. Quantidade não nomeia serviços."""

AUTHOR = """
Com pedido autorizado use cancel com visit, offer=null, consent=customer,
condition=null. Em agenda.services use [] ou só o ID a retirar no parcial.
Com no_order não use cancel. Reserve check_cancel com consent=null
para propor cancelar a visita inteira. Nunca o use para retirada parcial."""

REVIEW = """
Identifique por conta própria a visita e a autorização em customer e agenda,
citando ambas. O alvo proposto está oculto. Só a coincidência das leituras
permite cancelar sem oferta. Com no_order não autorize o cancelamento."""


def _arrival(value):
    """Only normalize structured arrival coordinates, never the customer's wording."""
    if value is None:
        return None
    if (
        len(value) != 5
        or value[2] not in {":", "h"}
        or not value.isascii()
        or not (value[:2] + value[3:]).isdigit()
        or int(value[:2]) >= 24
        or int(value[3:]) >= 60
    ):
        raise ValueError("invalid_arrival")
    return value[:2] + ":" + value[3:]


def _positions(body, citation):
    """Bind discontinuous evidence to unique, non-overlapping literal spans."""
    covered = set()
    cursor = 0
    for raw in citation.split(";"):
        part = raw.strip()
        if not any(c.isalnum() for c in part):
            return set()
        start = body.find(part)
        end = start + len(part)
        if (
            start < cursor
            or start != body.rfind(part)
            or (start and body[start - 1].isalnum() and part[0].isalnum())
            or (end < len(body) and body[end].isalnum() and part[-1].isalnum())
        ):
            return set()
        covered.update(range(start, end))
        cursor = end
    return covered


class Scope(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    _without_year: bool = PrivateAttr(default=False)
    decision: Literal["cancel_my_whole_visit_now", "cancel_my_stage_now", "unclear"]
    order: str
    locator: str
    visit: str
    day: str | None
    start: Annotated[str | None, AfterValidator(_arrival)]
    services: list[str]
    service_quotes: list[str] = Field(default_factory=list)

    @property
    def partial(self):
        return self.decision == "cancel_my_stage_now"

    def target(self, visits):
        # Apply *only* the customer-supplied coordinates before checking the ID.
        if self._without_year and sum(v["day"][5:] == self.day[5:] for v in visits) != 1:
            return None  # Also reject a new match in a different year under the write lock.
        cited = set(self.services) if self.service_quotes else set()
        if not (self.day or self.start or cited):
            return None
        matches = [
            v
            for v in visits
            if v.get("stages")
            and self.day in (None, v["day"])
            and self.start in (None, v["stages"][0]["at"])
            and cited.issubset(s["id"] for s in v["stages"])
        ]
        if len(matches) != 1 or matches[0]["id"] != self.visit:
            return None
        # Resolve against all visits before testing whether the operation is legal.
        # A single-item visit or a duplicate service may itself be the intended target.
        items = [s["id"] for s in matches[0]["stages"]]
        if self.partial:
            if len(self.services) != 1 or len(items) < 2 or items.count(self.services[0]) != 1:
                return None
        elif self.services and self.services != items:
            return None
        return matches[0]

    def grounded(self, body):
        order, locator = self.order.strip(), self.locator.strip()
        if self.service_quotes:
            if len(self.service_quotes) != len(self.services) or any(
                q.strip() not in body or not any(c.isalpha() for c in q)
                for q in self.service_quotes
            ):
                return False
        elif self.partial:
            return False
        # A quote of the full instruction may contain the visit locator.
        # That locator alone, even with punctuation, cannot evidence an order.
        if self.decision == "unclear" or not locator:
            return False
        if ";" in order:
            # A locator can span multiple fragments of the order, or vice
            # versa. Compare positions, never join fragments into new text.
            requested = _positions(body, order)
            located = _positions(body, locator)
            return bool(located) and any(body[i].isalpha() for i in requested - located)
        if order not in body:
            return False
        parts = [locator] if locator in body else [part.strip() for part in locator.split(";")]
        remaining = order
        tail = body
        for quote in parts:
            if not any(c.isalnum() for c in quote) or order in quote:
                return False
            _, matched, tail = tail.partition(quote)
            if not matched:
                return False
            remaining = remaining.replace(quote, " ")
        return any(c.isalpha() for c in remaining)

    def without_calendar_labels(self, target):
        # These labels are metadata, never customer evidence. Keep every ID
        # as a constraint and require the actual order and locator separately.
        names = [(s.get("service") or "").casefold() for s in target["stages"]]
        if (
            all(names)
            and self.services == [s["id"] for s in target["stages"]]
            and [q.strip().casefold() for q in self.service_quotes] == names
        ):
            return self.model_copy(update=dict(service_quotes=[]))
        return self

    def common(self, other):
        return self.model_copy(
            update=dict(
                day=self.day if self.day == other.day else None,
                start=self.start if self.start == other.start else None,
                # A composition copied from the calendar is a constraint only.
                # It must never resolve an ambiguity without two customer citations.
                services=self.services
                if self.service_quotes and other.service_quotes and self.services == other.services
                else [],
            )
        )


_MONTHS = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]


def _cited_date(first, second, body):
    """Verify one structured date against the same literal in both locators."""
    dates = {first.day, second.day} - {None}
    if len(dates) != 1:
        return None
    (day,) = dates
    try:
        value = date.fromisoformat(day)
    except ValueError:
        return None
    if day != value.isoformat():
        return None
    month = _MONTHS[value.month - 1]
    match = re.search(
        rf"(?<![\w/])(?:{value:%d/%m}|{value.day:02d}\s+de\s+{month}|{value.day}\s+de\s+{month})(?![\w/])",
        body,
        re.IGNORECASE,
    )
    if not match or not all(match[0] in scope.locator for scope in (first, second)):
        return None
    # Never choose among numbers, infer a missing year, or accept a partial date.
    remainder = body[: match.start()] + " " + body[match.end() :]
    if any(c.isnumeric() for c in remainder):
        return None
    return day


def available(agenda):
    identity = agenda.get("identity") or {}
    return (
        agenda.get("identified") is True
        and identity.get("source") == "linked_customer"
        and identity.get("full_name_on_file") is True
        and identity.get("name_required") is False
        and bool(agenda.get("today"))
        and bool(agenda.get("visits"))
        and not any(o.get("action") == "cancel" for o in agenda.get("offers", []))
    )


def extend(schema, payload, *, auditor=False):
    scope = Scope.model_json_schema()
    scope["required"] = list(scope["properties"])
    for field in [scope, *scope["properties"].values()]:
        field.pop("title", None)
    # Ask both readers to separate a request for action from an inquiry.
    # The abstention branch has no executable fields and cannot validate as Scope.
    scope["properties"]["decision"]["enum"].remove("unclear")
    abstain = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"no_order": {"type": "string", "enum": ["information", "unclear", "other"]}},
        "required": ["no_order"],
    }
    field = {"anyOf": [scope, abstain]}
    schema["properties"] = {"cancel_scope": field, **schema["properties"]}
    payload["instructions"] += GUIDE + (REVIEW if auditor else AUTHOR)


def lookup(job, author, vote):
    """A failed partial order cannot mint consent for cancelling the entire visit."""
    scopes = (author, vote.get("cancel_scope"))
    # A disputed execution is not a request for a whole-visit proposal.
    disputed = any(
        isinstance(s, dict)
        and (
            s.get("decision") == "cancel_my_stage_now"
            or ("no_order" in s and (job.op == "cancel" or job.consent is not None))
        )
        for s in scopes
    )
    return job.model_copy(
        update=dict(op="check_cancel", consent=None, visit=None if disputed else job.visit)
    )


def review_check(job, agenda, author):
    """Route a conflicting tool choice to blind review before doing any lookup."""
    return (
        job.op == "check_cancel"
        and job.consent == "customer"
        and job.offer is None
        and job.subject == "self"
        and job.condition is None
        and isinstance(author, dict)
        and author.get("decision") == "cancel_my_whole_visit_now"
        and available(agenda)
    )


def authorize(plan, agenda, body, author, vote):
    """Bind both independent readings to this whole inbound before taking the lock."""
    job = plan.agenda
    # An explicit citation of the holder's prior introduction can be the
    # author's sole historical reference. Consent and both order quotes must
    # still come from this inbound. The lock checks the actual linked name.
    named_holder = (
        job.name is not None
        and job._identity is not None
        and job._identity[:3] == (job.name, None, body)
        and vote.get("identity_confirmed") is True
        and any(
            e.kind == "introduction"
            and e.value_source not in (None, "customer")
            and e.value == job.name
            and {e.value_source, "identity_reference"}.intersection(vote["references"])
            for e in plan.events
        )
    )
    if (
        not available(agenda)
        or job.op not in {"cancel", "check_cancel"}
        or job.offer is not None
        or job.subject != "self"
        or job.condition is not None
        or (job.name is not None and not named_holder)
        or job.consent != body
        or ("customer" not in plan.refs and not named_holder)
        or not all(vote.get(k) is True for k in ("approved", "authorized", "coherent"))
        or not {"customer", "agenda"}.issubset(vote["references"])
        or any(
            e.subject != "self" or e.condition is not None or e.kind in {"uncertain", "replace"}
            for e in plan.events
        )
    ):
        return False
    try:
        first = Scope.model_validate(author)
        second = Scope.model_validate(vote.get("cancel_scope"))
        arrival = _arrival(job.start)
    except ValueError:
        return False
    visits = agenda["visits"]
    shared = first.common(second)
    if (
        job.op == "cancel"
        and first.decision == second.decision == "cancel_my_whole_visit_now"
        and first.visit == second.visit == job.visit
        and first.start is second.start is None
        and (
            not (first.grounded(body) and second.grounded(body))
            or not (shared.day or shared.services)
        )
        and (day := _cited_date(first, second, body))
    ):
        # The common literal must resolve the visit alone. Descriptive calendar
        # labels can constrain the operation, never distinguish visits.
        shared = shared.model_copy(update=dict(day=day, services=[], service_quotes=[]))
        shared._without_year = True
        if not (dated := shared.target(visits)):
            return False
        first = first.without_calendar_labels(dated).model_copy(update=dict(day=day))
        second = second.without_calendar_labels(dated).model_copy(update=dict(day=day))
        if first.service_quotes or second.service_quotes:
            return False
    if job.op == "check_cancel" or not (first.grounded(body) and second.grounded(body)):
        # A conflicting tool choice or copied labels need two matching time coordinates.
        # They alone must identify a unique visit, including under lock.
        shared = shared.model_copy(update=dict(services=[], service_quotes=[]))
        if (
            shared.decision != "cancel_my_whole_visit_now"
            or second.decision != shared.decision
            or not shared.day
            or not shared.start
            or not (timed := shared.target(visits))
        ):
            return False
        first = first.without_calendar_labels(timed)
        second = second.without_calendar_labels(timed)
    if (
        not first.grounded(body)
        or not second.grounded(body)
        or first.decision != second.decision
        or job.visit != first.visit
        or not (target := first.target(visits))
        or second.target(visits) != target
        or shared.target(visits) != target
        or job.day not in (None, target["day"])
        or arrival not in (None, target["stages"][0]["at"])
    ):
        return False
    services = shared.services if shared.partial else [s["id"] for s in target["stages"]]
    if job.services and job.services != services:
        return False
    job.op, job.services, job.start = "cancel", list(services), arrival
    # The lock rechecks the least restrictive scope. Neither reading can
    # disambiguate a competing visit with a coordinate supplied by it alone.
    job._cancel = (agenda["today"], body, deepcopy(target), shared)
    return True
