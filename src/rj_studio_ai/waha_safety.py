"""Local B1 integrity/budget fences. These do NOT close AUD-01/AR-02."""

import fcntl
import hashlib
import hmac
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.persistence import PersistenceUnavailable, SqliteConversationStore
from rj_studio_ai.waha_monthly_budget import (
    LIMIT_MICROBRL,
    MAX_INPUT_TOKENS,
    MODEL,
    PROFILE,
    MonthlyBudgetError,
    VerifiedBudgetClock,
    configuration,
    microbrl,
    period,
    reservation_cost,
    validate_configuration,
)


class WahaSafetyError(PersistenceUnavailable):
    pass


def validate_persistent_caps(caps, *, calls=0, tokens=0, microusd=0, intents=0):
    """Absolute lifetime ceilings; bools, coercion and unbounded growth are refused."""
    bounds = {
        "calls": (calls, 200),
        "tokens": (tokens, 5_000_000),
        "microusd": (microusd, 20_000_000),
        "intents": (intents, 200),
    }
    if not isinstance(caps, dict) or set(caps) != set(bounds):
        raise WahaSafetyError("invalid_persistent_policy_caps")
    for name, (used, maximum) in bounds.items():
        if type(caps[name]) is not int or not max(1, used) <= caps[name] <= maximum:
            raise WahaSafetyError("invalid_persistent_policy_caps")
    return dict(caps)


def validate_persistent_policy(policy, *, scope, calls=0, tokens=0, microusd=0):
    if (
        not isinstance(policy, dict)
        or policy.get("version") != 1
        or type(policy.get("version")) is not int
        or not re.fullmatch(r"[a-f0-9]{32}", str(policy.get("id", "")))
        or policy.get("scope") != scope
        or not re.fullmatch(r"[a-f0-9]{64}", str(policy.get("account_hash", "")))
        or policy.get("operation_mode") != "supervised"
        or policy.get("audience") != "all_direct"
        or policy.get("joint_rollback_accepted") is not True
        or policy.get("persistent_operation_authorized") is not True
        or type(policy.get("approved_at")) is not int
        or policy["approved_at"] <= 0
    ):
        raise WahaSafetyError("explicit_persistent_scope_authorization_required")
    return validate_persistent_caps(
        policy.get("caps"), calls=calls, tokens=tokens, microusd=microusd
    )


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _atomic_private(path, data):
    temporary = path.with_suffix(".pending")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


