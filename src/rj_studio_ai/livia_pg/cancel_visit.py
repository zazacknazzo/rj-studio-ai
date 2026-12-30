"""An explicit, current order may identify a visit independently of a prior offer."""

import re
from copy import deepcopy
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PrivateAttr

GUIDE = """
Em cancel_scope julgue customer até o fim. A titular pede explicitamente
retirada imediata e incondicional? Um pedido cortês pode ser uma pergunta.
Sem ordem use no_order com information para dúvida sobre regra ou consequência,
unclear para ambiguidade, condição ou recuo, other para outro assunto ou citação.
cancel_my_whole_visit_now retira uma visita inteira. Uma retirada parcial
só é possível quando as demais etapas devem continuar nos horários atuais.
Copie de customer só o alvo em locator. Mantenha os trechos em ordem.
Se locator for texto, separe trechos descontínuos por ponto e vírgula.
visit é o ID em agenda.visits. Ser única não basta.
Use só coordenadas dadas pela titular, senão null. day é data AAAA-MM-DD,
start é chegada HH:MM. Se citou só dia da semana, use weekday (segunda 1 a
domingo 7), day=null. A visita já existe, não projete a próxima semana.
Em services e service_quotes ligue cada ID à expressão literal em customer.
Só a etapa a retirar ou a composição inteira se nomeada. Senão use [], inclusive
se ela só der a quantidade. Nunca copie nomes da ficha."""

STAGE_PREFIX = "cancel_my_stage_now:"

_LITERAL_ORDER = """
Se order admitir texto livre, copie de customer o pedido.
cancel_my_stage_now retira só uma etapa."""

AUTHOR = """
Para executar sem oferta, escolha a agenda curta com consent=customer,
op=cancel, subject=self e condition=null. O alvo já vem de cancel_scope.
Deixe message vazia até o recibo. Com no_order não use cancel.
check_cancel com consent=null só propõe cancelar a visita inteira."""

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
    _stage_clock: bool = PrivateAttr(default=False)
    _stage_from_locator: bool = PrivateAttr(default=False)
    _current_order: bool = PrivateAttr(default=False)
    _current_name: str | None = PrivateAttr(default=None)
    decision: Literal[
        "cancel_my_whole_visit_now", "cancel_my_stage_now", "confirm_my_presence_now", "unclear"
    ]
    order: str
    locator: str
    visit: str
    day: str | None
    weekday: int | None = Field(default=None, ge=1, le=7)
    start: Annotated[str | None, AfterValidator(_arrival)]
    services: list[str]
    service_quotes: list[str] = Field(default_factory=list)

    @property
    def partial(self):
        return self.decision == "cancel_my_stage_now"

    @property
    def attendance(self):
        return self.decision == "confirm_my_presence_now"

    def accepts_start(self, stages, at):
        if at in (None, stages[0]["at"]):
            return True
        return (
            self._stage_clock
            and self.partial
            and any([stage["id"]] == self.services and stage["at"] == at for stage in stages)
        )

    def target(self, visits):
        # Apply *only* the customer-supplied coordinates before checking the ID.
        if self._without_year and sum(v["day"][5:] == self.day[5:] for v in visits) != 1:
            return None  # Also reject a new match in a different year under the write lock.
        # Selecting a stage by position does not select a visit by service.
        # Never let an implicit service citation resolve competing visits.
        if (
            self._stage_from_locator
            and len(visits) > 1
            and not (self.day or self.weekday or self.start)
        ):
            return None
        cited = (
            set(self.services) if self.service_quotes and not self._stage_from_locator else set()
        )
        if not (self.day or self.weekday or self.start or cited or self._stage_from_locator):
            return None
        matches = [
            v
            for v in visits
            if v.get("stages")
            and self.day in (None, v["day"])
            and (self.weekday is None or self.weekday == date.fromisoformat(v["day"]).isoweekday())
            and self.accepts_start(v["stages"], self.start)
            and cited.issubset(s["id"] for s in v["stages"])
        ]
        if len(matches) != 1 or matches[0]["id"] != self.visit:
            return None
        if self.attendance and matches[0].get("status") not in {"booked", "pending"}:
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
        if self._current_order:
            # Both readers refer to the complete, authenticated customer message.
            # Only the target is a copied literal. A target alone gives no consent.
            located = _positions(body, locator)
            return bool(located) and any(
                c.isalpha() and i not in located for i, c in enumerate(body)
            )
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
                weekday=self.weekday if self.weekday == other.weekday else None,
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


