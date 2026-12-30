"""One bounded staff decision. No outgoing contact authority, notes or automation changes."""

from datetime import timedelta

from fastapi import HTTPException

from .agenda_rules import require

GUIDE = """
Dúvida geral não abre tarefa. Se a titular pedir parecer da equipe, isso autoriza
consultation mesmo sem reserva. Informe service e a pergunta completa em value
com as restrições técnicas relevantes, sem dados privados. condition só para
impedimento de encaminhar agora, senão null. A fila interna não comprova leitura
ou retorno. A cliente pode perguntar depois. Sem aviso automático ou prazo."""
PENDING_GUIDE = """
pending_consultation identifica a pergunta aberta. consultation atualiza o pedido.
withdraw retira a pergunta ao desistir do serviço, sem cancelar visita."""
DECISION_GUIDE = """
Só human_decision contém uma resposta da equipe para este pedido. Confira a pergunta e as mudanças
antes de usá-la. Se ainda aplicável, selecione essa decisão com use_decision e o mesmo
service. Um preço individual em cents só vale para esse caso. Nova condição exige
nova análise. Isto não substitui transferência solicitada, pausa nem revisão de risco."""


def scope(events, context):
    technical = [e for e in events if e.kind in ("consultation", "use_decision")]
    if not technical:
        return None
    item = technical[0]
    desk = (
        item.kind == "consultation"
        and item.service is None
        and context.get("capabilities", {}).get("can_ask_reception") is True
    )
    if (
        len(technical) != 1
        or item.subject != "self"
        or item.condition is not None
        or (not desk and (not item.service or f"service:{item.service}" not in context))
        or any(
            e.kind in ("decline", "revoke", "withdraw", "handoff")
            or (e.kind == "refuse" and not desk)
            or (desk and e.kind == "callback")
            or e.subject != "self"
            for e in events
        )
    ):
        raise ValueError("decision_scope")
    if item.kind == "consultation":
        from .crm_values import _plain
        from .memory_extract import SENSITIVE

        if (
            not item.value
            or not 3 <= len(item.value.strip()) <= 240
            or SENSITIVE.search(_plain(item.value))
            or (desk and ("@" in item.value or sum(c.isdigit() for c in item.value) >= 8))
        ):
            # Never copy an unsafe generated summary into the task. The responsible
            # employee can review the live conversation through the existing grant.
            if desk:
                return dict(
                    service=None,
                    question="Conferir a dúvida e as restrições de contato na conversa.",
                )
            service = context[f"service:{item.service}"]["name"]
            return dict(
                service=item.service,
                question=f"{service} · Avalie o pedido na conversa e indique o orçamento."[:240],
            )
        return dict(service=item.service, question=item.value.strip())
    decision = context.get("human_decision")
    if not decision or item.service != decision["service"]:
        raise ValueError("decision_expired")
    return None


def certifies_question(vote):
    """An operation citation and a general citation name the same source."""
    return vote.get("consultation_authorized") is True and (
        "consultation" in vote.get("references", ())
        or any(
            claim.get("category") == "operation" and "consultation" in claim.get("references", ())
            for claim in vote.get("claims", ())
        )
    )


def can_isolate(events, rejected, vote, used):
    """The only remaining operation must be the separately granted question."""
    return (
        bool(rejected)
        and certifies_question(vote)
        and "field_unverified" in used
        and sum(e.kind == "consultation" for e in events) == 1
        and all(
            e.subject == "self"
            and e.condition is None
            and (
                e.kind == "consultation" or (e.kind == "field" and e.field in rejected and e.value)
            )
            for e in events
        )
    )


def independent(events, row):
    """Both votes must independently certify the same internal-only question."""
    if row.get("effects_denied") or row.get("handoff") or row.get("final"):
        return False
    if not events or sum(e.kind == "consultation" for e in events) != 1:
        return False
    if any(
        e.subject != "self"
        or e.condition is not None
        or e.kind not in {"consultation", "query", "interest", "field"}
        or (e.kind == "field" and not e.value)
        for e in events
    ):
        return False
    for stage in ("audit", "reaudit"):
        vote = row.get(stage) or {}
        if (
            not certifies_question(vote)
            or vote.get("authorized") is not True
            or vote.get("contact") is not True
            or vote.get("suspend") is not False
        ):
            return False
    return True


