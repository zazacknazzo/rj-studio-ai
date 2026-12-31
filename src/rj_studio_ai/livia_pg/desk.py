"""One sealed channel is the operational workspace. No projection into simulation."""

from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException

from rj_studio_ai.knowledge_versions import canonical

from . import agenda, agenda_chat, crm, crm_leads, inbox, memory, owner_session, pilot, tasks


def provision(db):
    from .ycloud import migrate_channel

    migrate_channel(db)
    if db.execute("SELECT 1 FROM livia_channel").fetchone():
        from .interpret import mode

        # An unchanged #49 channel must still be able to boot paused for
        # prepare-v2. Never add objects behind the seal on ordinary startup.
        tasks_ready, turns_ready = db.execute(
            "SELECT to_regclass('public.care_tasks'),to_regclass('public.crm_turns')"
        ).fetchone()
        if not tasks_ready or (mode() != "off" and not turns_ready):
            raise ValueError("Use paused prepare-v2 migration first")
        return
    migrate(db)


def migrate(db):
    from . import resumption

    resumption.migrate(db)
    # No publications, fake inbox or simulator settings on the channel.
    agenda.migrate(db)
    agenda_chat.migrate(db)
    crm.migrate(db)
    memory.migrate(db)
    tasks.migrate(db)
    db.execute("""CREATE TABLE IF NOT EXISTS private_turns (
        inbound bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
        ticket text UNIQUE NOT NULL, version bigint NOT NULL, control bigint NOT NULL,
        details text NOT NULL, review text
    )""")


def occurrence(db, inbound):
    """Only authenticated, ordered inbound facts can change a card or a visit."""
    row = db.execute(
        """SELECT r.message_occurred_at::timestamptz, NOT EXISTS (
              SELECT 1 FROM messages x JOIN inbound_event_receipts e
                ON e.provider=x.provider AND e.provider_message_id=x.provider_message_id
                AND e.channel_id=x.recipient_address AND e.customer_address=c.customer_address
              WHERE x.direction='inbound' AND x.conversation_id=m.conversation_id AND x.id<m.id
              AND e.message_occurred_at::timestamptz > r.message_occurred_at::timestamptz)
        FROM messages m JOIN conversations c ON c.id=m.conversation_id
        JOIN inbound_event_receipts r ON r.provider=m.provider
          AND r.provider_message_id=m.provider_message_id AND r.channel_id=m.recipient_address
          AND r.customer_address=c.customer_address
        WHERE m.direction='inbound' AND m.id=?
          AND r.message_occurred_at::timestamptz<=least(r.occurred_at::timestamptz,
                                                       r.received_at::timestamptz)
        ORDER BY r.id LIMIT 1""",
        (inbound,),
    ).fetchone()
    return row[0] if row and row[1] else None


def workspace(company):
    external = getattr(company, "external_channel", None)
    if external:
        channel = external.state.store
        desk = getattr(getattr(channel, "pg", None), "desk", None)
        if (
            desk
            and desk.store is channel
            and desk.company is company
            and desk.profile is company.profile
            and company.channel == "simulation-" + desk.company_key
            and desk.own_agenda == (channel.settings.v2_schedule == "internal")
        ):
            return desk
    return None