_DAY_MONTH = re.compile(r"(?<![\w/])[0-9]{2}/[0-9]{2}(?![\w/])")


def _whole_labels(scope, target, body):
    """Ignore redundant composition labels only after independent date resolution."""
    stages = target["stages"]
    if scope.partial or scope.services != [s["id"] for s in stages] or scope.grounded(body):
        return scope
    labels = [q.strip().casefold() for q in scope.service_quotes]
    copied = len(labels) == len(stages) and all(
        label and label in {s["id"].casefold(), (s.get("service") or "").casefold()}
        for s, label in zip(stages, labels, strict=True)
    )
    grouped = len(labels) == 1 and len(stages) > 1 and _positions(body, scope.service_quotes[0])
    if (copied and any(q not in body for q in scope.service_quotes)) or grouped:
        return scope.model_copy(update=dict(service_quotes=[]))
    return scope


def _calendar_scope(first, second, visits, body):
    """Reconcile independent coordinates, never infer intent from customer's prose."""
    shared = first.common(second)
    shared._stage_from_locator = first._stage_from_locator or second._stage_from_locator
    if first.visit != second.visit or first.decision != second.decision:
        return first, second, shared
    # A full date also entails a weekday. Keep the weaker coordinate so
    # a new appointment on that weekday invalidates the proof under lock.
    for dated, weekly in ((first, second), (second, first)):
        if dated.day and not weekly.day and weekly.weekday:
            shared.weekday = weekly.weekday
            if not any(
                v["day"] == dated.day
                and date.fromisoformat(v["day"]).isoweekday() == weekly.weekday
                for v in visits
            ):
                return None
    # The readers may copy the same DD/MM but omit one or both ISO fields.
    # Require the same single literal in both target spans. Other visits
    # mentioned outside these spans are not candidates for this operation.
    left, right = (_DAY_MONTH.findall(s.locator) for s in (first, second))
    if not left or not right:
        return first, second, shared
    if len(left) != 1 or left != right:
        return None
    literal = left[0]
    if _DAY_MONTH.findall(body).count(literal) != 1:
        return None
    matches = [v for v in visits if date.fromisoformat(v["day"]).strftime("%d/%m") == literal]
    target = next((v for v in matches if v["id"] == first.visit), None)
    if not target or any(s.day not in (None, target["day"]) for s in (first, second)):
        return None
    if len(matches) != 1:
        return first, second, shared
    if not shared.day:
        shared.day = target["day"]
        shared._without_year = True
    first, second = (
        _whole_labels(s, target, body).model_copy(update=dict(day=target["day"]))
        for s in (first, second)
    )
    if not first.service_quotes or not second.service_quotes:
        shared.services = []
        shared.service_quotes = []
    # A presence target can have an exact independent service citation
    # even if a longer locator contains a copying error. Both readers must
    # cite the same one service, day and clock of the single appointment.
    if (
        first.attendance
        and shared.start
        and len(shared.services) == 1
        and len(first.service_quotes) == 1
        and first.service_quotes == second.service_quotes
        and (quote := first.service_quotes[0])
        and _positions(body, quote)
        and all(quote in s.locator for s in (first, second))
    ):
        for scope in (first, second):
            if not scope.grounded(body):
                scope.locator = quote
    return first, second, shared


