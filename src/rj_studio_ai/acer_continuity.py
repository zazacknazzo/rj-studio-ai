"""Read-only private continuity evidence; no start, reset, release or resend."""

import argparse
import fcntl
import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import httpx
from dotenv import dotenv_values

from rj_studio_ai.waha_authority import AuthorityClosed, encoded
from rj_studio_ai.waha_private_test import LocalTestAuthority
from rj_studio_ai.waha_safety import _database_digest


class ContinuityError(ValueError):
    pass


@contextmanager
def readonly(path):
    connection = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only=ON")
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ContinuityError("database_integrity_failed")
        yield connection
    finally:
        connection.close()


@contextmanager
def stopped_control(root):
    # The copied backend must not own its journal while paths are being rebased.
    with (Path(root) / ".local/b1/control/process.lock").open("r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ContinuityError("destination_backend_must_be_stopped") from None
        yield


def snapshot(console_state, *, runtime_override=None):
    """Resolve paths from the real private setting, never from a guessed scope."""
    with readonly(Path(console_state) / "intelligence.db") as c:
        setting = c.execute("SELECT value FROM settings WHERE key='runtime'").fetchone()
        if setting is None:
            raise ContinuityError("runtime_setting_missing")
        runtime = json.loads(setting[0])
        if runtime_override is not None:
            runtime = runtime_override
        row = c.execute(
            "SELECT v.id,v.document,v.digest,a.revision FROM active a "
            "JOIN versions v ON v.id=a.version WHERE a.singleton=1"
        ).fetchone()
        if row is None:
            raise ContinuityError("active_knowledge_missing")
        document = json.loads(row[1])
        knowledge = {
            "version": row[0],
            "digest": row[2],
            "revision": row[3],
            "facts": len(document["facts"]),
            "personality_digest": hashlib.sha256(encoded(document["personality"])).hexdigest(),
            "services_digest": hashlib.sha256(encoded(document["services"])).hexdigest(),
            "response_mode": document["personality"]["response_mode"],
        }
    root = Path(runtime["root"])
    sessions = Path(runtime["sessions"])
    if not root.is_absolute() or not sessions.is_absolute() or not sessions.is_dir():
        raise ContinuityError("private_roots_missing")
    values = dotenv_values(root / ".env.b1")
    key = values.get("WAHA_JOURNAL_KEY")
    if not key or len(key) < 32:
        raise ContinuityError("private_configuration_missing")
    control = root / ".local/b1/control"
    if (control / "authority-faults.jsonl").exists():
        raise ContinuityError("authority_fault_requires_reconciliation")
    journal = (control / "safety.jsonl").read_bytes()
    scope = json.loads((root / ".local/livia-test/runtime.json").read_text())["scope"]
    entries, head = [], "0" * 64
    for sequence, line in enumerate(journal.splitlines(), 1):
        record = json.loads(line)
        unsigned = {k: record[k] for k in ("sequence", "prior", "entry")}
        mac = hmac.new(key.encode(), encoded(unsigned), hashlib.sha256).hexdigest()
        if (
            record["sequence"] != sequence
            or record["prior"] != head
            or not hmac.compare_digest(record["mac"], mac)
        ):
            raise ContinuityError("journal_integrity_failed")
        entries.append(record["entry"])
        head = mac
    if not entries or entries[0] != {"kind": "scope", "digest": scope}:
        raise ContinuityError("scope_mismatch")
    witness = json.loads((root / ".local/b1/witness/head.json").read_text())
    if witness != {"sequence": len(entries), "head": head}:
        raise ContinuityError("witness_mismatch")
    authority_path = root / ".local/livia-test/ledger.jsonl"
    authority = LocalTestAuthority(authority_path, key=key, scope=scope).read()
    if (authority["head"], authority["sequence"]) != (head, len(entries)):
        raise ContinuityError("authority_anchor_mismatch")
    with readonly(root / ".local/b1/backend/conversations.db") as c:
        digest = _database_digest(c)
        checkpoint = next((e for e in reversed(entries) if e["kind"] == "checkpoint"), {})
        if digest != checkpoint.get("digest"):
            raise ContinuityError("database_seal_mismatch")
        messages = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
    reserves = [e for e in entries if e["kind"] == "reserve"]
    session_digest = hashlib.sha256()
    session_files = 0
    for path in sorted(sessions.rglob("*")):
        if path.is_file() and not path.is_symlink():
            session_digest.update(path.relative_to(sessions).as_posix().encode())
            session_digest.update(b"\0")
            with path.open("rb") as f:
                file_digest = hashlib.file_digest(f, "sha256").digest()
            session_digest.update(file_digest)
            session_files += 1
    return {
        "format": 1,
        "scope": scope,
        "knowledge": knowledge,
        "usage": {
            "calls": len(reserves),
            "tokens": sum(e["tokens"] for e in reserves),
            "microusd": sum(e["microusd"] for e in reserves),
        },
        "messages": messages,
        "database_digest": digest,
        "journal_bytes": len(journal),
        "journal_sha256": hashlib.sha256(journal).hexdigest(),
        "authority_bytes": authority_path.stat().st_size,
        "authority_sha256": hashlib.sha256(authority_path.read_bytes()).hexdigest(),
        "intents": {
            k: hashlib.sha256(encoded(v)).hexdigest() for k, v in authority["intents"].items()
        },
        "revoked": authority["revoked"],
        "policy_id": (authority.get("persistent_policy") or {}).get("id"),
        "policy_revoked": authority.get("policy_revoked", False),
        "unknown_intents": sum(v["outcome"] == "unknown" for v in authority["intents"].values()),
        "monthly_budget_configured": bool(authority.get("monthly_budget")),
        "sessions_present": session_files > 0,
        "session_files": session_files,
        "sessions_sha256": session_digest.hexdigest(),
        # Private paths are deliberately omitted from the returned evidence.
    }


def compare(console_state, reference, *, strict_sessions=False, runtime_override=None):
    current = snapshot(console_state, runtime_override=runtime_override)
    if reference.get("format") != 1 or current["scope"] != reference.get("scope"):
        raise ContinuityError("reference_scope_mismatch")
    if current["knowledge"] != reference["knowledge"]:
        raise ContinuityError("approved_knowledge_or_personality_changed")
    if current["usage"] != reference["usage"] or current["intents"] != reference["intents"]:
        raise ContinuityError("consumption_or_intents_changed_requires_review")
    if not set(reference["revoked"]) <= set(current["revoked"]):
        raise ContinuityError("revocations_lost")
    if reference["policy_revoked"] and not current["policy_revoked"]:
        raise ContinuityError("policy_revocation_lost")
    if current["policy_id"] != reference["policy_id"]:
        raise ContinuityError("policy_changed_requires_review")
    if current["database_digest"] != reference["database_digest"]:
        raise ContinuityError("history_changed_requires_review")
    with readonly(Path(console_state) / "intelligence.db") as c:
        runtime = json.loads(
            c.execute("SELECT value FROM settings WHERE key='runtime'").fetchone()[0]
        )
    if runtime_override is not None:
        runtime = runtime_override
    root = Path(runtime["root"])
    for name, path in (
        ("journal", root / ".local/b1/control/safety.jsonl"),
        ("authority", root / ".local/livia-test/ledger.jsonl"),
    ):
        with path.open("rb") as f:
            prior = f.read(reference[name + "_bytes"])
        if hashlib.sha256(prior).hexdigest() != reference[name + "_sha256"]:
            raise ContinuityError("historical_prefix_changed")
    if not current["sessions_present"]:
        raise ContinuityError("sessions_missing")
    if strict_sessions and (
        current["sessions_sha256"] != reference.get("sessions_sha256")
        or current["session_files"] != reference.get("session_files")
    ):
        raise ContinuityError("session_copy_not_identical")
    return {
        "preserved": True,
        "knowledge_version": current["knowledge"]["version"],
        "facts": current["knowledge"]["facts"],
        "usage": current["usage"],
        "intents": len(current["intents"]),
        "unknown_intents": current["unknown_intents"],
        "monthly_budget_configured": current["monthly_budget_configured"],
        "activation_performed": False,
        "session_copy_identical": True if strict_sessions else None,
    }


def relocate(console_state, reference, *, previous_repo, target_repo, source_stopped):
    """Rebase an already-copied, stopped private tree with a setting-level CAS.

    The caller must coordinate and verify retirement of the source separately.
    This assertion is not a cross-host lock or proof of independent custody.
    No journal, ledger, session, publication or Conversation row is rewritten.
    """
    if source_stopped is not True:
        raise ContinuityError("source_stop_confirmation_required")
    previous, target = Path(previous_repo), Path(target_repo).resolve()
    if not previous.is_absolute() or not target.is_dir():
        raise ContinuityError("absolute_existing_roots_required")
    path = Path(console_state) / "intelligence.db"
    with readonly(path) as c:
        original = c.execute("SELECT value FROM settings WHERE key='runtime'").fetchone()[0]
    runtime = json.loads(original)
    updated = dict(runtime)
    for name in ("root", "sessions"):
        try:
            relative = Path(runtime[name]).relative_to(previous)
        except (ValueError, KeyError):
            raise ContinuityError("private_root_outside_transfer_requires_review") from None
        if (
            ".." in relative.parts
            or (relative.parts and relative.parts[0] != ".local")
            or (not relative.parts and name != "root")
        ):
            raise ContinuityError("private_root_outside_transfer_requires_review")
        candidate = (target / relative).resolve()
        if not candidate.is_relative_to(target) or not candidate.is_dir():
            raise ContinuityError("copied_private_root_missing")
        updated[name] = str(candidate)
    updated["platform"] = "linux/amd64"
    # Validate the actual copied data before changing even the path setting.
    with stopped_control(updated["root"]):
        proof = compare(console_state, reference, strict_sessions=True, runtime_override=updated)
        with sqlite3.connect(path) as c:
            c.execute("BEGIN IMMEDIATE")
            changed = c.execute(
                "UPDATE settings SET value=? WHERE key='runtime' AND value=?",
                (json.dumps(updated, ensure_ascii=False, sort_keys=True), original),
            ).rowcount
            if changed != 1:
                raise ContinuityError("runtime_setting_revision_conflict")
    return {**proof, "paths_relocated": True, "source_stop_independently_proven": False}


def service_status(console_state):
    with readonly(Path(console_state) / "intelligence.db") as c:
        runtime = json.loads(
            c.execute("SELECT value FROM settings WHERE key='runtime'").fetchone()[0]
        )
    values = dotenv_values(Path(runtime["root"]) / ".env.b1")
    try:
        with httpx.Client(trust_env=False, timeout=4, follow_redirects=False) as client:
            response = client.get(
                "http://127.0.0.1:8001/ready",
                headers={
                    "Authorization": "Bearer " + values["WAHA_OPERATOR_TOKEN"],
                },
            )
        if response.status_code not in {200, 503}:
            raise ValueError()
        ready = response.json()
        return {
            "backend_available": True,
            "connected": ready.get("connected_secondary") is True,
            "active": ready.get("egress") is True,
            "paused": ready.get("paused") is True,
            "monthly_budget_available": bool(
                (ready.get("monthly_ai_budget") or {}).get("available")
            ),
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return {
            "backend_available": False,
            "connected": False,
            "active": False,
            "paused": True,
            "monthly_budget_available": False,
        }


def main():
    parser = argparse.ArgumentParser(
        description="Evidência privada de continuidade; somente leitura"
    )
    parser.add_argument("action", choices=["snapshot", "verify", "relocate"])
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--check-services", action="store_true")
    parser.add_argument("--strict-sessions", action="store_true")
    parser.add_argument("--previous-repo", type=Path)
    parser.add_argument("--target-repo", type=Path)
    parser.add_argument("--source-stopped", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "snapshot":
            value = snapshot(args.state)
            fd = os.open(args.reference, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(value, f, sort_keys=True)
                f.flush()
                os.fsync(f.fileno())
            print(json.dumps({"reference_saved": True, "activation_performed": False}))
        elif args.action == "relocate":
            if args.previous_repo is None or args.target_repo is None:
                raise ContinuityError("explicit_private_path_mapping_required")
            print(
                json.dumps(
                    relocate(
                        args.state,
                        json.loads(args.reference.read_text()),
                        previous_repo=args.previous_repo,
                        target_repo=args.target_repo,
                        source_stopped=args.source_stopped,
                    )
                )
            )
        else:
            result = compare(
                args.state,
                json.loads(args.reference.read_text()),
                strict_sessions=args.strict_sessions,
            )
            if args.check_services:
                result.update(service_status(args.state))
            print(json.dumps(result))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, AuthorityClosed):
        # Detailed errors are not printed: paths and private configuration stay local.
        print(json.dumps({"preserved": False, "status": "private_continuity_review_required"}))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