def ask(db, batch, inbound, question, version):
    from . import tasks

    owner = db.execute("SELECT manager FROM agenda_control FOR UPDATE").fetchone()[0]
    if question["service"] is None:
        # An internal desk question grants neither a technical decision
        # nor permission to contact the customer. Keep their queues separate.
        source = f"desk:{batch.customer}:{inbound}"
        saved = db.execute(
            "SELECT body FROM care_tasks WHERE source=? FOR UPDATE", (source,)
        ).fetchone()
        if saved:
            return saved[0]["id"]
        row = tasks._new(
            source,
            batch.customer,
            "Dúvida para a recepção",
            question["question"],
            batch.now.date().isoformat(),
            owner=owner,
        )
        tasks._save(db, row, "Conferir na conversa antes de responder", batch.now)
        return row["id"]
    source = f"technical:{batch.customer}"
    saved = db.execute(
        "SELECT body FROM care_tasks WHERE source=? FOR UPDATE", (source,)
    ).fetchone()
    row = (
        saved[0]
        if saved
        else tasks._new(
            source,
            batch.customer,
            "Decisão técnica",
            "",
            batch.now.date().isoformat(),
            kind="technical",
        )
    )
    # A replacement question starts under the manager. Archive the prior
    # release in the desk-only history, outside the assistant's current decision.
    if prior := row.pop("decision", None):
        row["history"][-1]["decision"] = prior
    row.pop("ownerGrant", None)
    row.update(
        action=question["question"],
        service=question["service"],
        due=batch.now.date().isoformat(),
        owner=owner,
        status="open",
        inbound=inbound,
        publication=version,
        expires=(batch.now + timedelta(hours=24)).isoformat(),
    )
    tasks._save(db, row, "Pergunta atualizada" if saved else "Aguardando decisão", batch.now)
    return row["id"]


def pending(db, batch, inbound, version):
    """Minimal reference for withdrawing an open question, no private task text."""
    found = db.execute(
        """SELECT t.body->>'service', (t.body->>'version')::int
           FROM care_tasks t JOIN crm_turns r ON t.body->>'inbound'=r.inbound::text
           WHERE t.source=? AND t.body->>'status'='open' AND t.body->>'kind'='technical'
             AND r.customer=? AND r.conversation=? AND r.inbound<? AND r.publication=?""",
        (f"technical:{batch.customer}", batch.customer, batch.opaque, inbound, version),
    ).fetchone()
    if found:
        return dict(service=found[0], version=found[1])


def withdrawal(events, reference):
    if not reference:
        return None
    same = [e for e in events if e.service == reference["service"]]
    if (
        any(e.kind == "withdraw" and e.subject == "self" and e.condition is None for e in same)
        and all(
            e.subject == "self"
            and e.kind in {"withdraw", "refuse", "revoke"}
            and e.condition is None
            for e in same
        )
        and not any(
            e.kind in {"consultation", "use_decision", "handoff", "uncertain"} for e in events
        )
    ):
        return reference


def withdraw(db, batch, inbound, row, events):
    """Cancel one version in the same transaction as the verified withdrawal."""
    from . import tasks

    result = db.execute(
        "SELECT body FROM care_tasks WHERE source=? FOR UPDATE", (f"technical:{batch.customer}",)
    ).fetchone()
    expected = row["withdraw_consultation"]
    if (
        not result
        or not expected
        or withdrawal(events, pending(db, batch, inbound, row["version"])) != expected
    ):
        return False
    item = result[0]
    item.update(status="cancelled")
    tasks._save(db, item, "Solicitação retirada pela cliente", batch.now)
    return True


