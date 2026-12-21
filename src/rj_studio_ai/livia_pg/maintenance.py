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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["inspect", "transition", "renew"])
    parser.add_argument("--service-total", type=int)
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    root = cluster.ROOT / "channels"
    (path,) = root.glob("*/channel.json")
    key = path.parent.name
    panel = app.create_app(cluster.ROOT / "pilot", channels=root)
    front = gateway.create_gateway(root, {key: panel.state.pumps[key].store})
    state = front.state.channels[key].state
    store = state.store
    try:
        remote = store.witness.command("status")
        if not state.journal.paused or remote["active"] or remote["revoked"]:
            raise ValueError("pause_first")
        if args.action == "renew":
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
