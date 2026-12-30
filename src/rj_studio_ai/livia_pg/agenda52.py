"""Calendar tools for Architecture C. No utterance chooses a tool, slot or beneficiary here."""

import json
from datetime import date, datetime
from hashlib import sha256
from itertools import groupby, islice, product
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, PrivateAttr

from .agenda_chat import CaptureTurn, _bound
from .cancel_visit import Scope

WRITES = frozenset({"book", "reschedule", "cancel", "confirm"})
_SEARCH_BOUNDS = frozenset({"first_after", "last_of_day", "last_in_window", "last_regular_before"})


def _conflicts(events, op, services, *, previous=False):
    """Never put a withdrawn item back into the same person's order.

    Both request modes use published service IDs and service:variant IDs.
    A parent ID covers its variants. Distinct variants may replace each other.
    """
    if op not in {"book", "reschedule", "confirm", "check_request"}:
        return False
    for event in events:
        if event.subject != "self" or event.condition is not None:
            continue
        key = event.service
        overlaps = key is None or any(
            item == key or item.partition(":")[0] == key or key.partition(":")[0] == item
            for item in services
        )
        if event.kind in {"withdraw", "supersede"} and overlaps:
            return True
        if previous and event.kind == "replace" and not overlaps:
            return True
    return False


def validate_scope(events, op, services):
    if _conflicts(events, op, services):
        raise ValueError("scope_conflict")


def _continuable(entry, events):
    option = entry["public"]
    return option.get("subject") == "other" or not _conflicts(
        events, option["action"], [stage["id"] for stage in option["stages"]], previous=True
    )


class Request(BaseModel):
    # Only the reviewed server plan can carry this binding. Never part of the wire.
    _identity: tuple[str, str | None, str, datetime] | None = PrivateAttr(default=None)
    _selection: dict | None = PrivateAttr(default=None)
    _reminder: dict | None = PrivateAttr(default=None)
    _cancel: tuple[str, str, dict, Scope] | None = PrivateAttr(default=None)
    _disputed_status: bool = PrivateAttr(default=False)
    _nearby: bool = PrivateAttr(default=False)
    model_config = ConfigDict(strict=True, extra="forbid")

    op: Literal[
        "slots", "list", "check_cancel", "check_confirm", "book", "reschedule", "cancel", "confirm"
    ]
    subject: Literal["self", "other", "unknown"]
    services: list[str]
    day: str | None
    weekday: int | None
    start: str | None
    earliest: str | None
    latest: str | None
    departure: str | None
    strict_departure: bool = False  # Older recorded searches used inclusive bounds.
    staff: list[str | None]
    offsets: list[int]
    visit: str | None
    offer: str | None
    name: str | None
    consent: str | None
    condition: str | None


PERIOD_GUIDE = """Considere primeiro os limites da cliente, mesmo fora da grade.
Para referências ao expediente, use os horários publicados. Depois do almoço
considere a retomada após o intervalo. Só para períodos genéricos use a
grade de 15 minutos. Manhã é antes do meio-dia, até 11:45 (latest), e
a tarde começa às 12:00 (earliest). Ambos os limites são inclusivos."""


_SEARCH_GUIDE = f"""
Agenda própria. list consulta visitas da titular. slots pesquisa a composição
inteira, services em ordem, day local AAAA-MM-DD, weekday se citado (segunda 1
a domingo 7). Em HH:MM, start é o início preferido, earliest/latest limitam
o início e departure limita o fim. Sair até a hora indicada pela cliente
permite terminar nessa hora (strict_departure=false). Só use true se terminar
no limite já for tarde. Sem prazo, use departure=null e strict_departure=false.
staff traz IDs por serviço ou null por item.
Para serviços em sequência, offsets=[] deixa a Agenda calcular os inícios
pela duração real. Para sobrepor ou espaçar, indique os minutos desde o início.
A consulta registra os itens no CRM e retorna uma amostra, sem reservar.
Para buscar o último início, deixe start vazio.
{PERIOD_GUIDE}
Última vaga do dia exige slots sem start e prova last_of_day=true."""

_RECEIPT_GUIDE = """
Preferência ou consulta não basta. Só recibo comprova execução. IDs são privados."""

GUIDE = (
    _SEARCH_GUIDE
    + """
Reservar, remarcar ou confirmar presença exige opção inteira entregue e autorizada."""
    + _RECEIPT_GUIDE
)

FREE_GUIDE = (
    _SEARCH_GUIDE
    + """
Reservar ou remarcar exige opção inteira entregue e autorizada."""
    + _RECEIPT_GUIDE
)

VISIT_GUIDE = """
visits mostra o estado atual, sem provar autoria. Para remarcar, slots com visit=id.
Uma oferta book pode trazer move_visits, as visitas compatíveis com esse horário.
Decida pela conversa. Se a titular autorizou a troca, use reschedule com offer
e o visit escolhido entre elas. Se quer outra reserva, use book sem visit.
Para propor cancelamento ou presença use check_cancel ou check_confirm com visit.
Cancelar a visita, mesmo sem remarcar, não implica desistir do serviço
(withdraw). Registre separadamente qualquer recusa de contato (refuse).
A consulta preserva a visita. Se a opção entregue já foi aceita, conclua sem nova busca."""

VISIT_SCOPE = """
Compare o pedido original, a oferta entregue e o turno atual inteiro.
A cliente reserva UMA visita com vários serviços. A hora que acompanha
o conjunto identifica a visita (arrival), mesmo repetida no aceite.
Os inícios de stages são a organização interna desse mesmo compromisso.
Preserve a sequência combinada. Só atribua uma mudança à cliente se
ela trouxer informação que difere da proposta. Respeite essa mudança.
Uma preferência sem autorização não basta. Esclareça dúvidas reais."""

VISIT_EXAMPLES = """
Exemplo de interpretação, sem modelo de resposta. A cliente pediu uma
escova e depois maquiagem. Foi oferecida uma visita às 9h, com a maquiagem
às 10h. A pergunta era se queria reservar essa visita.
• “Sim” seguido de “reserva as duas às 9h” aceita exatamente essa proposta.
  ordered_visit, whole_visit, change_quote null, accepts. A cliente nomeia
  o conjunto pela chegada, como em “fecho as duas pras nove”. Continua
  valendo a maquiagem às 10h. Não há ressalva ou motivo para reconfirmar.
• “Mas preciso fazer as duas ao mesmo tempo” altera a sequência.
  changes, com a condição expressa. Não reserve a proposta anterior.
Julgue o diálogo real pelo sentido, inclusive ressalvas ou correções."""

OFFER_GUIDE = """
offers contém opções vigentes. first_after prova a primeira após essa hora.
Outro início exige slots com start e os limites do pedido, offer e consent
nulos, shown=[] e message vazia. Vincule finish ao pedido só com exact=true.
last_shown e prior_display identificam opções. Priorize o aceite inequívoco
sem reconfirmar. Use offer=id, services=[], condition=null, consent=customer.
Uma operação por vez. Identifique outro pedido pendente pelo serviço,
sem citar datas ou horas dele. Não prometa consultas ou retornos automáticos.
name_required=false dispensa nome. Em pending_name conclua ao receber a
identificação se a escolha continuar válida."""