def _independent_coordinates(first, second, left, right, body, label):
    """One intact locator plus matching individual anchors on a single service.

    A date and time may be listed as separate fields in calendar order by
    one reader. Never reorder text or accept a composite made from fragments.
    Bind both decisions to the same independent service quote instead.
    """
    if not (
        first.decision == "cancel_my_whole_visit_now"
        and first.day == second.day
        and first.start
        and first.start == second.start
        and first.grounded(body) != second.grounded(body)
    ):
        return
    # One complete ordered witness, two independent non-overlapping
    # coordinates in each reading, and remaining evidence of an order.
    covered = set(label)
    anchors = []
    for parts in (left, right):
        coords = [part for part in parts if part != first.service_quotes[0]]
        if len(coords) != 2 or parts.count(first.service_quotes[0]) > 1:
            return
        a, b = (_positions(body, part) for part in coords)
        if not a or not b or a & b or (a | b) & label:
            return
        if not all(any(body[i].isnumeric() for i in span) for span in (a, b)):
            return
        anchors.append((a, b))
        covered.update(a | b)
    if not any(c.isalpha() and i not in covered for i, c in enumerate(body)):
        return
    # No partial overlaps, extra coordinates, or missing anchors.
    if not all(any(a <= b or b <= a for b in anchors[1]) for a in anchors[0]):
        return
    if not all(any(a <= b or b <= a for a in anchors[0]) for b in anchors[1]):
        return
    for scope in (first, second):
        if not scope.grounded(body):
            scope.locator = scope.service_quotes[0]


def _stage_anchor(first, second, left, right, body):
    """Keep the exact shared service anchor independent of the calendar label."""
    if not first.partial or not second.partial:
        return
    if first.start or second.start or first.weekday or second.weekday:
        return
    for dated, other, parts in ((first, second, left), (second, first, right)):
        if not dated.day or not other.grounded(body) or dated.grounded(body):
            continue
        try:
            label = date.fromisoformat(dated.day).strftime("%d/%m")
        except ValueError:
            return
        service = dated.service_quotes[0]
        if parts not in ([label, service], [service, label]):
            continue
        if other.day:
            # One reader cited only the service. Both independently specified
            # the same day. Require that exact DD/MM once, with no other numbers.
            when = _positions(body, label)
            what = _positions(body, service)
            if not (
                dated.day == other.day
                and other.locator == service
                and when
                and what.isdisjoint(when)
                and _DAY_MONTH.findall(body) == [label]
                and not any(c.isnumeric() and i not in when for i, c in enumerate(body))
                and any(c.isalpha() and i not in (when | what) for i, c in enumerate(body))
            ):
                return
            # A competing visit with the same month/day invalidates this
            # evidence, including on the final version check.
            first._without_year = second._without_year = True
        elif any(c.isnumeric() for c in body):
            return
        # If only one reader supplied a calendar day, keep it as a constraint
        # but require the shared service alone to resolve under lock.
        dated.locator = service


def _separate_service(first, second, author, review, body):
    """A service already cited independently is not part of a composite locator."""
    if not (
        first._current_order
        and second._current_order
        and not (first._stage_from_locator or second._stage_from_locator)
        and first.visit == second.visit
        and first.decision == second.decision
        and len(first.services) == 1
        and first.services == second.services
        and len(first.service_quotes) == 1
        and first.service_quotes == second.service_quotes
        and (first.day or second.day)
        and all(isinstance(record.get("locator"), list) for record in (author, review))
    ):
        return
    service = first.service_quotes[0]
    left, right = author["locator"], review["locator"]
    # Only separate a redundant, standalone service. Never reorder fragments
    # of a date, time, instruction or service name to manufacture evidence.
    label = _positions(body, service)
    if not label:
        return
    _stage_anchor(first, second, left, right, body)
    _independent_coordinates(first, second, left, right, body, label)
    coordinates = []
    for parts in (left, right):
        if parts.count(service) > 1:
            return
        remainder = [p for p in parts if p != service]
        when = _positions(body, ";".join(remainder))
        if not when or not label.isdisjoint(when):
            return
        if not any(c.isalpha() and i not in label and i not in when for i, c in enumerate(body)):
            return
        coordinates.append(remainder)
    # Compare the same literal coordinate even if one reader included
    # its preposition. A partial overlap is not a shared coordinate.
    if not any(
        a <= b or b <= a
        for x in coordinates[0]
        for y in coordinates[1]
        if (a := _positions(body, x)) and (b := _positions(body, y))
    ):
        return
    for scope, parts in zip((first, second), coordinates, strict=True):
        if not scope.grounded(body):
            scope.locator = ";".join(parts)