def current(db, row):
    from . import crm

    lookup = db.execute(
        """SELECT conversation, publication, customer FROM crm_turns
        WHERE inbound=?
        AND NOT EXISTS(SELECT 1 FROM messages m JOIN conversation_operation_ids i
           USING(conversation_id) WHERE i.opaque_id=crm_turns.conversation
           AND m.direction='inbound' AND m.id>coalesce(
              (SELECT max(member_id) FROM waha_message_batches
               WHERE leader_id=crm_turns.inbound),crm_turns.inbound))
        AND received>now()-interval '24 hours'
        AND NOT EXISTS(SELECT 1 FROM crm_turns n WHERE n.customer=crm_turns.customer
            AND n.inbound>crm_turns.inbound AND NOT EXISTS (SELECT 1 FROM waha_message_batches b
               WHERE b.leader_id=crm_turns.inbound AND b.member_id=n.inbound))""",
        (row["inbound"],),
    ).fetchone()
    return bool(
        lookup
        and lookup[2] == row["customer"]
        and lookup[1] == row["publication"]
        and crm.person(db, lookup[0]) == row["customer"]
    )


def answer(db, row, form, now, actor):
    from .crm_values import _plain
    from .memory_extract import SENSITIVE

    require(
        row["kind"] == "technical" and form.answer and form.answer.strip(),
        "Responda à pergunta técnica.",
    )
    if row["owner"] != actor:
        raise HTTPException(403, "A decisão cabe à pessoa responsável.")
    require(not SENSITIVE.search(_plain(form.answer)), "Use somente informações para a cliente.")
    if not current(db, row):
        raise HTTPException(409, "A conversa mudou. Confira o pedido atual.")
    row.update(
        status="done",
        owner=actor,
        decision=dict(
            answer=form.answer.strip(),
            cents=form.cents,
            service=row["service"],
            question=row["action"],
        ),
    )


def available(db, batch, inbound, version):
    """Offer just the authorized answer on the next inbound, never an internal note."""
    # A precautionary hold on proactive follow-ups does not silence a current
    # inbound. This read exposes no contact grant and creates no callback.
    if batch.prior.get("blocked") or batch.prior.get("pending"):
        return
    match = db.execute(
        """SELECT t.body->'decision' FROM care_tasks t
        JOIN crm_turns r ON (t.body->>'inbound')=r.inbound::text
        JOIN messages m ON r.inbound=m.id
        JOIN message_processing p ON p.inbound_message_id=m.id
        JOIN message_processing n ON n.inbound_message_id=?
        WHERE t.source=? AND t.body->>'status'='done' AND t.body->>'customer'=?
        AND r.customer=? AND r.conversation=? AND r.publication=?
        AND (t.body->>'owner'=(SELECT manager FROM agenda_control) OR EXISTS (
            SELECT 1 FROM agenda_records g WHERE g.kind='grants' AND g.id=t.body->>'owner'
            AND g.body->'reception'='true'::jsonb
            AND g.body->>'version'=t.body->>'ownerGrant'))
        AND p.automation_revision=n.automation_revision
        AND r.received>now()-interval '24 hours' AND r.inbound<?
        AND NOT EXISTS (SELECT 1 FROM crm_turns z WHERE z.conversation=r.conversation
            AND z.inbound>r.inbound AND z.inbound<? AND NOT EXISTS(
                SELECT 1 FROM waha_message_batches b WHERE b.leader_id=r.inbound
                AND b.member_id=z.inbound))""",
        (
            inbound,
            "technical:" + batch.customer,
            batch.customer,
            batch.customer,
            batch.opaque,
            version,
            inbound,
            inbound,
        ),
    ).fetchone()
    return match[0] if match else None