class WahaSafetyJournal:
    """MAC chain plus separate head; loss/partial commit/one-sided restore deny work.

    The two directories are still owned by the same host operator. Simultaneous
    rollback is NOT detectable; no production or private egress authority is minted.
    One process holds an OS lock for its lifetime; all mutations are serialized.
    """

    def __init__(
        self,
        directory: Path,
        witness: Path,
        *,
        key: str,
        scope: dict,
        budget_clock=None,
        read_only=False,
    ):
        if len(key) < 32 or directory.resolve() == witness.parent.resolve():
            raise ValueError("invalid_safety_roots")
        self.lock = RLock()
        self.directory, self.witness = directory, witness
        self._read_only = read_only
        self.key = key.encode()
        self.budget_clock = budget_clock or VerifiedBudgetClock()
        self.path = directory / "safety.jsonl"
        if read_only:
            for item in (self.path, witness, directory / "process.lock"):
                if not item.is_file() or item.resolve() != item or item.stat().st_mode & 0o077:
                    raise WahaSafetyError("safety_root_missing")
            self.lockfile = (directory / "process.lock").open("rb")
        else:
            for parent in (directory, witness.parent):
                parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                os.chmod(parent, 0o700)
            self.lockfile = (directory / "process.lock").open("a+")
            os.chmod(directory / "process.lock", 0o600)
        try:
            fcntl.flock(self.lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if self.path.exists() != witness.exists():
                raise WahaSafetyError("safety_root_missing")
            self.entries = []
            self.head = "0" * 64
            self.scope = hashlib.sha256(_encoded(scope)).hexdigest()
            if self.path.exists():
                self._read()
                if not self.entries or self.entries[0] != {"kind": "scope", "digest": self.scope}:
                    raise WahaSafetyError("safety_scope_changed")
            else:
                self.append({"kind": "scope", "digest": self.scope})
            self._state()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.lockfile.close()

    def _read(self):
        entries = []
        head = "0" * 64
        try:
            contents = self.path.read_bytes()
            witness_contents = self.witness.read_bytes()
            verified = getattr(self, "_verified_contents", None)
            if verified == (contents, witness_contents, self.head, len(self.entries)):
                # Compare the actual complete bytes, never file timestamps or
                # size. Identical already-authenticated bytes need no repeated
                # JSON decoding/HMAC on every idle executor poll.
                return
            for number, line in enumerate(contents.splitlines(), 1):
                record = json.loads(line)
                unsigned = {k: record[k] for k in ("sequence", "prior", "entry")}
                mac = hmac.new(self.key, _encoded(unsigned), hashlib.sha256).hexdigest()
                if (
                    record["sequence"] != number
                    or record["prior"] != head
                    or not hmac.compare_digest(record["mac"], mac)
                ):
                    raise ValueError()
                head = mac
                entries.append(record["entry"])
            witness = json.loads(witness_contents)
            if witness != {"sequence": len(entries), "head": head}:
                raise ValueError()
        except (ValueError, KeyError, TypeError, OSError):
            raise WahaSafetyError("safety_integrity_failed") from None
        if len(entries) < len(self.entries) or (
            len(entries) == len(self.entries) and self.entries and head != self.head
        ):
            raise WahaSafetyError("safety_live_rollback")
        self.entries, self.head = entries, head
        self._verified_contents = (contents, witness_contents, head, len(entries))

    def append(self, entry):
        with self.lock:
            if self._read_only:
                raise WahaSafetyError("safety_read_only")
            if self.entries:
                self._read()
            unsigned = {"sequence": len(self.entries) + 1, "prior": self.head, "entry": entry}
            mac = hmac.new(self.key, _encoded(unsigned), hashlib.sha256).hexdigest()
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "ab") as file:
                file.write(_encoded({**unsigned, "mac": mac}) + b"\n")
                file.flush()
                os.fsync(file.fileno())
            _atomic_private(self.witness, _encoded({"sequence": unsigned["sequence"], "head": mac}))
            self.entries.append(entry)
            self.head = mac

    def _state(self):
        self.paused = True
        self.control_revision = 0
        self.revoked = set()
        self.reserved_tokens = 0
        self.reserved_microusd = 0
        self.calls = 0
        self.unresolved = False
        self.db_digest = None
        self.prepared = False
        self.persistent_policy = None
        self.policy_revoked = False
        self.monthly_budget = None
        self.budget_months = {}
        self.budget_last_at = 0
        self.call_cap, self.token_cap, self.cost_cap = 20, 500_000, 1_000_000
        for entry in self.entries:
            kind = entry["kind"]
            if kind in {
                "pause",
                "resume",
                "boot",
                "revoke",
                "emergency",
                "persistent_policy",
                "monthly_budget",
            }:
                if (
                    kind in {"persistent_policy", "monthly_budget"}
                    and entry["control_revision"] != self.control_revision
                ):
                    raise WahaSafetyError("persistent_policy_revision_conflict")
                self.control_revision += 1
            if kind in {"pause", "boot", "emergency"}:
                self.paused = True
                if kind == "emergency" and self.persistent_policy is not None:
                    self.policy_revoked = True
            elif kind == "resume":
                self.paused = False
            elif kind == "revoke":
                self.revoked.add(entry["participant_hash"])
            elif kind == "reserve":
                if self.unresolved:
                    raise WahaSafetyError("safety_invalid_reservation")
                self.calls += 1
                self.reserved_tokens += entry["tokens"]
                self.reserved_microusd += entry["microusd"]
                self.unresolved = True
                if self.monthly_budget is not None:
                    self._replay_monthly_reserve(entry)
            elif kind == "settle":
                if not self.unresolved:
                    raise WahaSafetyError("safety_invalid_settlement")
                self.unresolved = not entry["known"]
            elif kind == "prepare":
                if self.prepared:
                    raise WahaSafetyError("safety_incomplete_commit")
                self.prepared = True
            elif kind == "checkpoint":
                self.db_digest = entry["digest"]
                self.prepared = False
            elif kind == "persistent_policy":
                if not self.paused or self.unresolved:
                    raise WahaSafetyError("pause_before_authorizing_persistent_policy")
                policy = entry["policy"]
                caps = validate_persistent_policy(
                    policy,
                    scope=self.scope,
                    calls=self.calls,
                    tokens=self.reserved_tokens,
                    microusd=self.reserved_microusd,
                )
                if entry["usage"] != {
                    "calls": self.calls,
                    "tokens": self.reserved_tokens,
                    "microusd": self.reserved_microusd,
                }:
                    raise WahaSafetyError("persistent_policy_usage_mismatch")
                self.persistent_policy, self.policy_revoked = policy, False
                self.call_cap, self.token_cap, self.cost_cap = (
                    caps["calls"],
                    caps["tokens"],
                    caps["microusd"],
                )
            elif kind == "monthly_budget":
                try:
                    config = validate_configuration(entry["configuration"])
                    at = config["configured_at"]
                    if not self.paused or self.unresolved or at < self.budget_last_at:
                        raise MonthlyBudgetError("monthly_budget_requires_pause_and_known_usage")
                    expected_carry = self.reserved_microusd if self.monthly_budget is None else 0
                    if entry["carry_microusd"] != expected_carry:
                        raise MonthlyBudgetError("monthly_budget_carry_mismatch")
                    if self.monthly_budget is None:
                        self.budget_months[period(at)] = microbrl(expected_carry)
                    self.monthly_budget = config
                    self.budget_last_at = at
                except (KeyError, TypeError, MonthlyBudgetError):
                    raise WahaSafetyError("monthly_budget_invalid_history") from None
            self._after_entry(entry)

    def _after_entry(self, entry):
        """Provider-specific accounting, replayed in journal order."""

    def _reservation_metadata(self):
        return {}

    def _replay_monthly_reserve(self, entry):
        try:
            at = entry["budget_at"]
            month = period(at)
            if (
                at < self.budget_last_at
                or at >= self.monthly_budget["valid_until"]
                or entry["budget_period"] != month
                or entry["budget_profile"] != self.monthly_budget["profile"]
                or entry["microbrl"] != microbrl(entry["microusd"])
            ):
                raise MonthlyBudgetError("monthly_budget_invalid_reservation")
            total = self.budget_months.get(month, 0) + entry["microbrl"]
            if total > LIMIT_MICROBRL:
                raise MonthlyBudgetError("monthly_budget_exhausted")
            self.budget_months[month] = total
            self.budget_last_at = at
        except (KeyError, TypeError, MonthlyBudgetError):
            raise WahaSafetyError("monthly_budget_invalid_history") from None

    def configure_monthly_budget(self, *, control_revision, authority_revision):
        with self.lock:
            self.refresh()
            if (
                not self.paused
                or self.unresolved
                or self.policy_revoked
                or self.persistent_policy is None
                or type(control_revision) is not int
                or control_revision != self.control_revision
            ):
                raise WahaSafetyError("monthly_budget_requires_current_paused_policy")
            at = self.budget_clock()
            if at < self.budget_last_at:
                raise WahaSafetyError("monthly_budget_clock_rollback")
            self.append(
                {
                    "kind": "monthly_budget",
                    "configuration": configuration(at),
                    "carry_microusd": self.reserved_microusd if self.monthly_budget is None else 0,
                    "control_revision": control_revision,
                    "authority_revision": authority_revision,
                }
            )
            self._state()
            return self.monthly_budget_status()

    def monthly_budget_status(self):
        if self.monthly_budget is None:
            return None
        reason, at = None, None
        try:
            at = self.budget_clock()
            if at < self.budget_last_at:
                reason = "monthly_budget_clock_rollback"
            elif at >= self.monthly_budget["valid_until"]:
                reason = "monthly_budget_prices_require_review"
        except MonthlyBudgetError as error:
            reason = str(error)
        month = period(at) if at is not None else period(self.budget_last_at)
        reserved = self.budget_months.get(month, 0)
        if self.monthly_budget["profile"] != PROFILE:
            reason = "luna_policy_migration_required"
        if reason is None and reserved >= LIMIT_MICROBRL:
            reason = "monthly_budget_exhausted"
        return {
            "currency": "BRL",
            "period": month,
            "limit_microbrl": LIMIT_MICROBRL,
            "reserved_microbrl": reserved,
            "remaining_microbrl": max(0, LIMIT_MICROBRL - reserved),
            "billing_actual_microbrl": None,
            "profile": self.monthly_budget["profile"],
            "usd_brl_ceiling": 10,
            "fees_margin_percent": 20,
            "valid_until": self.monthly_budget["valid_until"],
            "available": reason is None,
            "block_reason": reason,
            "lifetime_caps_still_apply": True,
        }

    def refresh(self):
        with self.lock:
            self._read()
            self._state()
            if self.prepared:
                raise WahaSafetyError("safety_incomplete_commit")

    def change(self, action, participant=None):
        with self.lock:
            self.refresh()
            if action not in {"pause", "resume", "boot", "revoke", "emergency"}:
                raise ValueError("invalid_safety_action")
            entry = {"kind": action}
            if action == "revoke":
                if participant is None:
                    raise ValueError("participant_required")
                entry["participant_hash"] = hashlib.sha256(participant.encode()).hexdigest()
            self.append(entry)
            self._state()

    def permits_generation(self, participant):
        with self.lock:
            self.refresh()
            return (
                not self.paused
                and not self.unresolved
                and not self.policy_revoked
                and hashlib.sha256(participant.encode()).hexdigest() not in self.revoked
            )

    def reserve(self, *, input_tokens, output_tokens, model=None):
        with self.lock:
            self.refresh()
            if self.monthly_budget and self.monthly_budget["profile"] != PROFILE:
                raise GenerationFailure("luna_policy_migration_required")
            tokens = input_tokens + output_tokens
            microusd = reservation_cost(input_tokens, output_tokens)
            extra = {}
            if self.monthly_budget is not None:
                try:
                    at = self.budget_clock()
                    month = period(at)
                    if (
                        model != MODEL
                        or type(input_tokens) is not int
                        or not 0 <= input_tokens <= MAX_INPUT_TOKENS
                        or type(output_tokens) is not int
                        or output_tokens <= 0
                        or at < self.budget_last_at
                        or at >= self.monthly_budget["valid_until"]
                    ):
                        raise MonthlyBudgetError("monthly_budget_model_prices_or_clock_unverified")
                    amount = microbrl(microusd)
                    if self.budget_months.get(month, 0) + amount > min(
                        LIMIT_MICROBRL, getattr(self, "company_limit", LIMIT_MICROBRL)
                    ):
                        raise MonthlyBudgetError("monthly_budget_exhausted")
                    extra = {
                        "budget_at": at,
                        "budget_period": month,
                        "budget_profile": PROFILE,
                        "microbrl": amount,
                    }
                except MonthlyBudgetError as error:
                    raise GenerationFailure(str(error)) from None
            if (
                self.paused
                or self.unresolved
                or self.policy_revoked
                or self.calls >= self.call_cap
                or self.reserved_tokens + tokens > self.token_cap
                or self.reserved_microusd + microusd > self.cost_cap
            ):
                raise GenerationFailure("waha_budget_or_pause")
            self.append(
                {
                    "kind": "reserve",
                    "tokens": tokens,
                    "microusd": microusd,
                    **extra,
                    **self._reservation_metadata(),
                }
            )
            self._state()

    def settle(self, *, known):
        with self.lock:
            self.append({"kind": "settle", "known": bool(known)})
            self._state()


