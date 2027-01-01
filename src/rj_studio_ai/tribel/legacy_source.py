"""Cold reader for a verified, connected V2 installation. No application boot."""

import fcntl
import hashlib
import os
import re
import stat
import time
from collections.abc import Callable
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

import psycopg
from nacl.secret import Aead

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import (
    cluster,
    driver,
    gateway,
    identity,
    linked_online,
    pilot,
    studio,
    ycloud,
)
from rj_studio_ai.waha_monthly_budget import period
from rj_studio_ai.ycloud_live import channel_scope
from rj_studio_ai.ycloud_policy import YCloudJournal

from . import archive_data, refusals, source_files
from .archive_data import check
from .storage import directory, private


@dataclass(frozen=True, repr=False)
class Origin:
    access: Path
    profile: Path
    channels: Path
    config: linked_online.LinkedConfig
    socket: Path | None = None
    config_path: Path | None = None

    @classmethod
    def read(cls, root, config, *, socket=None):
        if os.getenv("TRIBEL_PACKAGED") == "1":
            check(socket is not None)
        check(root.is_absolute() and root.resolve() == root)
        directory(root)
        return cls(
            root / "access",
            root / "profile",
            root / "channels",
            linked_online.LinkedConfig.read(config),
            socket,
            config,
        )


@dataclass(frozen=True, repr=False)
class Snapshot:
    access: object
    profile: object
    linked: object
    key: str
    name: str
    members: dict
    phone: str
    waba: str
    stops: frozenset
    month: str
    used: int
    estimated: int
    cap: int
    seals: dict
    counts: dict
    ledger: dict
    guard: Callable
    prior_seen: frozenset

    def captured(self, month):
        check(isinstance(month, str) and re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month))
        check(month <= self.month)
        used, estimated = self.ledger.get(month, (0, 0))
        check(0 <= estimated <= used <= self.cap)
        return replace(self, month=month, used=used, estimated=estimated)


def now_ms():
    return time.time_ns() // 1_000_000


def revocations(linked, journal):
    """Older installations could miss an explicit refusal on its own line."""
    stops = set(journal.revoked)
    with linked.cursor(name="source_refusals") as cur:
        # Preserve the same boundaries and ordering as heritage.history.
        # Historical messages have a single time marker for both clocks.
        cur.execute("""WITH entries AS (
              SELECT conversation_id,id,created_at::timestamptz AS at,body,
                   CASE WHEN direction='inbound' THEN 'peer' ELSE 'assistant' END AS actor
              FROM messages
              UNION ALL SELECT conversation_id,id,occurred_at::timestamptz,body,'human'
              FROM human_message_context)
            SELECT c.customer_address,c.id,c.provider,NULL,true,e.actor='peer',e.at,e.at,e.body
            FROM conversations c JOIN entries e ON e.conversation_id=c.id
            ORDER BY c.id,e.at,e.id,e.actor""")
        for peer in refusals.historical(cur):
            stops.add(hashlib.sha256(peer.encode()).hexdigest())
    return frozenset(stops)


def lease(stack, path):
    info = path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1)
    lock = stack.enter_context(path.open("rb"))
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def endpoint(path):
    """A mounted socket, not a DSN. Never take the V7 owner to this cluster."""
    check(path.is_absolute() and path.resolve() == path and "," not in str(path))
    check(not any(os.environ.get(k) for k in ("PGHOSTADDR", "PGSERVICE")))
    directory(path)
    point = (path / ".s.PGSQL.5432").lstat()
    check(stat.S_ISSOCK(point.st_mode))
    return point


