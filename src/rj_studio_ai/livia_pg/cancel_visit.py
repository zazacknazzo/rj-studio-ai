"""An explicit, current order may identify a visit independently of a prior offer."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict

GUIDE = """
cancel_scope é null salvo ordem atual, explícita e incondicional da titular
para cancelar agora UMA visita inteira, identificada na própria entrada.
Julgue a mensagem até o fim. Pergunta, hipótese, fala citada, parte da visita,
troca, desistência da ordem ou dúvida não autorizam. A única visita na agenda
não identifica o alvo. Copie separadamente em order e locator os trechos
literais de customer que dão a ordem e identificam a visita. Em day, start e
services só registre o que ela indicou para identificar essa visita (data local,
chegada HH:MM, IDs dos serviços na ordem da visita). Omita o restante com
null ou []. Em visit use o id da visita correspondente em agenda.visits."""

AUTHOR = """
Nesse caso use cancel com visit, offer=null, consent=customer, condition=null.
Sem ordem específica use check_cancel para propor a ação, ou esclareça a dúvida."""

REVIEW = """
Identifique por conta própria a visita e a autorização em customer e agenda,
citando ambas. O alvo proposto está oculto. Só a coincidência das leituras
permite cancelar sem oferta. Com cancel_scope null só cabe esclarecer."""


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


class Scope(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    decision: Literal["cancel_my_whole_visit_now", "unclear"]
    order: str
    locator: str
    visit: str
    day: str | None
    start: Annotated[str | None, AfterValidator(_arrival)]
    services: list[str]

    def target(self, visits):
        # Apply *only* the customer-supplied coordinates before checking the ID.
        if not (self.day or self.start or self.services):
            return None
        matches = [
            v
            for v in visits
            if v.get("stages")
            and self.day in (None, v["day"])
            and self.start in (None, v["stages"][0]["at"])
            and set(self.services).issubset(s["id"] for s in v["stages"])
        ]
        if len(matches) != 1 or matches[0]["id"] != self.visit:
            return None
        # A partial service list can make two visits ambiguous, never select one.
        if self.services and self.services != [s["id"] for s in matches[0]["stages"]]:
            return None
        return matches[0]

    def grounded(self, body):
        order, locator = self.order.strip(), self.locator.strip()
        # A quote of the full instruction may contain the visit locator.
        # That locator alone, even with punctuation, cannot evidence an order.
        return (
            self.decision == "cancel_my_whole_visit_now"
            and bool(locator)
            and order in body
            and locator in body
            and order not in locator
            and any(c.isalpha() for c in order.replace(locator, ""))
        )

    def common(self, other):
        return self.model_copy(
            update=dict(
                day=self.day if self.day == other.day else None,
                start=self.start if self.start == other.start else None,
                services=self.services if self.services == other.services else [],
            )
        )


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
    for field in [scope, *scope["properties"].values()]:
        field.pop("title", None)
    field = {"anyOf": [scope, {"type": "null"}]}
    schema["properties"] = {"cancel_scope": field, **schema["properties"]}
    payload["instructions"] += GUIDE + (REVIEW if auditor else AUTHOR)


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
            and e.value_source in plan.refs
            and e.value_source not in (None, "customer")
            and e.value == job.name
            and {e.value_source, "identity_reference"}.intersection(vote["references"])
            for e in plan.events
        )
    )
    if (
        not available(agenda)
        or job.op != "cancel"
        or job.offer is not None
        or job.subject != "self"
        or job.condition is not None
        or (job.name is not None and not named_holder)
        or job.consent != body
        or ("customer" not in plan.refs and not named_holder)
        or not vote["approved"]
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
        not first.grounded(body)
        or not second.grounded(body)
        or job.visit != first.visit
        or not (target := first.target(visits))
        or second.target(visits) != target
        or shared.target(visits) != target
        or job.day not in (None, target["day"])
        or arrival not in (None, target["stages"][0]["at"])
    ):
        return False
    services = [s["id"] for s in target["stages"]]
    if job.services and job.services != services:
        return False
    job.services, job.start = services, arrival
    # The lock rechecks the least restrictive scope. Neither reading can
    # disambiguate a competing visit with a coordinate supplied by it alone.
    job._cancel = (agenda["today"], body, target, shared)
    return True
