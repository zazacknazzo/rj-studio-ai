"""Private V2 memory. The authoritative state, permissions and revocations stay in PG."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import Field

from . import agenda, embeddings
from .agenda_forms import Ref
from .catalog import Form


def migrate(db):
    # Only a database owner can install the optional extension. Missing packages must
    # leave a usable, explicitly text-only workspace. Never rewrite schema001.sql.
    db.execute("""
        CREATE TABLE IF NOT EXISTS care_memory (
            id text PRIMARY KEY, customer text NOT NULL, topic text NOT NULL,
            title text NOT NULL, value text NOT NULL, kind text NOT NULL,
            inbound bigint REFERENCES messages(id) ON DELETE CASCADE,
            visit text, recorded_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
            state text NOT NULL DEFAULT 'active'
                CHECK (state IN ('active','corrected','inactive','deleted','expired')),
            field_version bigint, version bigint NOT NULL DEFAULT 1,
            allowed boolean NOT NULL, edited_by text,
            words tsvector GENERATED ALWAYS AS
              (to_tsvector('portuguese',title || ' ' || value)) STORED
        );
        ALTER TABLE care_memory ADD COLUMN IF NOT EXISTS reviewed_at timestamptz;
        CREATE INDEX IF NOT EXISTS memory_person ON care_memory (customer,topic);
        CREATE INDEX IF NOT EXISTS memory_words ON care_memory USING gin(words);
        CREATE TABLE IF NOT EXISTS memory_events (
            inbound bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
            customer text NOT NULL, stamp timestamptz NOT NULL, result text NOT NULL
        );
        CREATE INDEX IF NOT EXISTS memory_recent ON memory_events(customer,stamp DESC);
        CREATE TABLE IF NOT EXISTS memory_usage (
            purpose text PRIMARY KEY, runs bigint NOT NULL, failed bigint NOT NULL,
            milliseconds bigint NOT NULL, cost_microbrl bigint NOT NULL DEFAULT 0
        )
    """)
    if db.execute("SELECT 1 FROM pg_available_extensions WHERE name='vector'").fetchone():
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute("""
            CREATE TABLE IF NOT EXISTS memory_embeddings (
                id text PRIMARY KEY REFERENCES care_memory(id) ON DELETE CASCADE,
                version bigint NOT NULL, model text NOT NULL, embedding vector(384) NOT NULL
            )
        """)


def _metric(db, purpose, start, failed=False):
    db.execute(
        """INSERT INTO memory_usage(purpose,runs,failed,milliseconds) VALUES(?,1,?,?)
        ON CONFLICT(purpose) DO UPDATE SET runs=memory_usage.runs+1,
        failed=memory_usage.failed+excluded.failed,
        milliseconds=memory_usage.milliseconds+excluded.milliseconds""",
        (purpose, int(failed), round((perf_counter() - start) * 1000)),
    )


def _vectors(db):
    return db.execute("SELECT to_regclass('public.memory_embeddings')").fetchone()[0] is not None


def _purge(db, customer):
    db.execute(
        """UPDATE care_memory SET value='',title='',state='expired',reviewed_at=now(),
        version=version+1, allowed=false, visit=NULL, edited_by=NULL
        WHERE customer=? AND expires_at<=now() AND state NOT IN ('expired','deleted')""",
        (customer,),
    )
    if _vectors(db):
        db.execute(
            """DELETE FROM memory_embeddings e USING care_memory m
            WHERE m.id=e.id AND m.customer=? AND (m.version<>e.version OR NOT m.allowed
              OR m.state NOT IN ('active','corrected') OR m.expires_at<=now())""",
            (customer,),
        )


def unlink(db, customer):
    db.execute(
        """UPDATE care_memory SET state='inactive',allowed=false,reviewed_at=now(),version=version+1
        WHERE customer=? AND state IN ('active','corrected')""",
        (customer,),
    )
    _purge(db, customer)


def _insert(
    db,
    customer,
    topic,
    title,
    value,
    kind,
    stamp,
    days,
    *,
    allowed=True,
    inbound=None,
    visit=None,
    field_version=None,
):
    uid = uuid4().hex
    db.execute(
        """INSERT INTO care_memory
        (id,customer,topic,title,value,kind,inbound,visit,recorded_at,expires_at,allowed,field_version)
        VALUES(?,?,?,?,?,?,?,?,?,?,?::int::boolean,?)""",
        (
            uid,
            customer,
            topic,
            title,
            value,
            kind,
            inbound,
            visit,
            stamp,
            stamp + timedelta(days=min(days or 730, 730)),
            allowed and kind != "hypothesis",
            field_version,
        ),
    )
    return uid


def seed(
    db, customer, title, value, *, visit=None, days_ago=60, days=None, kind="episode", allowed=True
):
    """For the isolated, synthetic demo only. A visit ID is not proof of attendance."""
    stamp = datetime.now(UTC) - timedelta(days=days_ago)
    return _insert(
        db, customer, uuid4().hex, title, value, kind, stamp, days, allowed=allowed, visit=visit
    )


def values(db, person_id, *, include_internal=False):
    from . import crm

    fields = {
        f["id"]: f["version"]
        for f in crm.fields(db)
        if include_internal or (f["visibility"] == "care" and f["use"])
    }
    rows = db.execute(
        """SELECT topic,value,field_version FROM care_memory WHERE customer=?
        AND expires_at>now() AND state IN ('active','corrected')
        AND kind='field' AND (allowed OR ?=1) ORDER BY recorded_at,id""",
        (person_id, include_internal),
    )
    return {k: v for k, v, version in rows if fields.get(k) == version}


def manager_values(db, definitions):
    """Bulk view only for the authorized manager's customer list."""
    rows = db.execute(
        """SELECT customer,topic,value,field_version FROM care_memory
        WHERE kind='field' AND expires_at>now() AND state IN ('active','corrected')
        ORDER BY recorded_at,id"""
    )
    result = {}
    for customer, topic, value, version in rows:
        if definitions.get(topic, {}).get("version") == version:
            result.setdefault(customer, {})[topic] = value
    return result


