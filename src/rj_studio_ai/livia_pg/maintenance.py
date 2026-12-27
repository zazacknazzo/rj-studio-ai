"""One paused installation. No HTTP server, background executor, send or activation."""

import argparse
import json
import os
from pathlib import Path

from . import app, cluster, gateway, pilot, recovery


def prepare(path):
    current = gateway._settings(path.parent)
    raw = json.loads(path.read_bytes())
    candidate = path.with_name("audience.next")
    if candidate.is_symlink() or candidate.stat().st_mode & 0o077:
        raise PermissionError()
    fields = json.loads(candidate.read_bytes())
    if set(fields) != {
        "general_inbound",
        "supervised_pilot",
        "audience_epoch",
        "ycloud_participants",
    }:
        raise ValueError("audience_fields_only")
    owner = current.ledger_owner or current.ycloud_participants[0]
    raw.update(fields, ledger_owner=owner)
    settings = gateway.ChannelSettings(**raw)
    if not pilot.valid(settings) or settings.audience_epoch != current.audience_epoch + 1:
        raise ValueError("invalid_revision")
    return settings, raw


def upgrade(store):
    """Add operational tables to an intact, idle, exclusively leased channel."""
    from psycopg import sql

    from . import desk, resumption, ycloud

    j = store.journal
    pg = store.pg
    with j.lock:
        j.refresh()
        if (
            not j.paused
            or pg._active is not None
            or not recovery.reconciled(store, store.witness.command("status"), activating=True)
        ):
            raise ValueError("pause_and_reconcile_first")
        with store._connect() as db:
            if pilot.blocked(db, j):
                raise ValueError("resolve_deliveries_first")
            existing, returns = db.execute(
                "SELECT to_regclass('public.crm_turns'),to_regclass('public.operator_returns')"
            ).fetchone()
            if existing and returns:
                return False
        name = pg.db.info.dbname
        with cluster.owner(name) as db, db.transaction():
            db.execute("SET LOCAL lock_timeout='5s'")
            db.execute("SET LOCAL search_path=public")
            # open_store_session already owns the exclusive advisory lock.
            if not db.execute(
                "SELECT 1 FROM pg_locks WHERE pid=%s AND locktype='advisory' "
                "AND classid=0 AND objid=405261 AND granted",
                (pg.db.info.backend_pid,),
            ).fetchone():
                raise ValueError("writer_lease_lost")
            old = ycloud.seal_query(db)
            if ycloud.seal(db, old)[0] != j.db_digest:
                raise ValueError("seal_mismatch")

            def originals():
                return [row for row in db.execute(old) if row[0] != "#ddl"]

            previous = originals()
            if existing:
                resumption.migrate(db)
            else:
                desk.migrate(db)
            if previous != originals():
                raise ValueError("original_data_changed")
            query = ycloud.seal_query(db)
            digest, counts = ycloud.seal(db, query)
            added = set(counts) - {row[0] for row in previous} - {"#ddl"}
            if "operator_returns" not in added or not {"crm_turns", "care_tasks"} <= counts.keys():
                raise ValueError("schema_incomplete")
            for table in added:
                db.execute(
                    sql.SQL("GRANT SELECT,INSERT,UPDATE,DELETE ON {} TO {}").format(
                        sql.Identifier(table), sql.Identifier(name)
                    )
                )
            db.execute(
                sql.SQL("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                    sql.Identifier(name)
                )
            )
            j.append(dict(kind="prepare", digest=digest))
        pg._query = query
        if pg._seal()[0] != digest:
            raise ValueError("post_commit_mismatch")
        j.append(dict(kind="checkpoint", digest=digest))
        j._state()
        return True