def _database_digest(connection):
    digest = hashlib.sha256()
    for line in connection.iterdump():
        digest.update(line.encode())
        digest.update(b"\n")
    return digest.hexdigest()


class WahaConversationStore(SqliteConversationStore):
    """Canonical store with local anti-tamper sealing and immutable egress quarantine."""

    def __init__(self, path, *, journal):
        super().__init__(path, telnyx_egress_quarantined=True)
        self.journal = journal
        self._initializing = False

    def initialize(self):
        with self.journal.lock:
            self.journal.refresh()
            if self.journal.db_digest is None and self._database_path.exists():
                raise WahaSafetyError("unsealed_existing_database")
            if self.journal.db_digest is not None:
                with super()._connect() as c:
                    if _database_digest(c) != self.journal.db_digest:
                        raise WahaSafetyError("database_restore_or_tamper")
            self._initializing = True
            try:
                super().initialize()
            finally:
                self._initializing = False
            with super()._connect() as c:
                digest = _database_digest(c)
            self.journal.append({"kind": "checkpoint", "digest": digest})
            self.journal._state()
            self.journal.change("boot")

    @contextmanager
    def _connect(self, timeout_seconds=None):
        if self._initializing:
            with super()._connect(timeout_seconds) as c:
                yield c
            return
        with self.journal.lock:
            self.journal.refresh()
            with super()._connect(timeout_seconds) as c:
                before = _database_digest(c)
                if self.journal.db_digest != before:
                    raise WahaSafetyError("database_restore_or_tamper")
                yield c
                after = _database_digest(c)
                if before != after:
                    self.journal.append({"kind": "prepare", "digest": after})
            if before != after:
                self.journal.append({"kind": "checkpoint", "digest": after})
                self.journal._state()

    def generation_channel_is_available(self, *, inbound_message_id, lock_timeout=None):
        with self._connect(lock_timeout) as c:
            row = c.execute(
                "SELECT customer_address FROM conversations JOIN messages "
                "ON messages.conversation_id=conversations.id WHERE messages.id=?",
                (inbound_message_id,),
            ).fetchone()
        return (
            row is not None
            and self.journal.permits_generation(row[0])
            and super().generation_channel_is_available(
                inbound_message_id=inbound_message_id, lock_timeout=lock_timeout
            )
        )

    def authorize_delivery_submission(self, **kwargs):
        # Never delegate to the permissive generic-store path for WAHA.
        # No setting/CLI/operator action can turn this into authorization.
        return False

    def authorize_legacy_reply(self, **kwargs):
        return False

    @staticmethod
    def authorize_waha_http(message):
        del message
        return False