def connection(stack, root, label, inspector, socket):
    # Files must already exist. Never provision, migrate or write to the source.
    directory(root)
    private(root / ("db-" + label))
    if socket is None:
        dsn = cluster.dsn_for(root, label)
    else:
        name, password = cluster.credentials(root, label)
        dsn = psycopg.conninfo.make_conninfo(
            user=name,
            password=password,
            dbname=name,
            host=str(socket),
            port=5432,
            sslmode="disable",
            connect_timeout=4,
            require_auth="scram-sha-256",
        )
    db = stack.enter_context(
        psycopg.connect(
            dsn,
            options="-c default_transaction_read_only=on -c search_path=public "
            "-c lock_timeout=3000 -c statement_timeout=300000",
        )
    )
    if socket is not None:
        check(
            db.info.host == str(socket)
            and db.execute("""SELECT inet_server_addr() IS NULL
               AND current_setting('listen_addresses')=''
               AND current_setting('server_version_num')::int/10000=17""").fetchone()
            == (True,)
        )
    archive_data.idle(db, wait=True, inspector=inspector)
    db.rollback()
    db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    check(
        db.execute("""SELECT current_database()=current_user AND rolcanlogin
           AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls)
           AND NOT has_schema_privilege('public','CREATE')
           AND current_setting('transaction_read_only')='on'
           AND pg_try_advisory_xact_lock(405261)
           FROM pg_roles WHERE rolname=current_user""").fetchone()
        == (True,)
    )
    return db


def source_identity(origin, cfg, settings, j, access, profile, linked):
    key = cfg.company_key
    check(len({db.info.dbname for db in (access, profile, linked)}) == 3)
    check(driver.current_schema(profile) and driver.current_schema(linked))
    check(profile.execute("SELECT to_regclass('public.livia_channel')").fetchone() == (None,))
    check(linked.execute("SELECT to_regclass('public.publications')").fetchone() == (None,))
    check(
        access.execute("SELECT key,name,summary,paused FROM companies").fetchall()
        == [(key, cfg.company, False, True)]
    )
    check(
        access.execute("SELECT email FROM accounts WHERE role='admin' AND active").fetchall()
        == [(cfg.admin,)]
    )
    binding = linked_online.binding_value(
        cfg, settings, j.scope, linked.info.dbname, profile.info.dbname
    )
    expected = "\n".join([cfg.origin, cfg.admin, cfg.company, binding]).encode()
    (sealed,) = access.execute("SELECT seal FROM online_team").fetchall()
    check(Aead(bytes.fromhex(cfg.mfa_key.get_secret_value())).decrypt(sealed[0]) == expected)
    witness = private(origin.profile / ("witness-" + key)).decode()
    check(len(witness) == 32 and not os.path.lexists(origin.profile / ("pending-" + key)))
    (r,) = profile.execute("SELECT channel,nonce,revision FROM local_company").fetchall()
    check(r[:2] == ("simulation-" + key, witness))
    (p,) = profile.execute("SELECT revision,model,whatsapp FROM integration_plan").fetchall()
    check(p[1:] == (1, 1))
    gate = (key, profile.info.dbname, r[2], p[0])
    material = [j.scope, settings.ycloud_phone, settings.ycloud_waba_id, linked.info.dbname, gate]
    token = hashlib.sha256(canonical(material).encode()).hexdigest()
    check(linked.execute("SELECT binding FROM livia_channel").fetchall() == [(token,)])
    check(
        linked.execute("SELECT manager,zone FROM agenda_control").fetchall()
        == [(settings.v2_manager, "America/Sao_Paulo")]
    )
    active, draft, publication, latest = profile.execute("""SELECT e.active,e.draft,p.document,
        (SELECT max(version) FROM publications) FROM editorial e
        JOIN publications p ON e.active=p.version""").fetchone()
    check(active == latest)
    studio.Document.model_validate_json(draft)
    check(studio.Document.model_validate_json(publication).services)
    # Only the connected calendar can supply operational rows.
    check(
        linked.execute("SELECT to_regclass('public.agenda_records') IS NOT NULL").fetchone()
        == (True,)
    )