def fingerprint(db, conversation):
    from . import crm, crm_turn
    from .interpret import mode

    person = crm.person(db, conversation)
    if not person:
        return None
    revisions = db.execute(
        """SELECT m.id,m.version,v.body->>'version' FROM care_memory m
        LEFT JOIN agenda_records v ON v.id=m.visit AND v.kind='visits'
        WHERE m.customer=? AND m.expires_at>clock_timestamp() AND m.allowed
        AND m.state IN ('active','corrected') ORDER BY m.id""",
        (person,),
    ).fetchall()
    declined = db.execute(
        "SELECT EXISTS (SELECT 1 FROM memory_events WHERE customer=? AND result='refused')",
        (person,),
    ).fetchone()[0]
    source = (person, revisions, crm.context(db, person), declined)
    if mode() == "contextual":
        # Descriptors and active opportunities are part of the contextual
        # author input. Invalidate even when only a permission changed.
        source += (
            crm_turn._version(db, person),
            [(f["id"], f["version"]) for f in crm.fields(db)],
            db.execute(
                """SELECT t.body->>'version', a.manager, g.body->>'version',
                    (t.body->>'expires')::timestamptz > clock_timestamp()
                FROM care_tasks t CROSS JOIN agenda_control a
                LEFT JOIN agenda_records g ON g.kind='grants' AND g.id=t.body->>'owner'
                WHERE t.source=? AND t.body->>'status'='done' AND t.body->'decision' IS NOT NULL""",
                ("technical:" + person,),
            ).fetchone(),
        )
    return sha256(json.dumps(source, sort_keys=True, default=str).encode()).hexdigest()


class Review(Form):
    id: Ref
    customer: Ref
    version: int = Field(ge=1)
    action: Literal["restrict", "allow", "correct", "deactivate", "delete"]
    value: str | None = Field(default=None, min_length=1, max_length=240)


def _visible_visits(store, db, member, customer, *, lock=False):
    # An episode can describe several services in prose. It cannot be safely
    # split like a grid item, so require access to the entire linked visit.
    book = agenda.Book(store, db, member, lock=lock)
    agenda.allowed(book.care)
    return [
        v["id"]
        for v in book.state["visits"].values()
        if v["customer"] == customer
        and v["items"]
        and all(book.can(i["staff"], "read") for i in v["items"])
    ]