def disable_continuity(path):
    """No application, boot event, provider egress or database. A stop cannot grant access."""
    import fcntl
    from contextlib import closing

    from rj_studio_ai.livia_local.companies import private_file
    from rj_studio_ai.ycloud_live import YCloudWitness, channel_scope
    from rj_studio_ai.ycloud_policy import YCloudJournal

    s = gateway._settings(path.parent)
    if not gateway._valid(s) or not s.installation_id or not s.audience_epoch:
        raise ValueError("existing_installation_required")
    state = s.ycloud_state
    lease = s.ycloud_provider_root / "provider-egress.lock"
    head = state / "witness/head.json"
    control = state / "control"
    for file in (lease, head, control / "safety.jsonl", control / "process.lock"):
        private_file(file)
    with lease.open("r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(
            YCloudJournal(
                control,
                head,
                key=s.waha_journal_key,
                scope=channel_scope(s, path.parent.name),
                continuous_required=True,
            )
        ) as j:
            j.refresh()
            remote = YCloudWitness(s).command("status")
            if (
                not j.paused
                or j.unresolved
                or j.policy_revoked
                or not j.persistent_policy
                or remote.get("active") is not False
                or remote.get("revoked") is not False
                or not pilot.matches(s, j.scope, remote)
                or remote.get("policy") != j.persistent_policy
                or remote.get("price_review") != j.price_review
                or remote.get("models") != j.calls
                or remote.get("purpose_version") != 1
                or j.manual_attempts.keys() != j.manual_accepted.keys()
            ):
                raise ValueError("paused_matching_authority_required")
            before = (j.db_digest, j.calls, j.reserved_microusd, j.persistent_policy)
            j.set_continuity(enabled=False, desired=False)
            j.refresh()
            if (
                j.continuity_enabled
                or j.continuity_desired
                or not j.paused
                or before != (j.db_digest, j.calls, j.reserved_microusd, j.persistent_policy)
            ):
                raise ValueError("verify_local_stop")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            "inspect",
            "disable-continuity",
            "transition",
            "renew",
            "prepare-v2",
            "owner-prepare",
            "owner-enter",
            "owner-reset",
            "owner-return",
        ],
    )
    parser.add_argument("--service-total", type=int)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    root = cluster.ROOT / "channels"
    (path,) = root.glob("*/channel.json")
    key = path.parent.name
    if args.action == "disable-continuity":
        disable_continuity(path)
        print("Continuity disabled. Both sides remain paused.")
        return

    from . import owner_workspace

    s = gateway._settings(path.parent)
    if args.action == "owner-prepare":
        owner_workspace.setup(cluster.ROOT / "owner", key, s.monthly_brl)
        print("Synthetic panel created offline. No authority granted.")
        return
    panel_root = "owner" if s.owner_persona else "pilot"
    panel = app.create_app(cluster.ROOT / panel_root, channels=root)
    front = gateway.create_gateway(root, {key: panel.state.pumps[key].store}, maintenance=True)
    state = front.state.channels[key].state
    store = state.store
    try:
        remote = store.witness.command("status")
        if not state.journal.paused or remote["active"] or remote["revoked"]:
            raise ValueError("pause_first")
        if args.action.startswith("owner-"):
            if bool(s.owner_persona) == (args.action == "owner-enter"):
                raise ValueError("wrong_workspace")
            returning = args.action == "owner-return"
            if args.action == "owner-reset":
                target = panel
            else:
                target = app.create_app(
                    cluster.ROOT / ("pilot" if returning else "owner"), channels=root
                )
            owner_workspace.transfer(
                store, path, target.state.pumps[key].store, returning=returning
            )
            print("Workspace changed. Both sides remain paused.")
        elif args.action == "prepare-v2":
            upgrade(store)
            print("Schema verified. Channel remains paused.")
        elif args.action == "renew":
            recovery.renew_prices(store, args.review.read_bytes(), service_total=args.service_total)
        elif args.action == "transition":
            settings, raw = prepare(path)
            revision = pilot.transition(store, settings)
            dest = path.with_name("channel.pending")
            with dest.open("x") as out:
                json.dump(raw, out)
                out.flush()
                os.fsync(out.fileno())
            dest.replace(path)
            print("Approval reference", revision["digest"])
        else:
            print("Remote revision", remote["revision"])
            print("Audience", (remote.get("audience_revision") or {}).get("digest", "original"))
            print("Reconciled", recovery.reconciled(store, remote, activating=True))
    finally:
        for resource in (store, state.journal, state.lease):
            resource.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Maintenance stopped. Check status before any further change.") from None