def roster(cfg, settings, access, linked):
    managers = {settings.v2_manager: "owner"}
    if cfg.co_manager:
        check(cfg.co_manager not in managers and cfg.co_manager != cfg.admin)
        managers[cfg.co_manager] = "manager"
    rows = access.execute(
        """SELECT email,role,active,google_sub,revision
               FROM accounts WHERE company=%s ORDER BY email""",
        (cfg.company_key,),
    ).fetchall()
    grants = dict(
        linked.execute("SELECT id,body FROM agenda_records WHERE kind='grants'").fetchall()
    )
    result = {}
    for email, role, enabled, subject, revision in rows:
        check(
            identity.Mail(email=email).email == email and email not in (cfg.admin, identity.ADMIN)
        )
        if email in managers:
            check(role == "operator" and enabled)
            assigned = managers[email]
        else:
            assigned = "agenda"
            # A reader, inactive account, or account without a grant must not
            # acquire access to all staff through a more generous V7 default.
            enabled = enabled and role == "operator" and bool(grants.get(email, {}).get("rights"))
        result[email] = dict(role=assigned, enabled=enabled, subject=subject, revision=revision)
    check(set(managers) <= set(result))
    return result


def archived_receipts(j, linked):
    """Only a closed personal workspace can contribute one-way replay guards."""
    if not j.owner_archive:
        check(not j.owner_seen)
        return frozenset()
    check(j.owner_persona is None and "source" not in j.owner_archive and j.owner_seen)
    check(
        j.owner_binding
        and linked.execute("SELECT binding FROM livia_channel").fetchall() == [(j.owner_binding,)]
    )
    for item in j.owner_archive.values():
        check(re.fullmatch("[0-9a-f]{64}", item["digest"]))
    check(all(re.fullmatch("[0-9a-f]{64}", value) for value in j.owner_seen))
    return frozenset(j.owner_seen)


def inspect(origin, settings, j, access, profile, linked, guard):
    cfg = origin.config
    source_identity(origin, cfg, settings, j, access, profile, linked)
    j.refresh()
    check(
        j.paused
        and not j.continuity_enabled
        and not j.continuity_desired
        and not j.unresolved
        and not j.policy_revoked
        and j.persistent_policy
        and j.owner_persona is None
    )
    prior_seen = archived_receipts(j, linked)
    check(not pilot.blocked(driver.Transaction(linked), j))
    check(
        not linked.execute(
            """SELECT 1 FROM outbound_deliveries
               WHERE state IN ('sending','pending','retryable','unknown','failed')
                  OR status_conflict=1 OR provider<>'ycloud'
               UNION ALL SELECT 1 FROM message_processing WHERE state IN ('processing','retryable')
               UNION ALL SELECT 1 FROM conversations WHERE provider<>'ycloud'
               UNION ALL SELECT 1 FROM messages WHERE provider<>'ycloud'
               UNION ALL SELECT 1 FROM messages WHERE direction='inbound' AND recipient_address<>%s
               LIMIT 1""",
            (settings.ycloud_phone,),
        ).fetchone()
    )
    budget = j.monthly_budget_status()
    check(budget and not budget["pending_usage_settlements"])
    check(
        budget["block_reason"] != "monthly_budget_clock_rollback" and now_ms() >= j.budget_last_at
    )
    ledger = {month: [total, 0] for month, total in j.budget_months.items()}
    for item in j.credits.values():
        ledger[item["period"]][1] += item["actual_microbrl"]
    used = budget["reserved_microbrl"]
    estimated = budget["confirmed_estimated_microbrl"]
    (configured,) = profile.execute("SELECT brl FROM company_budget").fetchone()
    check(type(configured) is int and 0 < configured <= settings.monthly_brl)
    cap = min(configured * 1_000_000, budget["limit_microbrl"])
    check(0 <= estimated <= used <= cap)
    check(ledger.get(budget["period"], [0, 0]) == [used, estimated])
    digest, counts = ycloud.seal(linked, ycloud.seal_query(linked))
    check(digest == j.db_digest)
    people = roster(cfg, settings, access, linked)
    for db in (profile, linked):
        with db.cursor() as c:
            archive_data.settings(c)
    version, _ = ycloud.seal(profile, ycloud.seal_query(profile))
    access_rows = access.execute(
        "SELECT key,name,quota,summary,paused,revision FROM companies"
    ).fetchall()
    identity_proof = hashlib.sha256(
        canonical([people, access_rows, cfg.admin, cfg.installation_id, cfg.origin]).encode()
    ).hexdigest()
    seals = dict(access=identity_proof, profile=version, channel=digest, journal=j.head)
    if os.getenv("TRIBEL_PACKAGED") == "1":
        check(origin.socket is not None and origin.config_path is not None)
        raw = private(origin.config_path)
        check(linked_online.LinkedConfig.model_validate_json(raw) == origin.config)
        seals["physical"] = source_files.delivery(os.getenv("TRIBEL_SOURCE_DIGEST", ""), raw)
    return Snapshot(
        access,
        profile,
        linked,
        cfg.company_key,
        cfg.company,
        people,
        settings.ycloud_phone,
        settings.ycloud_waba_id,
        revocations(linked, j),
        budget["period"],
        used,
        estimated,
        cap,
        seals,
        counts,
        ledger,
        guard,
        prior_seen,
    )