def _profile(db, customer, visible_visits, ids=None):
    _purge(db, customer)
    rows = db.execute(
        """SELECT c.id,c.version,c.title,c.value,c.kind,c.state,c.recorded_at,c.expires_at,
        c.allowed AND (c.kind<>'field' OR coalesce(
            f.body->>'visibility'='care' AND (f.body->>'use')::boolean
            AND (f.body->>'version')::bigint=c.field_version,false)),
        c.visit,m.body,c.edited_by FROM care_memory c
        LEFT JOIN messages m ON m.id=c.inbound
        LEFT JOIN crm_fields f ON c.kind='field' AND f.id=c.topic
        WHERE c.customer=? AND c.state NOT IN ('deleted','expired')
        AND c.expires_at>clock_timestamp() AND (?=1 OR c.id=ANY(?::text[]))
        AND (c.visit IS NULL OR c.visit=ANY(?::text[]))
        ORDER BY c.recorded_at DESC, c.id LIMIT 150""",
        (customer, ids is None, ids or [], visible_visits),
    )
    memories = []
    for (
        uid,
        version,
        title,
        value,
        kind,
        state,
        stamp,
        expiry,
        allowed,
        visit,
        body,
        editor,
    ) in rows:
        source = "Conversa · " + body[:180] if body else "Histórico da equipe"
        if visit:
            source = "Visita vinculada · " + source
        if editor:
            source += " · Revisada pela equipe"
        confidence = (
            "Conferida"
            if state == "corrected"
            else ("A confirmar" if kind == "hypothesis" else "Declarada")
        )
        memories.append(
            dict(
                id=uid,
                version=version,
                title=title,
                value=value,
                kind=kind,
                state=state,
                recorded_at=stamp,
                expires_at=expiry,
                allowed=allowed,
                visit=visit,
                source=source,
                confidence=confidence,
            )
        )
    return dict(memories=memories, semantic=_vectors(db) and embeddings.available())


def review(db, form, actor, *, visible_visits=None):
    row = db.execute(
        """SELECT kind,topic,state,allowed,value,field_version,visit FROM care_memory
        WHERE customer=? AND id=? AND version=? AND state NOT IN ('deleted','expired')
        AND expires_at>clock_timestamp() FOR UPDATE""",
        (form.customer, form.id, form.version),
    ).fetchone()
    if not row or (row[2] == "inactive" and form.action != "delete"):
        raise HTTPException(409, "A memória mudou. Abra a ficha novamente.")
    kind, topic, state, allowed, value, field_version, visit = row
    if visible_visits is not None and visit:
        agenda.allowed(visit in visible_visits)
    if form.action == "delete":
        # Keep the tombstone and source reference to prevent replay, never the text.
        db.execute(
            """UPDATE care_memory SET title='',value='',visit=NULL,edited_by=NULL,reviewed_at=now(),
        state='deleted',allowed=false,version=version+1 WHERE id=?""",
            (form.id,),
        )
        _purge(db, form.customer)
        return
    if form.action == "deactivate":
        state, allowed = "inactive", False
    if form.action == "restrict":
        allowed = False
    if form.action == "allow":
        if kind == "hypothesis":
            raise HTTPException(409, "Confira e corrija a informação antes de liberar.")
        allowed = True
    if form.action == "correct":
        if not form.value:
            raise HTTPException(422, "Informe a correção.")
        value, state = form.value, "corrected"
        if kind == "hypothesis":
            kind = "preference"
    if kind == "field" and form.action in ("allow", "correct"):
        from . import crm

        field = next((f for f in crm.fields(db) if f["id"] == topic), None)
        if not field or field["version"] != field_version:
            raise HTTPException(409, "O campo mudou. Confira os dados do cadastro.")
        if form.action == "allow":
            agenda.allowed(field["visibility"] == "care" and field["use"])
        if form.action == "correct":
            from .crm_fields import checked

            value = checked(field, value)
    db.execute(
        """UPDATE care_memory SET value=?,state=?,kind=?,allowed=?::int::boolean,
        version=version+1,reviewed_at=now(),edited_by=? WHERE id=?""",
        (value, state, kind, allowed, actor, form.id),
    )
    _purge(db, form.customer)