class ChannelDesk:
    agenda_enabled = True
    interactive = None

    def __init__(self, channel):
        self.store = channel
        self.company = channel.pg.gate.store
        self.profile = channel.pg.profile
        self.journal = channel.journal
        self.channel = channel.settings.ycloud_phone
        self.own_agenda = channel.settings.v2_schedule == "internal"
        self.company_key = channel.pg.gate.binding[0]

    def initialize(self):
        settings = self.store.settings
        agenda.manager(self, settings.v2_manager, settings.v2_zone)
        with self._connect() as db:
            if db.execute("SELECT manager,zone FROM agenda_control").fetchall() != [
                (settings.v2_manager, settings.v2_zone)
            ]:
                raise ValueError("Check the existing manager and timezone before switching")
            # Link only prior, authenticated participants. Never treat old chat
            # text as consent, identity, preference or a new sales opportunity.
            for opaque, phone in db.execute(
                """SELECT i.opaque_id,c.customer_address FROM conversations c
                   JOIN conversation_operation_ids i ON i.conversation_id=c.id
                   WHERE c.provider='ycloud' AND EXISTS (
                     SELECT 1 FROM messages m WHERE m.conversation_id=c.id
                     AND m.provider='ycloud' AND m.direction='inbound'
                     AND m.recipient_address=?)""",
                (self.channel,),
            ).fetchall():
                if (
                    self._contact_number(phone)
                    and sha256(phone.encode()).hexdigest() not in self.journal.revoked
                    and not crm._linked(db, opaque)
                ):
                    db.execute(
                        "INSERT INTO crm_contacts(id,conversation,phone) VALUES(?,?,?)",
                        (uuid4().hex, opaque, phone),
                    )

    def _connect(self):
        return self.store._connect()

    @property
    def revision(self):
        return self.journal.control_revision

    @property
    def paused(self):
        return self.journal.paused or self.journal.manual_only

    def can_schedule(self, *, reviewed_message=None):
        budget = self.journal.monthly_budget_status()
        if not (self.own_agenda and not self.paused and self.store.active() and budget):
            return False
        settings = self.store.settings
        if reviewed_message is not None and getattr(settings, "v2_reply", "legacy") == "free":
            from rj_studio_ai.ycloud_policy import call_key, logical_identity

            # The preview must allow for both remaining calls. At commit, require
            # their settled review for this inbound instead of two more calls.
            key = call_key(logical_identity(reviewed_message.provider_message_id), "reaudit")
            return (
                pilot.supervised(settings)
                and (
                    not owner_session.personal(settings)
                    or (owner_session.linked(settings) and owner_session.can_submit(self.store))
                )
                and key in self.journal.credits
                and self.journal.model_reservations.get(key, {}).get("revision") == self.revision
                and (
                    budget["available"]
                    or budget["block_reason"]
                    in {"monthly_model_cap_reached", "monthly_budget_exhausted"}
                )
            )
        return (
            budget["available"]
            and budget["monthly_model_cap"] - budget["models_reserved"] >= 2
            # A purchase is still authorized separately for each call. Never
            # commit knowing the window cannot cover narration and its audit.
            and owner_session.permits_call(
                self.store,
                "correction",
                dict(
                    input_tokens=self.store.settings.llm_input_token_budget,
                    output_tokens=self.store.settings.openai_max_output_tokens,
                ),
            )
        )

    def _contact_number(self, address):
        return owner_session.includes(self.store, address)

    def customer(self, opaque):
        with self._connect() as db:
            address = pilot.recipient(db, self.store.settings, opaque, live=self.store)
            if not address:
                raise ValueError("unverified_contact")
            return address

    def remember(self, inbound, result):
        from . import crm52

        # Keep receipt and context pointers. Private diagnostics and message
        # text stay outside this projection.
        details = dict(
            evidence={"agenda_proof": result["evidence"].get("agenda_proof")},
            care_snapshot=result.get("care_snapshot"),
            shown=result.get("shown", []),
        )
        if result.get("status") == "approved":
            details.update(status="approved", focus=crm52.pointers(result.get("focus")))
            if "receipt_reported" in result:
                details["receipt_reported"] = result["receipt_reported"] is True
            # CRM rechecks delivery, identity and publication before restoring a basket.
            if result.get("quote"):
                details["quote"] = result["quote"]
                if result.get("estimate_revision"):
                    details["estimate_revision"] = result["estimate_revision"]
        with self._connect() as db:
            if binding := crm_leads.bind_quote(db, inbound, result):
                details["quote_binding"] = binding
            db.execute(
                "INSERT INTO private_turns VALUES(?,?,?,?,?,NULL)",
                (inbound, uuid4().hex, self.profile.version, self.revision, canonical(details)),
            )

    def transfer(self, member, form, owners):
        if owner_session.personal(self.store.settings):
            raise HTTPException(403)
        agenda.allowed(form.owner in owners and form.owner != member["email"])
        member = {key: member[key] for key in ("email", "role", "company")}
        with self._connect() as db:
            data = inbox.read(
                self.company, member, inbox.Query(conversation=form.conversation), live=True
            )
            assigned = data.get("reply_mode") == "ready"
            recover = data.get("reply_mode") == "other" and agenda.manager_access(self, member)
            if form.review != data["cursor"] or not (assigned or recover):
                raise HTTPException(409)
            result = self.store.change_automation(
                form.conversation,
                "pause",
                form.operation,
                data["control"]["revision"],
                sha256(form.owner.encode()).hexdigest(),
            )
            db.execute(
                "INSERT INTO agenda_receipts VALUES (?,?,?,?::jsonb)",
                (
                    member["email"],
                    "transfer:" + form.operation,
                    inbox.digest(form.model_dump()),
                    canonical(
                        dict(
                            to=form.owner,
                            conversation=form.conversation,
                            revision=result["revision"],
                        )
                    ),
                ),
            )

    def chats(self, member):
        member = {key: member[key] for key in ("email", "role", "company")}
        # Reuse the review, owner, reply window and participant filters of the
        # strict sender. Read all pages against a single verified snapshot.
        if member["company"] != self.company_key:
            raise HTTPException(403)
        result = []
        with self._connect():
            query = inbox.Query()
            while True:
                page = inbox.read(self.company, member, query, live=True)
                for info in page["items"]:
                    data = inbox.read(
                        self.company, member, inbox.Query(conversation=info["id"]), live=True
                    )
                    messages = list(reversed(data["items"]))
                    for line in messages:
                        line["at"] = int(line["at"].timestamp() * 1000)
                    since = info["since"]
                    issue = (
                        dict(since=int(since.timestamp() * 1000), reason=info["reason"])
                        if since
                        else None
                    )
                    result.append(
                        dict(
                            id=info["id"],
                            name=info["name"],
                            messages=messages,
                            pending=info["pending"],
                            issue=issue,
                            processing=False,
                            manual=info["paused"],
                            control="human" if info["paused"] else "waiting" if since else "auto",
                            action="release"
                            if data.get("action") == "return"
                            else data.get("action"),
                            can_reply=data.get("can_reply", False),
                            reply_mode=data.get("reply_mode") or "blocked",
                            transferable=data.get("reply_mode") == "ready"
                            and not owner_session.personal(self.store.settings),
                            resume_pending=data.get("resume_pending", False),
                            preparing_suggestion=data.get("preparing_suggestion", False),
                            recover=data.get("recover", False),
                            review=data["cursor"],
                            suggestion=data.get("suggestion"),
                            suggestible=data.get("suggestible"),
                            at=int(info["at"].timestamp() * 1000),
                        )
                    )
                if not page["next"]:
                    return result
                query = inbox.Query(after=page["next"], cursor=page["cursor"])

    def present(self, member, data):
        chats = self.chats(member)
        before = self.journal.db_digest
        queue = tasks.snapshot(self, member, chats)
        # A newly persisted task advances the seal. Do not return pre-commit
        # cursors which would make the first click fail.
        if chats and before != self.journal.db_digest:
            current = {c["id"]: c for c in self.chats(member)}
            for c in chats:
                c["review"] = current[c["id"]]["review"]
        data.update(
            agenda=True,
            queue=queue,
            chats=chats,
            connectedCare=True,
            canBook=queue["crm"]["canBook"],
            externalAgenda=not self.own_agenda,
            counts=dict(
                active=len(chats), paused=sum(c["manual"] for c in chats), pending=queue["count"]
            ),
        )
        return data
