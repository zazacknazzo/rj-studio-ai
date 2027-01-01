"""Optional aggregate alarms. No database, application home or provider keys required."""

import hashlib
import logging
import os
import time
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from rj_studio_ai.livia_pg.identity import Email, Form, Mail

from . import runtime, signals
from .archive_data import check, outside
from .settings import SMTP
from .storage import private
from .transition import Digest

LABELS = {
    "system": "Aplicativo e entrada de mensagens",
    "monitor": "Sinal do monitoramento",
    "calendar": "Conexão com as bases de dados",
    "registration": "Cadastro de empresas",
    "custody": "Cópias e recuperação",
    "channels": "Autorização e atendimento",
    "conversation": "Respostas e entregas",
    "models": "Uso de inteligência artificial",
    "capacity": "Capacidade do servidor",
    "other": "Outras ocorrências",
}
DAY = 86400
COOLDOWN = 900


class Options(Form):
    installation: Digest
    mode: Literal["aggregate"]
    recipient: Email
    smtp: SMTP
    daily_limit: int = Field(default=12, ge=4, le=24)

    @model_validator(mode="after")
    def valid(self):
        Mail(email=self.recipient)
        return self

    def route(self):
        return hashlib.sha256(
            "\0".join((self.smtp.host, self.smtp.sender, self.recipient)).encode()
        ).hexdigest()


class Book(Form):
    installation: Digest
    route: Digest
    attempts: list[int] = Field(default_factory=list, max_length=24)
    last: signals.Pulse | None = None
    accepted: int | None = None
    tested: int | None = None
    uncertain: bool = False
    test_pending: bool = False
    clearing: int | None = None
    observed: int = Field(ge=0)
    missing: int | None = None
    sample: int | None = None
    rejected: Digest | None = None

    def save(self, folder):
        signals.replace(folder / "book.json", self.model_dump_json().encode("ascii"))


def read_book(options, folder, now):
    path = folder / "book.json"
    if not os.path.lexists(path):
        return Book(installation=options.installation, route=options.route(), observed=now)
    book = Book.model_validate_json(private(path))
    check(book.installation == options.installation and book.route == options.route())
    check(now >= book.observed and sorted(book.attempts) == book.attempts)
    check(all(0 < a <= book.observed for a in book.attempts))
    check(not book.uncertain or book.last is not None)
    if book.last:
        check(book.last.installation == book.installation and book.last.at <= book.observed)
    book.attempts = [at for at in book.attempts if now - at < DAY]
    book.observed = now
    return book


def fetch(book, feed, now):
    stamp = None
    try:
        raw = signals.raw(feed, signals.Pulse)
        stamp = hashlib.sha256(raw).hexdigest()
        check(stamp != book.rejected)
        original = signals.decode(raw, signals.Pulse, book.installation, now)
        check(original.at >= (book.sample or 0))
    except (ValueError, OSError):
        # A refused packet cannot become a valid reading just by waiting.
        if stamp is not None:
            book.rejected = stamp
        if book.missing is None:
            book.missing = book.sample or now
        if not os.path.lexists(feed / "pulse.json") and now - book.missing < 150:
            return None
        return signals.Pulse(
            installation=book.installation, at=now, critical={"monitor": 1}, warning={}
        )
    book.sample = original.at
    book.missing = None
    # Don't send a warning about this sender through itself.
    for level in (original.critical, original.warning):
        level.pop("notifications", None)
    return original


def rank(item):
    if not item:
        return 0
    if "monitor" in item.critical:
        return 3
    return 2 if item.critical else int(bool(item.warning))


def due(book, item, now):
    """An incident summary may be delayed, never treated as an individual message queue."""
    previous = book.last
    severity = rank(item)
    before = rank(previous)
    if severity:
        book.clearing = None
    elif before:
        # Two different good readings are required before announcing recovery.
        if book.clearing is None:
            book.clearing = item.at
        if item.at - book.clearing < 25:
            return False
    if not previous:
        return severity > 0
    elapsed = now - previous.at
    if severity > before or set(item.critical) - set(previous.critical):
        return True
    if book.uncertain:
        return elapsed >= COOLDOWN
    if not severity:
        return before > 0
    if (previous.critical, previous.warning) != (item.critical, item.warning):
        return elapsed >= 300
    return elapsed >= (21600 if severity >= 2 else DAY)


def message(item, now):
    stamp = datetime.fromtimestamp(now, ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y às %Hh%M")
    if item is None:
        return (
            "Tribel · Teste de avisos",
            f"Teste solicitado em {stamp} (Brasília).\n\n"
            "Confira se a mensagem chegou à caixa do responsável pela operação.",
        )
    title = {
        3: "Monitor sem leitura válida",
        2: "Atenção imediata",
        1: "Aviso de operação",
        0: "Ocorrências monitoradas normalizadas",
    }[rank(item)]
    lines = [f"Verificação de {stamp} (Brasília)."]
    if not rank(item):
        lines.append("\nDuas leituras recentes vieram sem ocorrências operacionais abertas.")
    for label, items in (("Prioridade alta", item.critical), ("Acompanhar", item.warning)):
        if items:
            lines.extend(("", label))
            lines.extend(f"• {LABELS[group]} · {count}" for group, count in sorted(items.items()))
    lines.extend(
        (
            "",
            "Consulte os serviços e os incidentes na administração da Tribel."
            if rank(item) != 3
            else "Verifique a coleta e a disponibilidade do servidor por um canal independente.",
        )
    )
    return "Tribel · " + title, "\n".join(lines)


def attempt(folder, options, book, item, now):
    if book.attempts and now - book.attempts[-1] < 60:
        return "deferred"
    ceiling = options.daily_limit if rank(item) >= 2 else options.daily_limit - 2
    if len(book.attempts) >= ceiling:
        return "limited"
    subject, text = message(item, now)
    book.attempts.append(now)
    if item is None:
        book.test_pending = True
        book.tested = None
    else:
        book.last = item.model_copy(update={"at": now})
        book.uncertain = True
        book.clearing = None
    # On interruption after the SMTP request the next run sees an uncertain attempt.
    book.save(folder)
    try:
        options.smtp.send(options.recipient, subject, text)
    except Exception:
        logging.getLogger("tribel").error("alert.unconfirmed")
        return "unconfirmed"
    if item is None:
        book.test_pending = False
        book.tested = now
    else:
        book.uncertain = False
    book.accepted = now
    return "accepted"


def cycle(options, feed, folder, now, *, test=False):
    book = read_book(options, folder, now)
    if test:
        result = attempt(folder, options, book, None, now)
    else:
        item = fetch(book, feed, now)
        if item is None:
            result = "starting"
        elif due(book, item, now):
            result = attempt(folder, options, book, item, now)
        else:
            result = "quiet"
    book.save(folder)
    status = signals.Status(
        installation=book.installation,
        at=now,
        last_accepted=book.accepted,
        test_accepted=book.tested,
        healthy=not (book.uncertain or book.test_pending or result == "limited"),
    )
    signals.publish(folder, "status.json", status)
    return dict(transport=result, healthy=status.healthy)


def run(config, feed, folder, stop, *, once=False, test=False):
    outside(config, folder, feed)
    outside(folder, feed)
    outside(feed)
    options = Options.model_validate_json(private(config))
    with runtime.single(folder), runtime.started.service("alerts"):
        while not stop.is_set():
            result = cycle(options, feed, folder, int(time.time()), test=test)
            if test or once:
                return result
            stop.wait(30)