def _exists(db, customer):
    return bool(
        db.execute(
            """SELECT 1 FROM agenda_records WHERE kind='customers' AND id=?
        UNION ALL SELECT 1 FROM crm_contacts WHERE id=?""",
            (customer, customer),
        ).fetchone()
    )


class Lookup(Form):
    customer: Ref
    query: str = Field(min_length=1, max_length=300)


def install(app, access):
    @app.post("/api/memory/search")
    def lookup(request: Request, form: Lookup):
        from . import crm

        with access(request) as (store, member), store._connect() as db:
            agenda.allowed(not agenda.restricted(store, member))
            customer = form.customer
            if not _exists(db, customer):
                raise HTTPException(404, "Ficha indisponível.")
            profile = crm._profile(db, customer)
            agenda.allowed(
                not profile.get("identityReview") and profile.get("kind", "customer") == "customer"
            )
            start = perf_counter()
            rebuild(store, customer=customer, limit=8)
            vector = embeddings.encode(form.query) if _vectors(db) else None
            result = dict(results=[], semantic=False, ambiguous=False)
            scope = _visible_visits(store, db, member, customer)
            rows = search(db, customer, form.query, vector, status=result, visible_visits=scope)
            visits = set()
            matches = _profile(db, customer, scope, [row[0] for row in rows])["memories"]
            current = {item["id"]: item for item in matches if item["allowed"]}
            for uid, _, _, kind, _, receipt, *_ in rows:
                if uid not in current:
                    continue
                visit = None
                if kind == "episode" and receipt:
                    visit = dict(
                        id=receipt["id"],
                        day=receipt["day"],
                        services=[i["name"] for i in receipt["items"][:5]],
                    )
                    visits.add(visit["id"])
                result["results"].append(dict(current[uid], visit=visit))
            result["ambiguous"] = len(visits) > 1
            _metric(db, "lookup", start, not result["semantic"])
            return result

    @app.get("/api/memory/{customer}")
    def profile(request: Request, customer: Ref):
        with access(request) as (store, member), store._connect() as db:
            agenda.allowed(not agenda.restricted(store, member))
            if not _exists(db, customer):
                raise HTTPException(404, "Ficha indisponível.")
            return _profile(db, customer, _visible_visits(store, db, member, customer))

    @app.post("/api/memory")
    def update(request: Request, form: Review):
        with access(request, True) as (store, member), store._connect() as db:
            agenda.allowed(not agenda.restricted(store, member))
            if not _exists(db, form.customer):
                raise HTTPException(404, "Ficha indisponível.")
            scope = _visible_visits(store, db, member, form.customer, lock=True)
            review(db, form, member["email"], visible_visits=scope)
            return _profile(db, form.customer, scope)


def _same_value(topic, old, new):
    from .crm_values import _plain

    def value(text):
        words = _plain(text).split()
        if topic == "period" and words and words[0] in {"a", "de", "pela", "no"}:
            words.pop(0)
        return words

    return value(old) == value(new)