def direct_targets(agenda):
    """A pending question reserves its own target for explicit offer acceptance."""
    pending = [o for o in agenda.get("offers", ()) if o.get("action") == "cancel"]
    visits = agenda.get("visits") or []
    keys = {v["id"] for v in visits}
    if any(o.get("visit") not in keys or not o.get("id") for o in pending):
        return []
    return [v for v in visits if all(o["visit"] != v["id"] for o in pending)]


def available(agenda, *, free=False):
    identity = agenda.get("identity") or {}
    return (
        agenda.get("identified") is True
        and identity.get("source") == "linked_customer"
        and identity.get("full_name_on_file") is True
        and identity.get("name_required") is False
        and bool(agenda.get("today"))
        and bool(agenda.get("visits"))
        and (
            not any(o.get("action") == "cancel" for o in agenda.get("offers", []))
            or (free and bool(direct_targets(agenda)))
        )
    )


def extend(schema, payload, *, auditor=False):
    scope = Scope.model_json_schema()
    scope["required"] = list(scope["properties"])
    for field in [scope, *scope["properties"].values()]:
        field.pop("title", None)
        field.pop("default", None)
    # Ask both readers to separate a request for action from an inquiry.
    # The abstention branch has no executable fields and cannot validate as Scope.
    scope["properties"]["decision"]["enum"].remove("unclear")
    # Only the optional free protocol adds direct attendance to its private schema.
    scope["properties"]["decision"]["enum"].remove("confirm_my_presence_now")
    abstain = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"no_order": {"type": "string", "enum": ["information", "unclear", "other"]}},
        "required": ["no_order"],
    }
    field = {"anyOf": [scope, abstain]}
    schema["properties"] = {"cancel_scope": field, **schema["properties"]}
    payload["instructions"] += GUIDE + _LITERAL_ORDER + (REVIEW if auditor else AUTHOR)
    if not auditor:
        # Keep the full request for other operations and explicit constraints.
        short = {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                key: {"type": "string", "enum": [value]} if value else {"type": "null"}
                for key, value in _DIRECT.items()
            },
            "required": list(_DIRECT),
        }
        schema["properties"]["agenda"]["anyOf"].insert(0, short)


_DIRECT = dict(consent="customer", op="cancel", subject="self", condition=None)


def _scope(record, free):
    """Decode a model-selected tool. Never choose the stage on a reader's behalf."""
    implicit = False
    if free and isinstance(record, dict):
        parts = record.get("locator")
        if isinstance(parts, list):
            if not 1 <= len(parts) <= 16 or not all(
                isinstance(p, str) and p.strip() and ";" not in p for p in parts
            ):
                raise ValueError("invalid_locator")
            # Use the same ordered, non-overlapping literal proof as existing records.
            record = dict(record, locator=";".join(parts))
        decision = record.get("decision")
        if isinstance(decision, str) and decision.startswith(STAGE_PREFIX):
            service = decision.removeprefix(STAGE_PREFIX)
            if (
                not service
                or record.get("services") not in ([], [service])
                or record.get("order") != "customer"
            ):
                raise ValueError("conflicting_stage")
            implicit = not record.get("service_quotes")
            record = dict(
                record,
                decision="cancel_my_stage_now",
                services=[service],
                service_quotes=record.get("service_quotes") or [record.get("locator")],
            )
    scope = Scope.model_validate(record)
    scope._stage_from_locator = implicit
    scope._current_order = free and scope.order == "customer"
    return scope


def abstained(proposal, author):
    """A tool shortcut cannot supply a missing order or a missing target."""
    return (
        isinstance(author, dict)
        and set(author) == {"no_order"}
        and author["no_order"] in ("information", "unclear", "other")
        and (proposal == _DIRECT or proposal == dict(_DIRECT, op="confirm"))
    )