def bind_identity(proof, events, reference=None):
    """A valid self-introduction can accompany a search before CRM reconciliation."""
    from . import crm52

    if proof.get("kind") == "options" and proof.get("needs_name"):
        names = {e.value for e in events if crm52.named(e, reference)}
        if len(names) == 1:
            proof.update(
                needs_name=False,
                identity_source=reference["source"] if reference else "current_introduction",
            )
    return proof


def _ref(item):
    return sha256(f"{item['id']}:{item['version']}".encode()).hexdigest()[:12]


def _charges(visit):
    return [dict(service=i["service"], cents=i.get("cents")) for i in visit["items"]]


def _clock(value):
    return f"{value // 60:02}:{value % 60:02}"


def _minute(value):
    if value is None:
        return None
    hours, minutes = map(int, value.split(":"))
    minute = hours * 60 + minutes
    if not (0 <= hours < 24 and 0 <= minutes < 60 and value == _clock(minute)):
        raise ValueError("invalid_clock")
    return minute


def _can_move(visit, command):
    """Preserve the same owner, ordered stages, team and relative times as slots(visit)."""

    def composition(items):
        start = items[0]["start"]
        return [(i["service"], i["staff"], i["start"] - start) for i in items]

    return (
        command["op"] == "visit"
        and not command.get("id")
        and command.get("customer") == visit["customer"]
        and (command["day"], command["items"][0]["start"]) != (visit["day"], visit["start"])
        and composition(command["items"]) == composition(visit["items"])
    )


def _move_option(request, offer):
    """Project only a move explicitly selected from the delivered versioned choices."""
    if (
        request.op == "reschedule"
        and request.subject == offer.get("subject") == "self"
        and offer.get("action") == "book"
        and request.visit
        and request.visit in offer.get("move_visits", ())
    ):
        return dict(offer, action=request.op, visit=request.visit)


def bind_offer(request, calendar):
    """Expand only omitted coordinates of a delivered choice before plan review.

    Keep every explicit constraint, identity and consent untouched. The write
    still resolves the original command from the locked delivery journal.
    """
    if request.op not in WRITES or not request.offer or request.subject != "self":
        return
    matches = [o for o in calendar.get("offers", []) if o.get("id") == request.offer]
    if len(matches) != 1:
        return
    offer = matches[0]
    if move := _move_option(request, offer):
        if not any(v["id"] == request.visit for v in calendar.get("visits", ())):
            return
        offer = move
    if offer.get("action") != request.op or offer.get("subject") == "other":
        return
    stages = offer.get("stages") or []
    if not request.services and stages and all(stage.get("id") for stage in stages):
        request.services = [stage["id"] for stage in stages]
    if day := offer.get("day"):
        if request.day is None:
            request.day = day
        if request.weekday is None:
            request.weekday = date.fromisoformat(day).isoweekday()
    if stages and request.start is None:
        request.start = stages[0].get("at")
    if request.visit is None:
        request.visit = offer.get("visit")
    if stages and not request.offsets and all(stage.get("at") for stage in stages):
        origin = _minute(stages[0]["at"])
        request.offsets = [_minute(stage["at"]) - origin for stage in stages]
    # Previously delivered choices may predate public staff references.
    # Never infer one from a display name.
    if (
        stages
        and len(request.staff) in (0, len(stages))
        and all(stage.get("staff") for stage in stages)
    ):
        request.staff = [
            stage["staff"] if selected is None else selected
            for stage, selected in zip(stages, request.staff or [None] * len(stages), strict=True)
        ]
    return offer


def _validate_day(request, today):
    if request.day is None:
        return None
    value = date.fromisoformat(request.day)
    if value.isoformat() != request.day or value.year >= 9999:
        raise ValueError("invalid_day")
    if request.weekday is not None and value.isoweekday() != request.weekday:
        return dict(kind="calendar_conflict", day=request.day, weekday=value.isoweekday())
    if request.day < today:
        return dict(kind="past", day=request.day, today=today)
    return None


def _last_finish(request):
    """The author interprets the boundary. Compute on the agenda's minute grid."""
    deadline = _minute(request.departure)
    if request.strict_departure:
        if deadline is None:
            raise ValueError("missing_deadline")
        return deadline - 1
    return deadline


def _matches_time(request, option):
    """An explicit coordinate constrains the whole visit, including a status check."""
    when = option["day"]
    start = _minute(option["stages"][0]["at"])
    weekday = date.fromisoformat(when).isoweekday()
    try:
        last_finish = _last_finish(request)
        return not (
            request.day not in (None, when)
            or request.weekday not in (None, weekday)
            or _minute(request.start) not in (None, start)
            or request.earliest is not None
            and _minute(request.earliest) > start
            or request.latest is not None
            and _minute(request.latest) < start
            or last_finish is not None
            and (not option.get("finish") or _minute(option["finish"]) > last_finish)
            or request.offsets
            and request.offsets != [_minute(stage["at"]) - start for stage in option["stages"]]
        )
    except ValueError:
        return False


def _matches_staff(request, staff):
    return not request.staff or (
        len(staff) == len(request.staff)
        and all(
            wanted is None or wanted == actual
            for wanted, actual in zip(request.staff, staff, strict=True)
        )
    )


def _spread(results):
    """Prefer earlier dates. For each date span the available arrival times."""
    selected = []
    for _, rows in groupby(sorted(results, key=lambda r: r[:2]), key=lambda r: r[0]):
        times = [next(group) for _, group in groupby(rows, key=lambda r: r[1])]
        room = 3 - len(selected)
        if len(times) <= room:
            selected.extend(times)
        else:
            selected.append(times[0])
            if room == 3:
                middle = (times[0][1] + times[-1][1]) / 2
                selected.append(min(times[1:-1], key=lambda r: abs(r[1] - middle)))
            if room >= 2:
                selected.append(times[-1])
        if len(selected) == 3:
            break
    return selected


def unavailable_offers(delivered, offered):
    """Show a change in availability without giving the author a stale command or ID."""
    return [
        dict(day=slot["day"], arrival=slot["arrival"], services=[s["id"] for s in slot["stages"]])
        for key, entry in delivered.items()
        if key not in offered
        and (slot := entry["public"]).get("subject") == "self"
        and slot.get("action") in {"book", "reschedule"}
    ]


def _nearby_probe(ceiling, team, items):
    """Sample up to three regular starts near a deadline. Only slots proves availability."""
    breaks = []
    for (staff, duration), item in zip(team, items, strict=True):
        offset = item["start"]
        ceiling = min(ceiling, staff["end"] - duration - offset)
        # Translate each stage's pause back to the arrival of the whole visit.
        breaks.extend(
            (b["end"] - offset, b["start"] - duration - offset) for b in staff.get("breaks", ())
        )
    for after, before in sorted(breaks, reverse=True):
        if ceiling < after:
            ceiling = min(ceiling, before)
    return ceiling // 15 * 15 - 30