def _remember(db, opaque, inbound):
    from . import crm, memory_extract
    from .agenda_chat import _plain

    person = crm.person(db, opaque)
    if not person:
        return
    # messages.created_at dates ingestion. A late notification must retain
    # the original message time, including after an erasure or a correction.
    row = db.execute(
        """SELECT m.body,r.message_occurred_at::timestamptz,m.conversation_id
        FROM messages m JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        JOIN conversations c ON c.id=m.conversation_id
        JOIN inbound_event_receipts r ON r.provider=m.provider
            AND r.provider_message_id=m.provider_message_id AND r.channel_id=m.recipient_address
            AND r.customer_address=c.customer_address
        WHERE i.opaque_id=? AND m.id=? AND m.direction='inbound'
        AND r.message_occurred_at::timestamptz<=least(r.occurred_at::timestamptz,
                                                     r.received_at::timestamptz)
        ORDER BY r.id LIMIT 1""",
        (opaque, inbound),
    ).fetchone()
    if not row:
        return
    body, stamp, conversation = row
    recorded = db.execute(
        """INSERT INTO memory_events(inbound,customer,stamp,result)
           SELECT ?,?,?,CASE WHEN EXISTS
           (SELECT 1 FROM memory_events WHERE customer=? AND (stamp,inbound)>(?,?))
           THEN 'late' ELSE 'ignored' END
           ON CONFLICT DO NOTHING RETURNING result""",
        (inbound, person, stamp, person, stamp, inbound),
    ).fetchone()
    if not recorded or recorded[0] == "late":
        return
    _purge(db, person)
    previous = db.execute(
        """SELECT m.body,m.direction,e.customer,e.result FROM messages m
           LEFT JOIN memory_events e ON e.inbound=m.id
           WHERE m.conversation_id=? AND m.id<? AND coalesce(e.stamp,m.created_at::timestamptz)
           BETWEEN ?::timestamptz-interval '2 minutes' AND ?::timestamptz
           AND NOT EXISTS (SELECT 1 FROM human_message_context h
                 WHERE h.conversation_id=m.conversation_id
                 AND h.received_at::timestamptz>=m.created_at::timestamptz)
           ORDER BY m.id DESC LIMIT 1""",
        (conversation, inbound, stamp, stamp),
    ).fetchone()
    if previous and previous[1:] == ("inbound", person, "ignored"):
        fragment = previous[0].strip(" .!")
        if memory_extract.FRAGMENT.fullmatch(_plain(fragment)):
            body = fragment + " " + body
    if memory_extract.REFUSAL.search(_plain(body)):
        db.execute("UPDATE memory_events SET result='refused' WHERE inbound=?", (inbound,))
        return
    services = crm.active_services(db, person)
    overrides = crm.overrides(db, person)
    fields = [
        f
        for f in crm.fields(db)
        if f["id"] not in overrides and (not f["services"] or services.intersection(f["services"]))
    ]
    saved = late = 0
    facts = memory_extract.candidates(body, fields)
    facts.update(memory_extract.episode(db, person, body))
    for topic, fact in facts.items():
        # A delayed duplicate can have a new provider ID. An erasure or review
        # supersedes all prior messages, even ones newer than the original fact.
        old = db.execute(
            """SELECT id,greatest(recorded_at,
                   CASE WHEN state='expired' THEN expires_at ELSE reviewed_at END),
                   edited_by,value FROM care_memory
               WHERE customer=? AND topic=? ORDER BY recorded_at DESC LIMIT 1""",
            (person, topic),
        ).fetchone()
        if old and old[1] >= stamp:
            late += 1
            continue
        revoke = fact.pop("revoke", False)
        if old and old[2] and not revoke:
            continue
        if old and (not revoke or _same_value(topic, old[3], fact["value"])):
            db.execute(
                """UPDATE care_memory SET state='inactive',version=version+1,allowed=false,
                   reviewed_at=? WHERE id=? AND state IN ('active','corrected')""",
                (stamp, old[0]),
            )
        if not revoke:
            _insert(db, person, topic, stamp=stamp, inbound=inbound, **fact)
            saved += 1
    if late or saved:
        db.execute(
            "UPDATE memory_events SET result=? WHERE inbound=?",
            ("late" if late else "saved", inbound),
        )
    _purge(db, person)


def observe(db, opaque, inbound):
    """Bounded local extraction, no model or network in the ingress transaction."""
    start = perf_counter()
    failed = False
    try:
        with db._db.transaction():
            _remember(db, opaque, inbound)
    except Exception:
        # Preserve the inbound even when a malformed optional fact cannot be recorded.
        failed = True
    _metric(db, "extract", start, failed)


_VERIFIED = """
        LEFT JOIN agenda_records v ON v.kind='visits' AND v.id=m.visit
            AND v.body->>'status'='done' AND v.body->>'customer'=m.customer
            AND coalesce(v.body->>'sender',m.customer)=m.customer
            AND (v.body->>'day')::date <=
                (now() AT TIME ZONE (SELECT zone FROM agenda_control))::date
        LEFT JOIN crm_profiles p ON p.id=m.customer
"""
_ALLOWED = """
        m.allowed AND m.expires_at>clock_timestamp() AND m.state IN ('active','corrected')
        AND m.kind IN ('episode','preference','temporary')
        AND coalesce(p.body->>'kind','customer')='customer'
        AND coalesce(p.body->>'identityReview','false')='false'
        AND (m.kind<>'episode' OR v.id IS NOT NULL)
"""