def expand(proposal, author, agenda, *, free=False):
    """Only expand the exact explicit short form. Never infer an operation or consent."""
    if not available(agenda, free=free) or not (
        proposal == _DIRECT or free and proposal == dict(_DIRECT, op="confirm")
    ):
        return proposal
    scope = _scope(author, free)
    return dict(
        proposal,
        visit=scope.visit,
        services=scope.services,
        day=scope.day,
        weekday=scope.weekday,
        start=scope.start,
        earliest=None,
        latest=None,
        departure=None,
        offsets=[],
        staff=[],
        offer=None,
    )


def lookup(job, author, vote, *, free=False):
    """A failed partial order cannot mint consent for cancelling the entire visit."""
    scopes = (author, vote.get("cancel_scope"))
    # A disputed execution is not a request for a whole-visit proposal.
    disputed = any(
        isinstance(s, dict)
        and (
            s.get("decision") == "cancel_my_stage_now"
            or (free and str(s.get("decision")).startswith(STAGE_PREFIX))
            or ("no_order" in s and (job.op == "cancel" or job.consent is not None))
        )
        for s in scopes
    )
    if free and (
        disputed
        or job.op == "confirm"
        or (
            job.op == "cancel"
            and not all(
                isinstance(s, dict)
                and s.get("decision") == "cancel_my_whole_visit_now"
                and s.get("visit") == job.visit
                for s in scopes
            )
        )
    ):
        # A disagreement over an operation is not proof that the appointment is
        # absent. Keep the scope visible but never produce a whole-visit offer.
        checked = job.model_copy(
            update=dict(op="check_" + job.op.removeprefix("check_"), consent=None)
        )
        checked._disputed_status = True
        return checked
    return job.model_copy(
        update=dict(op="check_cancel", consent=None, visit=None if disputed else job.visit)
    )


def review_check(job, agenda, author, *, free=False):
    """Route a conflicting tool choice to blind review before doing any lookup."""
    return (
        job.op == "check_cancel"
        and job.consent == "customer"
        and job.offer is None
        and job.subject == "self"
        and job.condition is None
        and isinstance(author, dict)
        and author.get("decision") == "cancel_my_whole_visit_now"
        and available(agenda, free=free)
    )


def authorize(plan, agenda, body, author, vote, *, free=False):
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
    current_holder = (
        free
        and job.name is not None
        and job._identity is None
        and any(
            e.kind == "introduction"
            and e.value_source == "customer"
            and e.value == job.name
            and e.quote == body
            for e in plan.events
        )
    )
    if (
        not available(agenda, free=free)
        or (free and not any(v["id"] == job.visit for v in direct_targets(agenda)))
        or not (job.op in {"cancel", "check_cancel"} or (free and job.op == "confirm"))
        or job.offer is not None
        or job.subject != "self"
        or job.condition is not None
        or (job.name is not None and not (named_holder or current_holder))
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
        first = _scope(author, free)
        second = _scope(vote.get("cancel_scope"), free)
        arrival = _arrival(job.start)
    except ValueError:
        return False
    if first.attendance != (job.op == "confirm") or first.attendance != second.attendance:
        return False
    first._stage_clock = second._stage_clock = free
    visits = agenda["visits"]
    if free and job.op != "check_cancel":
        if job.op == "cancel" and not (first.grounded(body) and second.grounded(body)):
            _separate_service(first, second, author, vote["cancel_scope"], body)
        if not (reconciled := _calendar_scope(first, second, visits, body)):
            return False
        first, second, shared = reconciled
    else:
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
        or not shared.accepts_start(target["stages"], arrival)
    ):
        return False
    services = shared.services if shared.partial else [s["id"] for s in target["stages"]]
    if job.services and job.services != services:
        return False
    if current_holder:
        shared._current_name = job.name
    # A cited intermediate stage was matched above. The status command
    # always binds the whole visit's clock, even when one stage is removed.
    if shared.partial and arrival is not None:
        arrival = target["stages"][0]["at"]
    job.op = "confirm" if shared.attendance else "cancel"
    job.services, job.start = list(services), arrival
    # The lock rechecks the least restrictive scope. Neither reading can
    # disambiguate a competing visit with a coordinate supplied by it alone.
    job._cancel = (agenda["today"], body, deepcopy(target), shared)
    return True