def recovery_deliveries(db, inbound=None, before=None):
    """A later reply can report the exact receipt. A generic status or thanks cannot."""
    return dict(
        db.execute(
            """SELECT a.inbound, CASE
                WHEN bool_or(d.status_conflict<>0 OR d.state IN ('unknown','sending'))
                    THEN 'unknown'
                WHEN bool_or(d.state IN ('accepted','sent','delivered','read')) THEN 'reported'
                WHEN bool_or(d.state IN ('pending','retryable')) THEN 'pending'
                END
            FROM agenda_dialog a JOIN messages m ON m.id=a.inbound
            JOIN agenda_dialog r ON r.state->>'reported_receipt'=a.inbound::text
                AND r.published=a.published AND r.inbound>a.inbound
                AND r.state->'owner'=a.state->'owner'
            JOIN messages o ON o.in_reply_to_message_id=r.inbound
                AND o.direction='outbound' AND o.conversation_id=m.conversation_id
            JOIN outbound_deliveries d ON d.outbound_message_id=o.id
            WHERE a.state->'receipt' IS NOT NULL AND r.state->'reported_receipt' IS NOT NULL
                AND (?::bigint IS NULL OR a.inbound=?) AND (?::bigint IS NULL OR r.inbound<?)
                AND r.state->>'report_digest'=encode(sha256(convert_to(o.body,'UTF8')),'hex')
            GROUP BY a.inbound""",
            (inbound, inbound, before, before),
        )
    )


def pending_receipts(db, people, now):
    """Rebuild even if the process died between the visit commit and the next model call."""
    from . import tasks

    rows = db.execute("""SELECT a.inbound,a.state->'receipt',c.id,v.body,d.state,
        d.status_conflict,t.details::jsonb->>'status',t.details::jsonb->>'receipt_reported'
        FROM agenda_dialog a JOIN messages m ON m.id=a.inbound
        JOIN conversation_operation_ids i USING(conversation_id)
        JOIN agenda_records c ON c.kind='customers' AND c.body->>'conversation'=i.opaque_id
        JOIN agenda_records v ON v.kind='visits' AND v.id=a.state->'receipt'->>'id'
            AND coalesce(v.body->>'sender',v.body->>'customer')=c.id
        LEFT JOIN private_turns t ON t.inbound=a.inbound
        LEFT JOIN messages o ON o.in_reply_to_message_id=a.inbound AND o.direction='outbound'
        LEFT JOIN outbound_deliveries d ON d.outbound_message_id=o.id
        WHERE a.state->'receipt' IS NOT NULL
        AND (t.details::jsonb->>'receipt_reported'='false' OR d.state IS NULL
            OR d.status_conflict<>0 OR d.state NOT IN
            ('accepted','sent','delivered','read'))""").fetchall()
    kinds = {
        "book": "Reserva",
        "cancel": "Cancelamento",
        "reschedule": "Remarcação",
        "confirm": "Confirmação",
    }
    recovered = recovery_deliveries(db) if rows else {}
    for inbound, receipt, cid, visit, delivery, conflict, status, reported in rows:
        if cid not in people:
            continue
        title = (
            "Retirada de uma etapa"
            if receipt.get("removed_stage")
            else kinds.get(receipt.get("completed"), "Alteração")
        )
        recorded = "registrado" if title == "Cancelamento" else "registrada"
        uncertain = conflict or delivery in {"unknown", "sending"}
        recovery = recovered.get(inbound)
        if uncertain or recovery == "unknown":
            action = "Envio incerto. Concilie a entrega antes de qualquer contato."
        elif delivery in {"pending", "retryable"} or recovery == "pending":
            action = "Saída na fila. Confira o envio antes de intervir."
        elif recovery == "reported":
            continue
        elif reported == "false" and delivery in {"accepted", "sent", "delivered", "read"}:
            action = "Resposta enviada sem menção comprovada da operação. Confira a conversa."
        elif not status:
            action = "Sem resposta final. Confira o processamento e a visita antes de responder."
        else:
            action = "Resposta retida. Confira a visita e assuma a conversa se necessário."
        if receipt["version"] != visit["version"]:
            action = "Visita alterada depois. " + action
        task = tasks._new(
            f"receipt:{inbound}",
            cid,
            f"{title} {recorded} · comunicação pendente",
            action,
            now.date().isoformat(),
            urgent=True,
            owner="Recepção",
            kind="communication",
        )
        task.update(visit=visit["id"], receiptVersion=receipt["version"])
        yield task