def _arrival_ceilings(request, candidates):
    """An upper bound per worker, before checking bookings and blocks."""
    if request.latest and request.start:
        return {}
    weekday = date.fromisoformat(request.day).isoweekday()
    latest = _minute(request.latest)
    ceilings = {}
    for staff, duration in candidates:
        if "days" not in staff or "end" not in staff:
            return {}
        if weekday not in staff["days"]:
            continue
        at = staff["end"] - duration
        if latest is not None:
            at = min(at, latest)
            # If starting after a break is impossible, the whole service must
            # finish before it. Work backwards through any shorter gaps.
            for pause in sorted(staff.get("breaks", ()), key=lambda b: b["start"], reverse=True):
                if at >= pause["end"]:
                    break
                at = min(at, pause["start"] - duration)
        if at >= staff.get("start", 0):
            ceilings[staff["id"]] = at
    return ceilings


def _search_bounds(request, options, ceilings, today, now):
    """Certify only bounds reached by a verified opening on the requested day."""
    # The first opening for each professional precedes any sampled later ones.
    # A late miss can fall back to earlier options or to a different day.
    first = options[0]
    lower = request.start or request.earliest
    if (
        lower
        and (request.day, _minute(lower)) > (today, now)
        and first["day"] == request.day
        and first["arrival"] > lower
        and not first.get("move_visits")
    ):
        first["first_after"] = lower

    _last_bound(request, options, ceilings)