def rebuild(store, *, customer=None, limit=500, force=False):
    """Index a bounded batch outside the writer lock. Recheck version on write."""
    start = perf_counter()
    with store._connect() as db:
        if not _vectors(db):
            return 0
        if customer:
            _purge(db, customer)
        rows = db.execute(
            f"""
            SELECT m.id,m.version,m.title,m.value FROM care_memory m
            LEFT JOIN memory_embeddings e USING(id)
            {_VERIFIED} WHERE {_ALLOWED}
              AND (? IS NULL OR m.customer=?)
              AND (?=1 OR e.version IS DISTINCT FROM m.version OR e.model<>?)
            ORDER BY m.recorded_at DESC,m.id LIMIT ?""",
            (customer, customer, force, embeddings.REVISION, limit),
        ).fetchall()
    written = 0
    for uid, version, title, value in rows:
        vector = embeddings.encode(title + " · " + value)
        with store._connect() as db:
            if not vector:
                _metric(db, "embedding", start, True)
                break
            written += db.execute(
                f"""INSERT INTO memory_embeddings(id,version,model,embedding)
                SELECT m.id,m.version,?,?::vector FROM care_memory m {_VERIFIED}
                WHERE m.id=? AND m.version=? AND {_ALLOWED}
                ON CONFLICT(id) DO UPDATE SET model=excluded.model,
                  version=excluded.version,embedding=excluded.embedding""",
                (embeddings.REVISION, vector, uid, version),
            ).rowcount
            _metric(db, "embedding", start)
        start = perf_counter()
    return written


# RRF over an exact, pre-scoped cosine scan and Portuguese full text. Recall matters
# more than approximate indexing at this number of records per individual.
_SEARCH = """
    WITH query AS (
        SELECT to_tsquery('simple', string_agg(quote_literal(term),' | ')) AS terms
        FROM unnest(tsvector_to_array(to_tsvector('portuguese',?))) term
    ), eligible AS MATERIALIZED (
        SELECT m.*,v.body AS receipt FROM care_memory m
{verified}
        WHERE m.customer=? AND {allowed}
          AND (?=1 OR m.visit IS NULL OR m.visit=ANY(?::text[]))
    ), lexical AS (
        SELECT id, row_number() OVER (
            ORDER BY ts_rank_cd(words,terms) DESC,recorded_at DESC,id
        ) AS ranking
        FROM eligible CROSS JOIN query WHERE words @@ terms
    ), semantic AS (
        {semantic}
    )
    SELECT e.id,e.title,e.value,e.kind,e.recorded_at,e.receipt,
        coalesce(1.0/(10+l.ranking),0)+coalesce(1.0/(10+s.ranking),0)
        + 0.003/(1+extract(epoch FROM now()-e.recorded_at)/8640000)
        + CASE WHEN e.receipt IS NOT NULL OR e.state='corrected' THEN 0.003 ELSE 0 END AS score,
        l.ranking,s.ranking
    FROM eligible e LEFT JOIN lexical l USING(id) LEFT JOIN semantic s USING(id)
    WHERE l.ranking<=8 OR s.ranking<=8
    ORDER BY score DESC,e.recorded_at DESC,e.id LIMIT 3
"""
_VECTOR = """
    SELECT id,row_number() OVER (ORDER BY distance,id) AS ranking
    FROM (SELECT e.id,x.embedding <=> ?::vector AS distance
        FROM eligible e JOIN memory_embeddings x USING(id)
        WHERE x.version=e.version AND x.model=?) distances
    WHERE distance<=0.66
"""
_NO_VECTOR = "SELECT NULL::text AS id, NULL::bigint AS ranking WHERE false"