@contextmanager
def open_source(origin):
    with ExitStack() as stack:
        cfg = origin.config
        check(type(cfg) is linked_online.LinkedConfig)
        line = origin.channels / cfg.company_key
        for root in (origin.access, origin.profile, origin.channels, line):
            check(root.is_absolute() and root.resolve() == root)
            directory(root)
        freeze = origin.access / "FREEZE"
        check(freeze.is_file() and not freeze.is_symlink())
        frozen_marker = freeze.stat()
        watch = [
            line / "channel.json",
            origin.access / "db-control",
            origin.profile / ("db-" + cfg.company_key),
            origin.profile / ("witness-" + cfg.company_key),
            line / "db-channel",
        ]
        if origin.config_path is not None:
            watch.append(origin.config_path)
        fixed = [private(f) for f in watch]
        lease(stack, origin.access / "operator.lock")
        settings = gateway._settings(line)
        check(
            settings.installation_id == cfg.installation_id
            and gateway._valid(settings)
            and settings.v2_schedule == "internal"
            and settings.v2_reply == "free"
            and settings.ycloud_operation_mode == "continuous"
            and re.fullmatch(r"[0-9]{5,30}", settings.ycloud_waba_id)
            and not settings.linked_owner_only
            and settings.v2_manager != cfg.admin
        )
        lease(stack, settings.ycloud_provider_root / "provider-egress.lock")
        journal = stack.enter_context(
            closing(
                YCloudJournal(
                    settings.ycloud_state / "control",
                    settings.ycloud_state / "witness/head.json",
                    key=settings.waha_journal_key,
                    scope=channel_scope(settings, cfg.company_key),
                    continuous_required=True,
                    read_only=True,
                    # A time label for a cold report only. This reader cannot authorize costs.
                    budget_clock=now_ms,
                )
            )
        )
        socket = origin.socket
        if socket is None:
            check(os.getenv("TRIBEL_PACKAGED") != "1")
            # Single-cluster lab compatibility. Never open a source DB as owner.
            inspector = stack.enter_context(cluster.owner())
            inspector.execute("SET default_transaction_read_only=on")
            inspector.execute("SET statement_timeout='5s'")
        else:
            mark = endpoint(socket)
            inspector = None
        access = connection(stack, origin.access, "control", inspector, socket)
        profile = connection(stack, origin.profile, cfg.company_key, inspector, socket)
        linked = connection(stack, line, "channel", inspector, socket)

        def verify():
            if socket is not None:
                check(os.path.samestat(mark, endpoint(socket)))
            for connection_to_check in (access, profile, linked):
                archive_data.idle(connection_to_check, inspector=inspector)
            journal.refresh()
            check(
                journal.head == snapshot.seals["journal"]
                and now_ms() >= journal.budget_last_at
                and period(now_ms()) >= snapshot.month
                and freeze.is_file()
                and not freeze.is_symlink()
                and os.path.samestat(frozen_marker, freeze.stat())
                and freeze.stat().st_ctime_ns == frozen_marker.st_ctime_ns
                and [private(f) for f in watch] == fixed
                and not os.path.lexists(origin.profile / ("pending-" + cfg.company_key))
            )

        snapshot = inspect(origin, settings, journal, access, profile, linked, verify)
        verify()
        # The writer calls guard under these leases immediately before each
        # commit. A post-commit check must not report a false rollback.
        yield snapshot
