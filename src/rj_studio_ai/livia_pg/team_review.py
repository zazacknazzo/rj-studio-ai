"""One bounded staff decision. No outgoing contact authority, notes or automation changes."""

from datetime import timedelta

from fastapi import HTTPException

from .agenda_rules import require

GUIDE = """
Para uma decisão pontual da equipe autorizada pela titular, use o evento consultation
com service e em value a pergunta técnica objetiva, sem dados privados. Sem pergunta
pendente não abra tarefa. Não há envio automático. Só human_decision contém uma
resposta liberada para esta pessoa e este pedido. Confira a pergunta e as mudanças
antes de usá-la. Se ainda aplicável, selecione essa decisão com use_decision e o mesmo
service. Um preço individual em cents só vale para esse caso. Nova condição exige
nova análise. Isto não substitui transferência solicitada, pausa nem revisão de risco."""


def scope(events, context):
    technical = [e for e in events if e.kind in ("consultation", "use_decision")]
    if not technical:
        return None
    item = technical[0]
    if (
        len(technical) != 1
        or item.subject != "self"
        or item.condition is not None
        or not item.service
        or f"service:{item.service}" not in context
        or any(
            e.kind in ("decline", "revoke", "withdraw", "refuse", "handoff") or e.subject != "self"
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
        ):
            raise ValueError("question_scope")
        return dict(service=item.service, question=item.value.strip())
    decision = context.get("human_decision")
    if not decision or item.service != decision["service"]:
        raise ValueError("decision_expired")
    return None


def ask(db, batch, inbound, question, version):
    from . import tasks

    db.execute("SELECT revision FROM agenda_control FOR UPDATE")
    source = f"technical:{batch.customer}"
    saved = db.execute(
        "SELECT body FROM care_tasks WHERE source=? FOR UPDATE", (source,)
    ).fetchone()
    owner = db.execute("SELECT manager FROM agenda_control").fetchone()[0]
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
    row.update(
        action=question["question"],
        service=question["service"],
        due=batch.now.date().isoformat(),
        owner=row.get("owner") or owner,
        status="open",
        inbound=inbound,
        publication=version,
        expires=(batch.now + timedelta(hours=24)).isoformat(),
    )
    row.pop("decision", None)
    tasks._save(db, row, "Pergunta atualizada" if saved else "Aguardando decisão", batch.now)
    return row["id"]


def answer(db, row, form, now, actor):
    from . import crm
    from .crm_values import _plain
    from .memory_extract import SENSITIVE

    require(
        row["kind"] == "technical" and form.answer and form.answer.strip(),
        "Responda à pergunta técnica.",
    )
    manager = db.execute("SELECT manager FROM agenda_control").fetchone()[0]
    if row["owner"] not in ("", "Recepção", actor) and not (
        row["owner"] == "Gerência" and actor == manager
    ):
        raise HTTPException(403, "A decisão cabe à pessoa responsável.")
    require(not SENSITIVE.search(_plain(form.answer)), "Use somente informações para a cliente.")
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
    if (
        not lookup
        or lookup[2] != row["customer"]
        or lookup[1] != row["publication"]
        or crm.person(db, lookup[0]) != row["customer"]
    ):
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
    if batch.prior.get("blocked") or batch.prior.get("pending") or batch.prior.get("hold"):
        return
    match = db.execute(
        """SELECT t.body->'decision' FROM care_tasks t
        JOIN crm_turns r ON (t.body->>'inbound')=r.inbound::text
        JOIN messages m ON r.inbound=m.id
        JOIN message_processing p ON p.inbound_message_id=m.id
        JOIN message_processing n ON n.inbound_message_id=?
        WHERE t.source=? AND t.body->>'status'='done' AND t.body->>'customer'=?
        AND r.customer=? AND r.conversation=? AND r.publication=?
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


def pending_receipts(db, people, now):
    """Rebuild even if the process died between the visit commit and the next model call."""
    from . import tasks

    rows = db.execute("""SELECT a.inbound,a.state->'receipt',c.id,v.body,d.state,
        d.status_conflict,t.details::jsonb->>'status'
        FROM agenda_dialog a JOIN messages m ON m.id=a.inbound
        JOIN conversation_operation_ids i USING(conversation_id)
        JOIN agenda_records c ON c.kind='customers' AND c.body->>'conversation'=i.opaque_id
        JOIN agenda_records v ON v.kind='visits' AND v.id=a.state->'receipt'->>'id'
            AND coalesce(v.body->>'sender',v.body->>'customer')=c.id
        LEFT JOIN private_turns t ON t.inbound=a.inbound
        LEFT JOIN messages o ON o.in_reply_to_message_id=a.inbound AND o.direction='outbound'
        LEFT JOIN outbound_deliveries d ON d.outbound_message_id=o.id
        WHERE a.state->'receipt' IS NOT NULL
        AND (d.state IS NULL OR d.status_conflict<>0 OR d.state NOT IN
            ('accepted','sent','delivered','read'))""").fetchall()
    kinds = {
        "book": "Reserva",
        "cancel": "Cancelamento",
        "reschedule": "Remarcação",
        "confirm": "Confirmação",
    }
    for inbound, receipt, cid, visit, delivery, conflict, status in rows:
        if cid not in people:
            continue
        title = kinds.get(receipt.get("completed"), "Alteração")
        uncertain = conflict or delivery in {"unknown", "sending"}
        if uncertain:
            action = "Envio incerto. Concilie a entrega antes de qualquer contato."
        elif delivery in {"pending", "retryable"}:
            action = "Saída na fila. Confira o envio antes de intervir."
        elif not status:
            action = "Sem resposta final. Confira o processamento e a visita antes de responder."
        else:
            action = "Resposta retida. Confira a visita e assuma a conversa se necessário."
        if receipt["version"] != visit["version"]:
            action = "Visita alterada depois. " + action
        task = tasks._new(
            f"receipt:{inbound}",
            cid,
            f"{title} registrada · comunicação pendente",
            action,
            now.date().isoformat(),
            urgent=True,
            owner="Recepção",
            kind="communication",
        )
        task.update(visit=visit["id"], receiptVersion=receipt["version"])
        yield task