def search(db, customer, query, vector, *, status=None, expand=True, visible_visits=None):
    """Internal lookup only. No route accepts an arbitrary search scope or a vector."""
    # Portuguese stemming does not link derivatives such as seco/ressecado.
    # Expand only in the retrieval query. A related term never proves a visit.
    import re

    from .crm_values import _plain

    terms = query[:600]
    if expand:
        for pattern, expansion in (
            (r"\b(?:res)?sec(?:[oa]s?|ad[oa]s?|amento)\b", "ressecado seco ressecamento"),
            (r"\b(?:colacao|diploma|formatura)\b", "formatura diploma colação"),
        ):
            if re.search(pattern, _plain(terms)):
                terms += " " + expansion
    args = (terms, customer, visible_visits is None, visible_visits or [])
    if vector and _vectors(db):
        try:
            with db._db.transaction():
                found = db.execute(
                    _SEARCH.format(verified=_VERIFIED, allowed=_ALLOWED, semantic=_VECTOR),
                    (*args, vector, embeddings.REVISION),
                ).fetchall()
                if status is not None:
                    status["semantic"] = True
                return found
        except Exception:
            # Missing or invalid extension. Roll back only the optional query.
            pass
    return db.execute(
        _SEARCH.format(verified=_VERIFIED, allowed=_ALLOWED, semantic=_NO_VECTOR), args
    ).fetchall()


def _safe_history(db, person, opaque, args, *, boundary=None):
    """Do not reintroduce an obsolete value via a verbatim replay or an assistant echo."""
    from . import crm

    # A changed link, manual override or field policy invalidates the old dialogue
    # window. Keep only turns after the last affected source and its reply.
    current = values(db, person).keys() - crm.overrides(db, person)
    rows = db.execute(
        """
        SELECT greatest(m.reviewed_at, m.recorded_at,x.created_at::timestamptz),
               m.state,m.allowed,m.kind,m.topic,
               m.customer,m.expires_at<=now()
        FROM care_memory m LEFT JOIN messages x ON x.id=m.inbound
        LEFT JOIN conversation_operation_ids i ON i.conversation_id=x.conversation_id
        WHERE i.opaque_id=? OR m.customer=?""",
        (opaque, person),
    )
    hidden = [
        stamp
        for stamp, state, allowed, kind, topic, owner, expired in rows
        if not allowed
        or state != "active"
        or expired
        or owner != person
        or (kind == "field" and topic not in current)
    ]
    # History is ordered by receipt. A delayed source may otherwise return
    # through a later chat prompt even though the structured write was blocked.
    delayed = db.execute(
        """SELECT max(m.created_at::timestamptz) FROM memory_events e
        JOIN messages m ON m.id=e.inbound
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        WHERE i.opaque_id=? AND e.result='late'""",
        (opaque,),
    ).fetchone()[0]
    if delayed:
        hidden.append(delayed)
    if boundary:
        hidden.append(boundary)
    if hidden:
        from zoneinfo import ZoneInfo

        zone = ZoneInfo(args.get("zone", "America/Sao_Paulo"))
        cutoff = max(hidden).astimezone(zone).strftime("%Y-%m-%d %H:%M:%S.%f")
        times = args.get("timestamps", [])
        offset = next(
            (
                i
                for i, stamp in enumerate(times)
                if stamp and stamp > cutoff and args["history"][i]["role"] == "user"
            ),
            len(args["history"]),
        )
        args["history"] = args["history"][offset:]
        args["timestamps"] = times[offset:]


def _reference(query):
    import re

    from .agenda_chat import _plain

    return bool(
        re.search(
            r"\b(?:aquel[ae]s?|antes (?:do|da)|anterior|ultima vez|lembra|repetir|"
            r"(?:o|a) mesm[oa]|"
            r"igual|fiz|feito|fizeram|ocasiao|de novo|outra vez|como ficou|pintei|"
            r"estava|tratamos|(?:como|qual|que) (?:era|foi)|lembro|fiquei|cortei|"
            r"usei|tinha|escolhi|comprei|cuidaram|retornei)\b",
            _plain(query),
        )
    )


def _episode_query(query, history):
    """Carry a reference across a short chain of comparisons, never across a new topic."""
    import re

    from . import memory_extract
    from .crm_values import _plain

    def relative(utterance):
        # The reference can be comparative without naming any past service.
        return re.search(
            r"\b(?:parecid\w*|(?:mais|menos|um pouco|bem) (?!de |do |da |um |uma )[a-z]+|"
            r"[oa] mesm[oa]|"
            r"[dn]ess[ae]|igual|ess[ae] (?:tom|cor|vez)|assim)\b|(?:^| )\+ *[a-z]",
            _plain(utterance),
        )

    if memory_extract.ambiguous(query):
        return None
    if _reference(query) and not re.search(r"\b(?:igual|[oa] mesm[oa])\b", _plain(query)):
        return query
    if relative(query):
        for item in reversed(history[-6:]):
            if item["role"] != "user":
                continue
            past = item["content"]
            if memory_extract.ambiguous(past):
                break
            if _reference(past):
                return past
            if not relative(past):
                break
    return query if _reference(query) else None