def _last_bound(request, options, ceilings):
    # Only a verified opening reaching the ceiling across the whole team
    # proves maximality. A busy ceiling leaves the actual last slot unknown.
    ceiling = max(ceilings.values(), default=None)
    for option in options:
        if (
            option["day"] == request.day
            and _minute(option["arrival"]) == ceiling
            and not option.get("move_visits")
        ):
            if request.latest:
                option["last_in_window"] = request.latest
                # Between an inclusive bound and the next grid point there
                # is no other regular start. This says nothing about walk-ins.
                exclusive = (_minute(request.latest) // 15 + 1) * 15
                if ceiling % 15 == 0 and exclusive < 1440:
                    option["last_regular_before"] = _clock(exclusive)
            else:
                option["last_of_day"] = True


class _Calendar(CaptureTurn):
    """Reuse ownership, delivery, receipt and agenda transactions. Never call consult()."""

    def context(self):
        """Recheck the actual delivery before an uninterrupted chain of supersessions."""
        self.unanswered = []
        state, expires = super().context()
        if state or not getattr(self.store, "channel", None):
            return state, expires
        anchor = self.inbound
        stamps = []
        # Each link was recorded under a still-owned lease, before any tool effect.
        # A missing link, handback, expired offer or independent turn ends the chain.
        for _ in range(8):
            link = self.db.execute(
                """SELECT d.inbound,m.created_at::timestamptz
                FROM messages n JOIN messages m ON m.conversation_id=n.conversation_id
                JOIN agenda_dialog d ON d.inbound=m.id
                JOIN message_processing p ON p.inbound_message_id=m.id
                JOIN message_processing q ON q.inbound_message_id=n.id
                WHERE n.id=? AND m.id<n.id AND n.provider='ycloud'
                AND d.control=? AND d.published=? AND d.expires>clock_timestamp()
                AND d.state->>'interrupted_by'=n.id::text AND d.state->>'subject_id'=?
                AND p.state='suppressed' AND p.automation_revision=q.automation_revision
                AND NOT EXISTS (SELECT 1 FROM messages o WHERE o.in_reply_to_message_id=m.id)
                ORDER BY m.id DESC LIMIT 1""",
                (anchor, self.store.revision, self.store.profile.version, self.person),
            ).fetchone()
            if not link:
                break
            anchor, stamp = link
            stamps.append(stamp)
            state, expires = self._previous_delivery(anchor)
            if state:
                if not state.get("options52") or state.get("receipt"):
                    break
                self.unanswered = list(reversed(stamps))
                return state, expires
        return {}, None

    def retry(self, action, alternatives):
        # An unverified alternative is not an offer. A subsequent slots call binds a new one.
        return dict(kind="conflict", alternatives=[])

    def declared(self):
        if self.customer:
            return self.customer["name"]
        from . import crm, crm52

        value = crm.declared_name(self.db, self.opaque)
        return value if crm52.valid_name(value) else None

    def versions(self, commands):
        # A status change also depends on the people identified in a visit.
        ids = {cmd["id"] for cmd in commands if cmd["op"] == "status"}
        return super().versions([*commands, *(v for v in self.future if v["id"] in ids)])

    def _stages(self, items):
        staff = {s["id"]: s for s in self.view["staff"]}
        names = {s["id"]: s["name"] for s in self.view["services"]}
        return [
            dict(
                id=item["service"],
                service=item.get("name") or names[item["service"]],
                at=_clock(item["start"]),
                professional=staff[item["staff"]]["name"],
                staff=_ref(staff[item["staff"]]),
            )
            for item in items
        ]

    def visits(self):
        return [
            dict(
                id=_ref(v),
                day=v["day"],
                stages=self._stages(v["items"]),
                finish=_clock(v["end"]),
                status=v["status"],
            )
            for v in self.future
        ]

    def make_receipt(self, current, completed):
        receipt = super().make_receipt(current, completed)
        if completed == "reschedule":
            # Only the immediately preceding, owner-scoped version proves a transfer.
            for old in self.future:
                if (
                    old["id"] == current["id"]
                    and old["version"] + 1 == current["version"]
                    and (old["day"], old["start"]) != (current["day"], current["start"])
                ):
                    receipt["replaced_slot"] = dict(
                        day=old["day"], start=_clock(old["start"]), finish=_clock(old["end"])
                    )
                    break
        return receipt

    def details(self, visit):
        return dict(super().details(visit), status=visit["status"], finish=_clock(visit["end"]))

    def proof(self, receipt):
        proof = super().proof(receipt)
        if proof.get("completed") == "cancel" and "removed_stage" in receipt:
            visit = next(v for v in self.view["visits"] if v["id"] == receipt["id"])
            stages = self._stages(visit["items"])
            if proof["cancelled"] or stages != receipt["remaining_stages"]:
                return dict(kind="expired")
            proof.update(removed_stage=receipt["removed_stage"], remaining_stages=stages)
        if proof.get("completed") == "reschedule":
            if "replaced_slot" in receipt:
                proof["replaced_slot"] = receipt["replaced_slot"]
            # super().proof already required this exact owner and version.
            visit = next(v for v in self.view["visits"] if v["id"] == receipt["id"])
            proof["charges"] = _charges(visit)
        return proof

    def valid(self, state):
        if self.person != state.get("subject_id") or state.get("owner") != self.owner():
            return {}
        entries = state.get("options52") or {}
        commands = [entry["command"] for entry in entries.values()]
        if not commands or state.get("versions") != self.versions(commands):
            return {}

        def current(entry):
            # A changed visit loses its transfer option, not the independent opening.
            option = entry["public"]
            # A rechecked slot alone cannot prove its order across the team.
            if (
                not _SEARCH_BOUNDS.isdisjoint(option)
                and entry.get("verified") != self.view["revision"]
            ):
                option = {k: v for k, v in option.items() if k not in _SEARCH_BOUNDS}
                entry = dict(entry, public=option)
            if not (moves := option.get("move_visits")):
                return entry
            live = {_ref(v) for v in self.future}
            return dict(entry, public=dict(option, move_visits=[m for m in moves if m in live]))

        return {
            key: current(entry)
            for key, entry in entries.items()
            if (
                not entry["command"].get("id")
                or any(
                    v["id"] == entry["command"]["id"]
                    and v["version"] == entry["command"]["version"]
                    for v in self.future
                )
            )
            and (entry["public"]["day"], _minute(entry["public"]["stages"][0]["at"]))
            > (self.today, self.view["now"])
        }

    def delivered(self):
        valid = self.valid(self.previous)
        shown = self.previous.get("shown") or []
        retained = self.previous.get("retained") or []
        delivered = set(shown) | set(retained)
        # JSONB object order does not carry the order presented to the customer.
        keys = self.previous.get("offer_order") or [*shown, *retained]
        return {key: valid[key] for key in keys if key in delivered and key in valid}

    def available(self, entries):
        """An old offer can identify a choice even after somebody takes its slot.

        Recheck the exact composition before showing it again. Keep the original
        delivery record for commit, which can return fresh alternatives on a race.
        """
        result = {}
        for key, entry in entries.items():
            command = entry["command"]
            if command["op"] == "visit" and entry.get("verified") != self.view["revision"]:
                slot = dict(day=command["day"], start=command["items"][0]["start"])
                if slot not in self.slots(command):
                    continue
                entry = dict(entry, verified=self.view["revision"])
            result[key] = entry
        return result

    def team(self):
        catalog = {s["id"] for s in self.view["services"]}
        return [
            dict(
                id=_ref(s),
                name=s["name"],
                minutes={
                    k["service"]: k["minutes"] for k in s["skills"] if k["service"] in catalog
                },
            )
            for s in self.view["staff"]
        ]

    def team_weekdays(self):
        return sorted({d for s in self.view["staff"] for d in s.get("days", ())})

    def last_operation(self):
        """A finished effect survives a handback. Never restore the offer or its consent."""
        if not self.customer or self.person != self.customer["id"]:
            return None
        row = self.db.execute(
            """
            SELECT d.state->'receipt', d.state->'owner',
            EXISTS (SELECT 1 FROM messages o JOIN outbound_deliveries a
                ON a.outbound_message_id=o.id
                WHERE o.in_reply_to_message_id=d.inbound AND a.status_conflict=0
                AND a.state IN ('accepted','sent','delivered','read'))
            ,(SELECT p.details::jsonb->>'receipt_reported' FROM private_turns p
              WHERE p.inbound=d.inbound), d.inbound
            FROM crm_turns t JOIN agenda_dialog d ON d.inbound=t.inbound
            WHERE t.conversation=? AND t.customer=? AND t.inbound<?
            AND d.published=? AND d.state->'receipt' IS NOT NULL
            AND t.received>clock_timestamp()-interval '24 hours'
            ORDER BY t.inbound DESC LIMIT 1""",
            (self.opaque, self.person, self.inbound, self.store.profile.version),
        ).fetchone()
        if not row or row[1] != self.owner():
            return None
        proof = self.proof(row[0])
        if proof.get("kind") != "receipt":
            return None
        from .team_review import recovery_deliveries

        self.receipt_origin = row[4]
        reported = row[2] and row[3] == "true"
        if not reported:
            recovered = recovery_deliveries(self.db, self.receipt_origin, self.inbound)
            reported = recovered.get(self.receipt_origin) == "reported"
        keys = (
            "completed",
            "visit",
            "slot",
            "cancelled",
            "status",
            "finish",
            "replaced_slot",
            "removed_stage",
            "remaining_stages",
        )
        return dict(
            **{key: proof[key] for key in keys if key in proof},
            delivery_confirmed=row[2] or reported,
            receipt_reported=reported,
        )

    def prior_display(self, offered):
        # Never turn the remainder of a partially withdrawn set into a singleton.
        prior = self.previous.get("shown") or self.previous.get("prior_display") or []
        return prior if all(key in offered for key in prior) else []

    def public(self):
        from . import crm52, free_facts

        delivered = self.delivered()
        offered = self.available(delivered)
        name = self.declared()
        recovery = {}
        if changed := unavailable_offers(delivered, offered):
            recovery["unavailable_offers"] = changed
        if margins := free_facts.offer_margins(offered):
            recovery["original_offer_limits"] = margins
        shown = self.previous.get("shown") or []
        if receipt := self.last_operation():
            recovery["last_operation"] = receipt
        return dict(
            **recovery,
            **free_facts.schedule(self.view, self.future),
            today=self.today,
            weekday=date.fromisoformat(self.today).isoweekday(),
            now=_clock(self.view["now"]),
            identified=bool(name),
            identity=dict(
                full_name_on_file=crm52.valid_name(name),
                name_required=not bool(name),
                source="linked_customer" if self.customer else "declared_contact" if name else None,
            ),
            team=self.team(),
            team_weekdays=self.team_weekdays(),
            visits=self.visits(),
            offers=[entry["public"] for entry in offered.values()],
            prior_display=([] if self.previous.get("shown") else self.prior_display(offered)),
            last_shown=shown if all(key in offered for key in shown) else [],
            pending_name=next((key for key, e in offered.items() if e.get("pending_name")), None),
            retained=bool(self.previous.get("retained")),
        )

    def keep(self, proof, entries, *, renew=False, shown=None, retained=None):
        return self.remember(
            proof,
            continue_offer=not renew,
            subject_id=self.person,
            options52=entries,
            shown=shown or [],
            retained=retained or [],
            offer_order=list(entries) if retained else [],
            prior_display=(
                self.prior_display(entries) if retained and not shown and not renew else []
            ),
            versions=self.versions([entry["command"] for entry in entries.values()]),
        )

    def _status_entry(self, target, action, key):
        cmd = dict(
            op="status",
            id=target["id"],
            version=target["version"],
            status="cancelled" if action == "cancel" else "confirmed",
        )
        option = dict(
            id=key,
            action=action,
            visit=_ref(target),
            day=target["day"],
            finish=_clock(target["end"]),
            stages=self._stages(target["items"]),
        )
        return dict(public=option, command=cmd)

    def read(self, request):
        if request.op == "list":
            if request.subject != "self":
                return dict(kind="restricted")
            proof = dict(
                kind="list",
                visits=self.visits(),
                visit_charges={_ref(v): _charges(v) for v in self.future},
            )
            # Reading existing visits is not a new availability search.
            available = self.available(self.delivered())
            if available:
                return self.keep(proof, available, retained=list(available))
            return self.remember(proof)
        checking = request.op in {"check_confirm", "check_cancel"}

        def reject(proof):
            # A failed status lookup must not silently retain an older choice.
            return self.remember(proof) if checking else proof

        if checking and request._disputed_status:
            return reject(dict(kind="scope", requires_clarification=True))
        target = None
        if request.visit is not None:
            if request.subject != "self":
                return reject(dict(kind="restricted"))
            target = next((v for v in self.future if _ref(v) == request.visit), None)
            if not target:
                return reject(dict(kind="expired"))
            actual = [i["service"] for i in target["items"]]
            if request.services and request.services != actual:
                return reject(dict(kind="scope", services=actual))
        if checking:
            if not target:
                return reject(dict(kind="missing_visit"))
            action = "cancel" if request.op == "check_cancel" else "confirm"
            entry = self._status_entry(target, action, uuid4().hex[:12])
            option = entry["public"]
            if not _matches_time(request, option) or not _matches_staff(
                request, [stage["staff"] for stage in option["stages"]]
            ):
                return reject(dict(kind="scope"))
            entries = {option["id"]: entry}
            return self.keep(
                dict(kind="check", options=[option], requires_acceptance=True), entries, renew=True
            )
        if not request.day:
            return dict(kind="missing_day")
        if error := _validate_day(request, self.today):
            return error
        return self.search(request, target)

    def search(self, request, target):
        services = [i["service"] for i in target["items"]] if target else request.services
        catalog = {s["id"] for s in self.view["services"]}
        if not 1 <= len(services) <= 20 or any(k not in catalog for k in services):
            return dict(kind="unbound_catalog")
        priority = request.staff or [None] * len(services)
        offsets = request.offsets
        # A pair has one relative start. Accept that interval alone when
        # consulting availability. Never adjust a move or a booked itinerary.
        if not target and len(services) == 2 and len(offsets) == 1 and offsets[0] > 0:
            offsets = [0, offsets[0]]
        if len(priority) != len(services) or (
            offsets
            and (len(offsets) != len(services) or offsets[0] != 0 or sorted(offsets) != offsets)
        ):
            return dict(kind="invalid_composition")
        if target:
            # A move cannot silently replace one professional, stage or beneficiary.
            expected = [i["start"] - target["start"] for i in target["items"]]
            if offsets and expected != offsets:
                return dict(kind="scope")
            offsets = expected
        start = _minute(request.start)
        earliest = _minute(request.earliest) or 0
        latest = _minute(request.latest)
        departure = _last_finish(request)
        nearby = request._nearby and start is not None and departure is not None
        end = latest if latest is not None else 1439
        if earliest > end or start is not None and not earliest <= start <= end:
            return dict(kind="calendar_conflict")
        origin = start if start is not None else earliest
        if start is not None and (request.day, start) <= (self.today, self.view["now"]):
            return dict(kind="past", today=self.today, now=_clock(self.view["now"]))
        teams = []
        for n, (service, wanted) in enumerate(zip(services, priority, strict=True)):
            candidates = [
                (s, k["minutes"])
                for s in self.view["staff"]
                if (wanted is None or wanted == _ref(s))
                and (not target or target["items"][n]["staff"] == s["id"])
                for k in s["skills"]
                if k["service"] == service
            ]
            if not candidates:
                return dict(kind="unbound_staff", service=service)
            teams.append(candidates)
        check_order = (
            len(services) == 1
            and request.subject == "self"
            and not target
            and priority == [None]
            and departure is None
        )
        ceilings = _arrival_ceilings(request, teams[0]) if check_order else {}
        # A filtered search still proves maximality when it attains the
        # absolute upper bound across *all* qualified staff, ignoring the
        # narrower filter. It cannot establish the first available start.
        absolute = {}
        if (
            not check_order
            and request.latest
            and not request.start
            and len(services) == 1
            # Public availability does not require identifying the visitor.
            # Preserve the original subject for the separate write check.
            and request.subject in {"self", "unknown"}
            and not target
        ):
            eligible = [
                (s, k["minutes"])
                for s in self.view["staff"]
                for k in s["skills"]
                if k["service"] == services[0]
            ]
            absolute = _arrival_ceilings(request, eligible)
        results = []
        # Bound combinations, not meanings. Every candidate passes the human booking engine.
        truncated = False
        skipped = False
        for n, team in enumerate(islice(product(*teams), 49)):
            if n == 48:
                truncated = True
                break
            items = []
            elapsed = 0
            for j, (staff, duration) in enumerate(team):
                offset = offsets[j] if offsets else elapsed
                items.append(dict(service=services[j], start=offset, staff=staff["id"]))
                elapsed = max(elapsed, offset + duration)
            if earliest + elapsed > 1440:
                continue
            initial = origin if origin + elapsed <= 1440 else earliest
            command = dict(
                op="visit",
                day=request.day,
                status="confirmed",
                publication=self.store.profile.version,
                items=[dict(i, start=i["start"] + initial) for i in items],
            )
            if self.customer and request.subject == "self":
                command.update(customer=self.customer["id"])
            if target:
                command.update(id=target["id"], version=target["version"], sender=target["sender"])
            try:
                slots = self.slots(command)
                if start is None and slots and slots[0]["day"] == request.day:
                    # The booking engine returns only its first five openings.
                    # Probe later arrivals with the same composition and authority.
                    last = min(
                        end,
                        (departure if departure is not None else 1440) - elapsed,
                        *(
                            s["end"] - duration - item["start"]
                            for (s, duration), item in zip(team, items, strict=True)
                        ),
                    )
                    if latest is not None and ceilings:
                        last = ceilings.get(items[0]["staff"], last)
                    if request.strict_departure:
                        # A strict bound is not a request to arrive at xx:59.
                        # Probe the normal grid. Keep any actual off-grid opening.
                        last -= last % 15
                    first = slots[0]["start"]
                    middle = ((first + last + 15) // 30) * 15
                    for probe in (middle, last):
                        if first < probe <= last and not any(
                            s["day"] == request.day and s["start"] == probe for s in slots
                        ):
                            later = dict(
                                command, items=[dict(i, start=i["start"] + probe) for i in items]
                            )
                            slots.extend(s for s in self.slots(later) if s["day"] == request.day)
                if initial > earliest and not any(
                    s["day"] == request.day
                    and s["start"] <= end
                    and (departure is None or s["start"] + elapsed <= departure)
                    for s in slots
                ):
                    # A late exact request can have earlier alternatives within the
                    # requested window. Search there before offering another date.
                    probes = [earliest]
                    if nearby:
                        # The engine returns only five openings from each probe.
                        # Sample the grid near the requested time before falling
                        # back to the first openings of the day.
                        probe = _nearby_probe(min(initial - 1, departure - elapsed), team, items)
                        if probe > earliest:
                            probes.insert(0, probe)
                    for probe in probes:
                        earlier = dict(
                            command, items=[dict(i, start=i["start"] + probe) for i in items]
                        )
                        options = [
                            s
                            for s in self.slots(earlier)
                            if s["day"] == request.day
                            and s["start"] <= end
                            and (departure is None or s["start"] + elapsed <= departure)
                        ]
                        if options:
                            slots.extend(options)
                            break
            except HTTPException as exc:
                if not offsets or exc.status_code != 422:
                    raise
                skipped = True
                continue
            for slot in slots:
                at = slot["start"]
                if not earliest <= at <= end or (
                    departure is not None and at + elapsed > departure
                ):
                    continue
                choice = dict(
                    command,
                    day=slot["day"],
                    items=[dict(i, start=i["start"] + at) for i in items],
                )
                results.append((slot["day"], at, choice, elapsed))
        exact = [r for r in results if r[:2] == (request.day, start)]
        if start is None:
            chosen = _spread(results)
        elif nearby and not exact:
            ranked = sorted(results, key=lambda r: (r[0], abs(r[1] - start), r[1]))
            chosen = [next(group) for _, group in groupby(ranked, key=lambda r: r[:2])][:3]
        else:
            chosen = sorted(exact or results, key=lambda r: r[:2])[:3]
        options, entries = [], {}
        for day, at, choice, minutes in chosen:
            option = dict(
                id=uuid4().hex[:12],
                day=day,
                action="reschedule" if target else "book",
                arrival=_clock(at),
                finish=_clock(at + minutes),
                stages=self._stages(choice["items"]),
                subject=request.subject,
            )
            if target:
                option.update(visit=_ref(target))
            elif request.subject == "self":
                # A general search can still support a later explicit choice to move.
                # Freeze eligibility at delivery. Never pick a visit for the customer.
                matches = [_ref(v) for v in self.future if _can_move(v, choice)]
                if matches:
                    option["move_visits"] = matches
            options.append(option)
            entries[option["id"]] = dict(
                public=option,
                command=choice,
                verified=self.view["revision"],
                window={
                    k: getattr(request, k)
                    for k in ("earliest", "latest", "departure", "strict_departure")
                },
            )
        if options and not truncated and not skipped:
            if check_order:
                _search_bounds(request, options, ceilings, self.today, self.view["now"])
            elif absolute:
                _last_bound(request, options, absolute)
        proof = dict(
            kind="options",
            requested_day=request.day,
            exact=bool(exact) if start is not None else None,
            options=options,
            requested_start=request.start,
            exhaustive_day=False,
            team_search_truncated=truncated,
            needs_name=not self.declared(),
        )
        limits = {
            k: getattr(request, k)
            for k in ("earliest", "latest", "departure", "strict_departure")
            if getattr(request, k)
        }
        if limits:
            proof["search_limits"] = limits
        return self.keep(proof, entries, renew=True)

    def _cancel_stage(self, target, service):
        """Persist an exact subtraction and its two-sided receipt in this transaction."""
        from .agenda_rules import window

        removed = [i for i in target["items"] if i["service"] == service]
        kept = [i for i in target["items"] if i["service"] != service]
        if len(removed) != 1 or not kept:
            return dict(kind="scope")
        expected = dict(target, items=kept, version=target["version"] + 1, **window(kept))
        (removed_stage,) = self._stages(removed)
        remaining_stages = self._stages(kept)
        saved = self.run(
            op="cancel_stage", id=target["id"], version=target["version"], service=service
        )
        current = next((v for v in saved["visits"] if v["id"] == saved["result"]["id"]), None)
        # The AI projection excludes staff history and notes on both sides.
        # Comparing whole items also protects prices, durations and waiting periods.
        if current != expected:
            raise ValueError("receipt_scope")
        self.view = saved
        receipt = dict(
            self.make_receipt(current, "cancel"),
            removed_stage=removed_stage,
            remaining_stages=remaining_stages,
        )
        proof = self.proof(receipt)
        if proof.get("kind") != "receipt":
            raise ValueError("receipt_scope")
        return self.remember(proof, receipt=receipt)

    def commit(self, request, body):
        from . import crm52

        partial = None
        if request._cancel:
            # Re-evaluate uniqueness under the write lock, including any new visits.
            today, authorized, reviewed, scope = request._cancel
            targets = [v for v in self.future if _ref(v) == request.visit]
            if (
                request.op != ("confirm" if scope.attendance else "cancel")
                or request.offer is not None
                or not self.customer
                or self.person != self.customer["id"]
                or not crm52.valid_name(self.declared())
                or (
                    request.name is not None
                    and (
                        (not request._identity and scope._current_name != request.name)
                        or crm52.name_key(request.name) != crm52.name_key(self.declared())
                    )
                )
                or self.today != today
                or body != authorized
                or request.visit != scope.visit
                or len(targets) != 1
                or not _bound(targets[0], self.customer)
                or scope.target(self.visits()) != reviewed
            ):
                return dict(kind="expired")
            entry = self._status_entry(targets[0], request.op, None)
            request._selection = entry["public"]
            if scope.partial:
                partial = (targets[0], scope.services[0])
        elif (
            request.op in {"cancel", "confirm"}
            and request.offer is None
            and request.visit
            and request.condition is None
        ):
            # An appointment reference alone permits a lookup only.
            return self.read(
                request.model_copy(update=dict(op="check_" + request.op, consent=None))
            )
        else:
            entry = self.delivered().get(request.offer)
        if not entry:
            return dict(kind="expired")
        move = _move_option(request, entry["public"])
        option = move or entry["public"]
        lost_order = request._selection is not None and request._selection != option
        if lost_order:
            # valid() removes search-order evidence on a revision change. Only
            # the exact delivered booking can still identify a lost slot. This
            # exception permits a conflict lookup, never a write.
            selected = request._selection
            if not (
                request.op == "book"
                and not _SEARCH_BOUNDS.isdisjoint(selected)
                and entry.get("verified") != self.view["revision"]
                and selected == self.previous["options52"][request.offer]["public"]
                and {k: v for k, v in selected.items() if k not in _SEARCH_BOUNDS} == option
            ):
                return dict(kind="expired")
        if request._reminder is not None and (
            request.op != "book"
            or not request._selection
            or not self.customer
            or self.person != self.customer["id"]
            or self.visits() != [request._reminder]
            or not _bound(self.future[0], self.customer)
        ):
            return dict(kind="expired")
        services = [partial[1]] if partial else [i["id"] for i in option["stages"]]
        if (
            request.subject != "self"
            or option.get("subject") == "other"
            or not body.strip()
            or request.consent != body
            or request.condition is not None
            or request.op != option["action"]
            or request.services != services
            or request.visit is not None
            and request.visit != option.get("visit")
        ):
            return dict(kind="not_authorized")
        cmd = entry["command"]
        if move:
            # Re-resolve the exact owner-scoped version under the write lock. Keep
            # the delivered command untouched, including every new slot coordinate.
            targets = [v for v in self.future if _ref(v) == request.visit]
            if len(targets) != 1 or not _can_move(targets[0], cmd):
                return dict(kind="expired")
            target = targets[0]
            cmd = dict(cmd, id=target["id"], version=target["version"], sender=target["sender"])
        if not _matches_time(request, option):
            return dict(kind="scope")
        if request.staff:
            staff = {s["id"]: _ref(s) for s in self.view["staff"]}
            # A status command intentionally carries no visit contents. Its target
            # is the exact owner-scoped visit and version checked by valid().
            items = cmd.get("items") or next(
                (
                    v["items"]
                    for v in self.future
                    if v["id"] == cmd.get("id") and v["version"] == cmd.get("version")
                ),
                None,
            )
            if not items:
                return dict(kind="expired")
            if partial and len(request.staff) == 1:
                # A single preference follows the service being removed, even
                # when it is not the first stage. A full team still binds all.
                items = [item for item in items if item["service"] == partial[1]]
            if not _matches_staff(request, [staff.get(i["staff"]) for i in items]):
                return dict(kind="scope")
        name = self.declared()
        if request.name is not None:
            value = request.name
            if not self.customer:
                existing = self.db.execute(
                    "SELECT name FROM crm_contacts WHERE conversation=?", (self.opaque,)
                ).fetchone()
                name = name or (existing[0] if existing else None)
            if (
                not crm52.valid_name(value)
                or (
                    (not request._identity and not crm52.contains_name(body, value))
                    or (
                        request._identity
                        and (
                            request._identity[:3] != (value, request.offer, body)
                            or not crm52.current_declaration(request._identity[3])
                        )
                    )
                )
                or name
                and crm52.name_key(name) != crm52.name_key(value)
            ):
                return dict(kind="identity_review")
            name = value
        if (lost_order or not name) and self.available({request.offer: entry}):
            if lost_order:
                return dict(kind="expired")
            # The customer can complete identification for this precise option. Do not
            # prolong expiry, enroll another choice or create a contact in the meantime.
            return self.keep(
                dict(kind="need_name", options=[option]),
                {request.offer: dict(entry, pending_name=True)},
                retained=[request.offer],
            )
        if lost_order or not name:
            result = dict(kind="conflict")
        else:
            with crm52.agenda_write(self.db, self.inbound):
                if partial:
                    return self._cancel_stage(*partial)
                result = self.accept(dict(cmd), None if self.customer else name)
        if not result:
            return dict(kind="identity_review")
        if (request._selection or move) and result["kind"] == "receipt":
            # proof() already matched the saved ID, owner and version. Bind what the
            # receptionist saw to what actually landed, inside the same transaction.
            visit = next(v for v in self.view["visits"] if v["id"] == result["saved"]["id"])
            if (
                result["completed"] != option["action"]
                or (cmd.get("id") and (cmd["id"] != visit["id"] or _ref(cmd) != option["visit"]))
                or (request._cancel and visit["version"] != cmd["version"] + 1)
                or (move and not result.get("replaced_slot"))
                or visit["status"] != ("cancelled" if request.op == "cancel" else "confirmed")
                or visit["day"] != option["day"]
                or result["finish"] != option["finish"]
                or self._stages(visit["items"]) != option["stages"]
            ):
                raise ValueError("receipt_scope")
            if request._reminder is not None:
                # Private delivery dependency, never a second command or receipt.
                prior = self.future[0]
                if prior["id"] == visit["id"]:
                    raise ValueError("receipt_scope")
                result["saved"]["reminder"] = dict(
                    id=prior["id"],
                    version=prior["version"],
                    visit=self.visit_label(prior),
                )
            if option["id"]:
                result["offer"] = option["id"]
        if result["kind"] != "conflict" or cmd["op"] != "visit":
            return result
        # A competing write won. Requery only this composition and its original
        # limits. Alternatives require delivery and a new, independent choice.
        staff = {s["id"]: _ref(s) for s in self.view["staff"]}
        when = option["day"]
        start = _minute(option["stages"][0]["at"])
        weekday = date.fromisoformat(when).isoweekday()
        retry = request.model_copy(
            update=dict(
                op="slots",
                day=when,
                start=_clock(start),
                weekday=weekday,
                visit=option.get("visit"),
                offsets=[item["start"] - start for item in cmd["items"]],
                staff=[staff[item["staff"]] for item in cmd["items"]],
                consent=None,
                name=None,
                offer=None,
                **entry["window"],
            )
        )
        return dict(self.read(retry), conflict=True)


def matches_linked_customer(store, claim, value):
    """Check equality privately without disclosing, assigning or renewing a name."""
    from . import crm52

    if not getattr(store, "own_agenda", True) or not crm52.valid_name(value):
        return False
    with store.journal.lock, store._connect() as db:
        cal = _Calendar(store, db, claim.inbound_message_id)
        # _Calendar already requires one unambiguous owner. A provisional
        # declaration expires in declared(); reading it must never extend it.
        current = cal.declared()
        return bool(
            cal.person
            and (not cal.customer or cal.person == cal.customer["id"])
            and crm52.valid_name(current)
            and crm52.name_key(current) == crm52.name_key(value)
        )


def context(store, claim):
    """Only owner-scoped public facts and valid delivered choices leave the transaction."""
    if not getattr(store, "own_agenda", True):
        return dict(kind="external")
    try:
        with store.journal.lock, store._connect() as db:
            cal = _Calendar(store, db, claim.inbound_message_id)
            facts = cal.public()
            if cal.unanswered:
                facts["_unanswered"] = cal.unanswered
            return facts
    except (HTTPException, ValueError):
        return dict(kind="unavailable")


def _state(db, inbound):
    saved = db.execute("SELECT state FROM agenda_dialog WHERE inbound=?", (inbound,)).fetchone()
    return saved[0] if saved else None


def interrupted(store, db, inbound):
    """Link only the very next signed message. Never copy a plan, name or authorization."""
    from .desk import occurrence

    prior = _state(db, inbound)
    if prior is not None and (
        "receipt" in prior
        or not prior.get("retained")
        or prior.get("shown")
        or set(prior["retained"]) != set(prior.get("options52", {}))
    ):
        return  # Never replay a receipt, new search or change of scope.
    successor = db.execute(
        """SELECT n.id FROM messages m JOIN messages n ON m.conversation_id=n.conversation_id
        WHERE m.id=? AND n.direction='inbound' AND n.id>coalesce(
            (SELECT max(member_id) FROM waha_message_batches WHERE leader_id=m.id),m.id)
        ORDER BY n.id LIMIT 1""",
        (inbound,),
    ).fetchone()
    if not successor or not occurrence(db, successor[0]):
        return
    members = db.execute(
        "SELECT member_id FROM waha_message_batches WHERE leader_id=?", (inbound,)
    ).fetchall()
    if not all(occurrence(db, key) for (key,) in (members or [(inbound,)])):
        return
    if not db.execute(
        """SELECT 1 FROM crm_turns a JOIN crm_turns b ON a.customer=b.customer
        AND a.conversation=b.conversation AND a.fingerprint=b.fingerprint
        WHERE a.inbound=? AND b.inbound=? AND a.result IS NULL AND b.result IS NULL
        AND a.publication=b.publication AND a.publication=?""",
        (inbound, successor[0], store.profile.version),
    ).fetchone():
        return
    cal = _Calendar(store, db, inbound)
    if not cal.expires or not cal.delivered():
        return
    marker = dict(subject_id=cal.person, interrupted_by=successor[0])
    if prior is None:
        cal.remember(None, continue_offer=True, **marker)
    else:
        # Only a list read or an unsent request for identification can have
        # kept the earlier delivery intact. Neither proves a new choice.
        db.execute(
            """UPDATE agenda_dialog SET state=?::jsonb WHERE inbound=? AND control=?
            AND published=? AND state=?::jsonb AND state->'receipt' IS NULL""",
            (json.dumps(marker), inbound, store.revision, store.profile.version, json.dumps(prior)),
        )


def execute(
    store, claim, message, current, request, *, approved=False, token=None, reviewed_delivery=False
):
    """Perform one consultation or a single pre-audited effect under the delivery fence."""
    from . import crm_turn, interpret, memory

    if not getattr(store, "own_agenda", True):
        return dict(kind="external")
    try:
        with store.journal.lock, store._connect() as db:
            db.execute("SELECT revision FROM agenda_control FOR UPDATE")
            if store.paused or not current() or interpret.mode() != "contextual":
                return None
            cal = _Calendar(store, db, claim.inbound_message_id)
            prior = _state(db, cal.inbound)
            if prior:
                if "receipt" in prior and prior["owner"] == cal.owner():
                    return cal.proof(prior["receipt"])
                return dict(kind="expired")
            if request.op not in WRITES:
                return cal.read(request)
            if not approved:
                return dict(kind="not_authorized")
            if (
                not (
                    store.can_schedule(reviewed_message=message)
                    if reviewed_delivery
                    else store.can_schedule()
                )
                if hasattr(store, "can_schedule")
                else store.settings.limit - store.used < 2
            ):
                from rj_studio_ai.generation import GenerationFailure

                raise GenerationFailure("budget")
            if store.interactive and not store.interactive.can_generate(store, message):
                return None
            batch = crm_turn.current_batch(store, db, cal.inbound)
            if (
                not batch
                or batch.body != message.body
                or batch.customer != cal.person
                or not token
                or token[0] != cal.opaque
                or not memory.unchanged(db, token)
            ):
                return None
            proof = cal.commit(request, batch.body)
            if proof["kind"] == "receipt":
                token[:] = [cal.opaque, memory.fingerprint(db, cal.opaque)]
            return proof
    except (HTTPException, ValueError):
        # Roll back all nested agenda writes before returning a tool failure.
        return dict(kind="unavailable")


def carry(store, claim, current, shown, cited=None, events=(), recovery=None):
    """Seal the audited subset. The next inbound must still prove actual delivery."""
    from . import free_facts

    if not getattr(store, "own_agenda", True) or len(set(shown)) != len(shown):
        return False
    try:
        with store.journal.lock, store._connect() as db:
            db.execute("SELECT revision FROM agenda_control FOR UPDATE")
            if store.paused or not current():
                return False
            cal = _Calendar(store, db, claim.inbound_message_id)
            state = _state(db, cal.inbound)
            guard = cited is not None and "visits" in cited
            if guard and (
                cited["visits"] != cal.visits()
                or cited["today"] != cal.today
                or cited["team"] != cal.team()
                or ("team_weekdays" in cited and cited["team_weekdays"] != cal.team_weekdays())
                or not free_facts.same_schedule(cited, cal.view, cal.future)
                or cited.get("last_operation") != cal.last_operation()
            ):
                return False
            report = {}
            if recovery:
                # The auditor certified the previous operation against agenda. Bind the
                # exact reply privately, never a new receipt or a restored choice.
                if not guard or (cited.get("last_operation") or {}).get("completed") != recovery[0]:
                    return False
                report = dict(
                    reported_receipt=cal.receipt_origin,
                    report_digest=sha256(recovery[1].encode()).hexdigest(),
                )
            retained = (state or {}).get("retained", [])
            if state and not shown and not retained and not report:
                return True
            entries = cal.valid(state) if state else cal.delivered()
            # A list read or a request for the name can carry prior choices.
            # Retire the matching authority even when no option is repeated.
            if not state or retained:
                entries = {k: e for k, e in entries.items() if _continuable(e, events)}
                if retained and not set(retained).issubset(entries):
                    keep = [k for k in retained if k in entries]
                    db.execute(
                        "UPDATE agenda_dialog SET state=state || ?::jsonb WHERE inbound=?",
                        (json.dumps(dict(retained=keep)), cal.inbound),
                    )
                if state and not shown and not report:
                    return True
            available = cal.available(entries)
            if not set(shown).issubset(available):
                return False
            if guard and any(
                not _SEARCH_BOUNDS.isdisjoint(option)
                and option["id"] in shown
                and available[option["id"]]["public"] != option
                for option in cited.get("offers", ())
            ):
                return False
            if not state:
                if available:
                    # Only previously delivered entries reach this branch. Repeating
                    # a subset neither withdraws the rest nor extends their expiry.
                    cal.keep(
                        None,
                        available,
                        shown=shown,
                        retained=[k for k in available if k not in shown],
                    )
                elif guard:
                    cal.remember(None)
                else:
                    return True
            if not shown and not guard:
                return True
            # An option may start before its normal ten-minute expiry. The
            # delivery worker must observe the earlier deadline in salon time.
            starts = [
                o["day"] + " " + o["stages"][0]["at"]
                for o in (available[key]["public"] for key in shown)
            ]
            return bool(
                db.execute(
                    """UPDATE agenda_dialog d SET state=d.state || ?::jsonb,
                expires=least(d.expires, ?::timestamp AT TIME ZONE a.zone)
                FROM agenda_control a
                WHERE d.inbound=? AND d.published=? AND d.control=? AND d.expires>clock_timestamp()
                AND d.state->>'revision'=? AND d.state->>'revision'=a.revision::text""",
                    (
                        json.dumps(dict(shown=shown, delivery_guard=True, **report)),
                        min(starts, default=None),
                        cal.inbound,
                        store.profile.version,
                        store.revision,
                        str(cal.view["revision"]),
                    ),
                ).rowcount
            )
    except (HTTPException, ValueError):
        return False