def enrich(store, inbound_id, args):
    """Attach only authorized, current data. Never alter an offer or a booking."""
    from . import crm, memory_extract

    if not getattr(store, "agenda_enabled", getattr(store, "agenda_demo", False)):
        return None
    query = args["message"]
    with store._connect() as db:
        if not db.execute("SELECT to_regclass('public.care_memory')").fetchone()[0]:
            return None
        record = db.execute(
            """
            SELECT i.opaque_id FROM messages m JOIN conversation_operation_ids i
            ON m.conversation_id=i.conversation_id WHERE m.id=? AND m.direction='inbound'""",
            (inbound_id,),
        ).fetchone()
        if not record:
            return None
        opaque = record[0]
        person = crm.person(db, opaque)
        if not person or memory_extract.ambiguous(query):
            args.update(history=[], timestamps=[], pending_request=None)
            return None
        _safe_history(db, person, opaque, args)
        # A beneficiary change breaks the chain of references, including the
        # assistant's subsequent reply. Do not replay a third party's turn.
        start_at = 0
        for i, past in enumerate(args["history"]):
            if past["role"] == "user" and memory_extract.ambiguous(past["content"]):
                start_at = i + 1
        if start_at:
            while start_at < len(args["history"]) and args["history"][start_at]["role"] != "user":
                start_at += 1
            args["history"] = args["history"][start_at:]
            args["timestamps"] = args.get("timestamps", [])[start_at:]
        if args["facts"].get("agenda_proof", {}).get("kind") in {
            "receipt",
            "candidate",
            "check",
            "options",
            "which",
            "list",
            "confirm_name",
            "need_name",
        }:
            return None
        historical = _episode_query(query, args.get("history", []))
        semantic = historical and _vectors(db)
    start = perf_counter()
    if semantic:
        rebuild(store, customer=person, limit=8)
    vector = embeddings.encode(historical) if semantic else None
    with store._connect() as db:
        if crm.person(db, opaque) != person:
            args.update(history=[], timestamps=[], pending_request=None)
            return None
        _purge(db, person)
        _safe_history(db, person, opaque, args)
        context = {}
        fields = crm.context(db, person).get("fields", [])
        if fields:
            context["fields"] = fields[:10]
        rows = db.execute(
            """
            SELECT title,value,recorded_at FROM care_memory
            WHERE customer=? AND state IN ('active','corrected') AND allowed
            AND kind IN ('preference','temporary') AND expires_at>clock_timestamp()
            ORDER BY recorded_at DESC,id LIMIT 3""",
            (person,),
        ).fetchall()
        if rows:
            context["facts"] = [
                dict(title=t, value=v, date=d.date().isoformat()) for t, v, d in rows
            ]
        if historical:
            found = search(db, person, historical, vector)
            visits = {}
            # If lexical search and the independent multilingual encoder
            # both match, discard weaker single-modality distractors. Keep
            # all competing corroborated visits, however old.
            corroborated = [r for r in found if r[5] and r[7] and r[8]]
            for _, title, detail, kind, _, receipt, *_ in corroborated or found:
                if kind == "episode" and receipt and receipt["id"] not in visits:
                    visits[receipt["id"]] = dict(
                        day=receipt["day"],
                        title=title,
                        detail=detail,
                        services=[i["name"] for i in receipt["items"][:5]],
                    )
            # Multiple plausible matches never become a guessed appointment.
            context["clarify"] = len(visits) != 1
            if len(visits) == 1:
                context["visits"] = list(visits.values())
            _metric(db, "search", start, not vector)
        if context:
            args["facts"]["care_context"] = context
            return opaque, fingerprint(db, opaque)
    return None


def unchanged(db, token):
    if not token:
        return True
    opaque, expected = token
    return fingerprint(db, opaque) == expected
