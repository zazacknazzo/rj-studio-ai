"""YCloud's explicit continuous authorization, retaining the existing sealed journal."""

import hashlib
import json
import re
from datetime import UTC, datetime
from uuid import uuid4

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.waha_monthly_budget import (
    LEGACY_PROFILE,
    MAX_INPUT_TOKENS,
    MODEL,
    PROFILE,
    MonthlyBudgetError,
    configuration,
    microbrl,
    period,
    reservation_cost,
    validate_configuration,
)
from rj_studio_ai.waha_safety import WahaSafetyError, WahaSafetyJournal
from rj_studio_ai.ycloud_audio_budget import AudioBudgetMixin, replay_audio
from rj_studio_ai.ycloud_usage import LEGACY_USAGE, USAGE_PROFILE, confirmed_usage, usage_cost

MONTHLY_MODEL_CAP = 1000
MONTHLY_SUBMISSION_CAP = 1000
MAX_OUTPUT_TOKENS = 8192


# A dated review of the same conservative tariff, independent of the original grant.
PRICE_REVIEW = {
    "sha256": "a5c4cb3bfc5915b2f374893e2c657441f92c4c3ebfbbe2c46893a9da785a4305",
    "valid_until": int(datetime(2027, 1, 21, tzinfo=UTC).timestamp() * 1000),
}
LEGACY_REVIEW = dict(
    PRICE_REVIEW, sha256="12badd689a4519c902070d5af095ee1c7fc1ba41e383838557c395c6b688151b"
)
REVIEW_AT = int(datetime(2026, 12, 21, tzinfo=UTC).timestamp() * 1000)


def logical_identity(provider_message_id):
    # Matches the original external model keys; changing policy cannot rearm them.
    return hashlib.sha256(("ycloud:" + provider_message_id).encode()).hexdigest()


def draft_identity(provider_message_id):
    # One audited draft per inbound, independent of its single delivery turn.
    # Separate domains avoid collisions with actual provider IDs of any format.
    return hashlib.sha256(("ycloud-draft-v1:" + provider_message_id).encode()).hexdigest()


def validate_prior_reservations(value=None):
    if value is None:
        value = {"calls": 0, "tokens": 0, "microusd": 0, "source_sha256": "0" * 64}
    if (
        not isinstance(value, dict)
        or set(value) != {"calls", "tokens", "microusd", "source_sha256"}
        or any(
            type(value[k]) is not int or not 0 <= value[k] < 2**53
            for k in ("calls", "tokens", "microusd")
        )
        or not isinstance(value["source_sha256"], str)
        or not re.fullmatch("[a-f0-9]{64}", value["source_sha256"])
        or (bool(value["calls"]) != bool(value["tokens"]))
        or (bool(value["calls"]) != bool(value["microusd"]))
        or (bool(value["calls"]) != (value["source_sha256"] != "0" * 64))
    ):
        raise WahaSafetyError("ycloud_prior_reservations_invalid")
    return dict(value)


def propose_policy(scope, at, prior_reservations=None):
    return {
        "version": 1,
        "id": uuid4().hex,
        "scope": scope,
        "operation_mode": "continuous",
        "audience": "allowlist",
        "approved_at": at,
        "joint_rollback_accepted": True,
        "monthly_budget": configuration(at),
        "monthly_model_cap": MONTHLY_MODEL_CAP,
        "monthly_submission_cap": MONTHLY_SUBMISSION_CAP,
        "prior_reservations": validate_prior_reservations(prior_reservations),
    }


def validate_policy(value, scope):
    try:
        if (
            not isinstance(value, dict)
            or not re.fullmatch("[a-f0-9]{32}", str(value.get("id", "")))
            or not re.fullmatch("[a-f0-9]{64}", str(scope))
            or type(value.get("approved_at")) is not int
            or type(value.get("version")) is not int
            or type(value.get("monthly_model_cap")) is not int
            or type(value.get("monthly_submission_cap")) is not int
            or value.get("joint_rollback_accepted") is not True
            or not isinstance(value.get("monthly_budget"), dict)
            or type(value["monthly_budget"].get("version")) is not int
            or type(value["monthly_budget"].get("limit_microbrl")) is not int
            or type(value["monthly_budget"].get("valid_until")) is not int
        ):
            raise ValueError()
        expected = propose_policy(scope, value["approved_at"], value.get("prior_reservations"))
        expected["id"] = value["id"]
        if value["monthly_budget"].get("profile") == LEGACY_PROFILE:
            expected["monthly_budget"]["profile"] = LEGACY_PROFILE
        if value != expected:
            raise ValueError()
        validate_configuration(value["monthly_budget"])
        return json.loads(json.dumps(value))
    except (ValueError, TypeError, KeyError, MonthlyBudgetError):
        raise WahaSafetyError("ycloud_continuous_policy_invalid") from None


def validate_audience_authorization(value, policy):
    """An additive audience approval cannot replace financial history or identity."""
    try:
        if (
            policy is None
            or not isinstance(value, dict)
            or type(value.get("approved_at")) is not int
            or not policy["approved_at"]
            <= value["approved_at"]
            < policy["monthly_budget"]["valid_until"]
            or not re.fullmatch("[a-f0-9]{32}", str(value.get("id", "")))
            or not re.fullmatch("[a-f0-9]{64}", str(value.get("approval_sha256", "")))
        ):
            raise ValueError()
        expected = {
            "version": 1,
            "id": value["id"],
            "policy_id": policy["id"],
            "scope": policy["scope"],
            "audience": "customer_initiated",
            "approved_at": value["approved_at"],
            "approval_sha256": value["approval_sha256"],
        }
        if type(value.get("version")) is not int or value != expected:
            raise ValueError()
        return json.loads(json.dumps(value))
    except (ValueError, TypeError, KeyError):
        raise WahaSafetyError("ycloud_audience_authorization_invalid") from None


PURPOSES = ("generation", "audit", "correction", "reaudit")


def call_key(identity, purpose):
    if purpose not in PURPOSES:
        raise WahaSafetyError("ycloud_reservation_conflict")
    return identity if purpose == "generation" else purpose + ":" + identity


def model_key(item):
    """Local journal index only. Wire identity and the one delivery key never change."""
    identity = item["identity"]
    if not re.fullmatch("[a-f0-9]{64}", identity):
        raise WahaSafetyError("ycloud_reservation_conflict")
    if "purpose" in item:
        if "attempt" in item:
            raise WahaSafetyError("ycloud_reservation_conflict")
        return call_key(identity, item["purpose"])
    if "attempt" not in item:
        return identity
    if type(item["attempt"]) is not int or item["attempt"] != 2:
        raise WahaSafetyError("ycloud_reservation_conflict")
    return "2:" + identity


class YCloudJournal(AudioBudgetMixin, WahaSafetyJournal):
    """Upgrade only this provider; legacy WAHA caps and policies remain unchanged."""

    def __init__(self, *args, continuous_required=False, **kwargs):
        self.continuous_required = continuous_required
        super().__init__(*args, **kwargs)

    def _sequence_valid(self, item, profile):
        """Replay and admission enforce the same stage and prior receipt."""
        previous = None
        if "purpose" in item:
            index = PURPOSES.index(item["purpose"])  # validated by model_key
            if not index:
                return profile == PROFILE
            previous = PURPOSES[index - 1]
        elif "attempt" not in item:
            return True
        key = call_key(item["identity"], previous) if previous else item["identity"]
        prior = self.model_reservations.get(key)
        return (
            profile == PROFILE
            and key in self.credits
            and prior is not None
            and prior.get("purpose") == previous
            and prior["revision"] == self.control_revision
        )

    def _state(self):
        self.owner_archive, self.owner_seen = {}, set()
        self.owner_persona = self.owner_binding = None
        self.manual_only = self.suggestions_enabled = False
        self.price_review = None
        self.manual_attempts = {}
        self.manual_accepted = {}
        self.model_reservations, self.confirmations, self.credits = {}, {}, {}
        self.known_models, self._last_model_identity = set(), None
        self.finished_unknown_models, self.retired_unknown_models = set(), set()
        self.continuity_enabled, self.continuity_desired = False, False
        self._prior_applied = False
        self.admission_after = None
        self.audience_authorization = None
        super()._state()
        replay_audio(self)

    def _after_entry(self, entry):
        kind = entry["kind"]
        if kind == "checkpoint" and "owner_transfer" in entry:
            transfer = entry["owner_transfer"]
            if (
                not self.paused
                or self.unresolved
                or transfer["previous"] != (self.owner_persona or "source")
            ):
                raise WahaSafetyError("invalid_owner_transfer")
            self.owner_archive[transfer["previous"]] = transfer["archive"]
            self.owner_persona = transfer["destination"]
            self.owner_binding = transfer["binding"]
            self.owner_seen.update(transfer["seen"])
            self.owner_archive.pop(self.owner_persona or "source", None)
        elif kind == "ycloud_operator_settings":
            if (
                self.persistent_policy is None
                or self.policy_revoked
                or entry.get("control_revision") != self.control_revision
                or type(entry.get("manual_only")) is not bool
                or type(entry.get("suggestions_enabled")) is not bool
                or (self.manual_only and not entry["manual_only"] and not self.paused)
            ):
                raise WahaSafetyError("operator_settings_invalid")
            self.manual_only = entry["manual_only"]
            self.suggestions_enabled = entry["suggestions_enabled"]
            self.control_revision += 1
        elif kind == "ycloud_luna_migration":
            if (
                not self.paused
                or self.unresolved
                or self.policy_revoked
                or self.price_review
                or not self.manual_only
                or self.audience_authorization
                or not self.monthly_budget
                or not self.persistent_policy
                or self.monthly_budget["profile"] != LEGACY_PROFILE
                or self.persistent_policy["monthly_budget"]["profile"] != LEGACY_PROFILE
                or self.confirmations.keys() - self.credits.keys()
                or entry
                != dict(
                    kind=kind,
                    policy_id=self.persistent_policy["id"],
                    control_revision=self.control_revision,
                    calls=self.calls,
                    profile=PROFILE,
                )
            ):
                raise WahaSafetyError("invalid_luna_migration")
            self.monthly_budget = dict(self.monthly_budget, profile=PROFILE)
            self.persistent_policy = dict(
                self.persistent_policy, monthly_budget=self.monthly_budget
            )
            self.control_revision += 1
        elif kind == "ycloud_price_review":
            if (
                self.price_review
                or not self.paused
                or self.unresolved
                or self.policy_revoked
                or not self.persistent_policy
                or not self.monthly_budget
                or entry["review"]
                != (
                    LEGACY_REVIEW
                    if self.monthly_budget["profile"] == LEGACY_PROFILE
                    else PRICE_REVIEW
                )
                or entry["policy_id"] != self.persistent_policy["id"]
                or not max(self.budget_last_at, REVIEW_AT)
                <= entry["at"]
                < PRICE_REVIEW["valid_until"]
                or entry["control_revision"] != self.control_revision
            ):
                raise WahaSafetyError("price_review_invalid")
            self.price_review = dict(entry["review"])
            self.monthly_budget = dict(self.monthly_budget, valid_until=PRICE_REVIEW["valid_until"])
            self.budget_last_at = entry["at"]
            self.control_revision += 1
        elif kind in ("manual_start", "manual_accepted"):
            key = entry.get("key", "")
            if not re.fullmatch("[a-f0-9]{64}", key) or self.persistent_policy is None:
                raise WahaSafetyError("invalid_manual_key")
            if kind == "manual_start":
                if (
                    self.paused
                    or self.policy_revoked
                    or key in self.manual_attempts
                    or not all(
                        re.fullmatch("[a-f0-9]{64}", entry.get(field, ""))
                        for field in ("actor", "digest", "cursor")
                    )
                ):
                    raise WahaSafetyError("invalid_manual_start")
                self.manual_attempts[key] = entry
            else:
                receipt = entry.get("receipt", "")
                if (
                    key not in self.manual_attempts
                    or key in self.manual_accepted
                    or not re.fullmatch("[a-f0-9]{64}", receipt)
                    or receipt in self.manual_accepted.values()
                ):
                    raise WahaSafetyError("invalid_manual_receipt")
                self.manual_accepted[key] = receipt
        elif kind == "ycloud_continuity":
            if (
                self.persistent_policy is None
                or type(entry.get("enabled")) is not bool
                or type(entry.get("desired")) is not bool
                or (entry["desired"] and not entry["enabled"])
                or type(entry.get("control_revision")) is not int
                or entry.get("control_revision") != self.control_revision
            ):
                raise WahaSafetyError("ycloud_continuity_history_invalid")
            self.continuity_enabled = entry["enabled"]
            self.continuity_desired = entry["desired"]
            self.control_revision += 1
        elif kind == "ycloud_admission_cutoff":
            try:
                cutoff = datetime.fromisoformat(entry["after"])
                if cutoff.utcoffset() is None or (
                    self.admission_after is not None and cutoff < self.admission_after
                ):
                    raise ValueError()
                self.admission_after = cutoff
            except (ValueError, KeyError, TypeError):
                raise WahaSafetyError("ycloud_admission_history_invalid") from None
        elif kind == "ycloud_audience_authorization":
            if (
                self.audience_authorization is not None
                or type(entry.get("authority_revision")) is not int
                or entry["authority_revision"] < 1
            ):
                raise WahaSafetyError("ycloud_audience_history_conflict")
            self.audience_authorization = validate_audience_authorization(
                entry["authorization"], self.persistent_policy
            )
        elif kind == "ycloud_continuous_policy":
            if self.persistent_policy is not None or entry["usage"] != {
                "calls": self.calls,
                "tokens": self.reserved_tokens,
                "microusd": self.reserved_microusd,
            }:
                raise WahaSafetyError("ycloud_policy_history_conflict")
            self.persistent_policy = validate_policy(entry["policy"], self.scope)
            self.call_cap = self.token_cap = self.cost_cap = 2**63 - 1
        elif (
            kind == "monthly_budget"
            and self.persistent_policy is not None
            and not self._prior_applied
        ):
            self._prior_applied = True
            month = period(self.persistent_policy["approved_at"])
            total = self.budget_months.get(month, 0) + microbrl(
                self.persistent_policy["prior_reservations"]["microusd"]
            )
            if total > 50_000_000:
                raise WahaSafetyError("monthly_budget_exhausted")
            self.budget_months[month] = total
        elif kind == "reserve":
            self._last_model_identity = None
            if "model_reservation" not in entry:
                return
            item = entry["model_reservation"]
            identity = model_key(item)
            if identity in self.model_reservations or not self._sequence_valid(
                item, entry["budget_profile"]
            ):
                raise WahaSafetyError("ycloud_reservation_conflict")
            if (
                item["policy_id"] != self.persistent_policy["id"]
                or item["amount_microbrl"] != entry["microbrl"]
                or reservation_cost(
                    item["input_tokens"], item["output_tokens"], profile=entry["budget_profile"]
                )
                != entry["microusd"]
            ):
                raise WahaSafetyError("ycloud_reservation_conflict")
            self.model_reservations[identity] = {
                **item,
                "period": entry["budget_period"],
                "revision": self.control_revision,
            }
            if entry["budget_profile"] == LEGACY_PROFILE:
                self.model_reservations[identity]["usage_profile"] = LEGACY_USAGE
            self._last_model_identity = identity
        elif kind == "settle" and self._last_model_identity is not None:
            if entry["known"]:
                self.known_models.add(self._last_model_identity)
            else:
                self.finished_unknown_models.add(self._last_model_identity)
        elif kind == "ycloud_finished_unknown_model":
            identity = entry["identity"]
            item = self.model_reservations.get(identity)
            if (
                not self.unresolved
                or identity != self._last_model_identity
                or identity not in self.finished_unknown_models
                or identity in self.retired_unknown_models
                or item is None
                or entry["digest"] != item["digest"]
            ):
                raise WahaSafetyError("ycloud_unknown_model_not_finished")
            # The request has exited locally; its full financial reservation and
            # one-shot identity remain. Unknown usage never becomes known usage.
            self.retired_unknown_models.add(identity)
            self.unresolved = False
        elif kind == "ycloud_usage_confirmed":
            identity = entry["identity"]
            item = self.model_reservations.get(identity)
            if (
                item is None
                or identity not in self.known_models
                or identity in self.confirmations
                or entry["profile"] != item.get("usage_profile", USAGE_PROFILE)
            ):
                raise WahaSafetyError("ycloud_usage_conflict")
            amount = usage_cost(
                entry["usage"],
                profile=entry["profile"],
                input_bound=item["input_tokens"],
                output_bound=item["output_tokens"],
            )
            if amount > item["amount_microbrl"]:
                raise WahaSafetyError("ycloud_usage_conflict")
            self.confirmations[identity] = entry["usage"]
        elif kind == "ycloud_usage_credit":
            identity = entry["identity"]
            item = self.model_reservations.get(identity)
            if item is None or identity not in self.confirmations or identity in self.credits:
                raise WahaSafetyError("ycloud_usage_conflict")
            actual = usage_cost(
                self.confirmations[identity], profile=item.get("usage_profile", USAGE_PROFILE)
            )
            receipt = settlement_receipt(identity, item, actual)
            if entry["receipt"] != receipt:
                raise WahaSafetyError("ycloud_usage_conflict")
            self.budget_months[item["period"]] -= receipt["released_microbrl"]
            self.credits[identity] = receipt

    def _reservation_metadata(self):
        return getattr(self, "_next_model_reservation", {})

    def set_continuity(self, *, enabled, desired):
        with self.lock:
            self.refresh()
            if (
                not self.continuous_required
                or self.persistent_policy is None
                or type(enabled) is not bool
                or type(desired) is not bool
                or (desired and not enabled)
            ):
                raise WahaSafetyError("ycloud_continuity_authorization_required")
            if (enabled, desired) != (self.continuity_enabled, self.continuity_desired):
                self.append(
                    {
                        "kind": "ycloud_continuity",
                        "enabled": enabled,
                        "desired": desired,
                        "control_revision": self.control_revision,
                    }
                )
                self._state()

    def retire_finished_unknown_model(self, identity):
        with self.lock:
            self.refresh()
            if identity in self.retired_unknown_models:
                return
            item = self.model_reservations.get(identity)
            if (
                not self.continuous_required
                or self.persistent_policy is None
                or not self.unresolved
                or identity != self._last_model_identity
                or identity not in self.finished_unknown_models
                or item is None
            ):
                raise WahaSafetyError("ycloud_unknown_model_not_finished")
            self.append(
                {
                    "kind": "ycloud_finished_unknown_model",
                    "identity": identity,
                    "digest": item["digest"],
                }
            )
            self._state()

    def confirm_usage(self, identity, usage):
        with self.lock:
            self.refresh()
            if identity not in self.known_models:
                raise WahaSafetyError("ycloud_usage_unresolved")
            item = self.model_reservations[identity]
            if item.get("usage_profile") == LEGACY_USAGE:
                raise WahaSafetyError("luna_policy_migration_required")
            usage_cost(usage, input_bound=item["input_tokens"], output_bound=item["output_tokens"])
            if identity in self.confirmations:
                if self.confirmations[identity] != usage:
                    raise WahaSafetyError("ycloud_usage_conflict")
                return
            self.append(
                {
                    "kind": "ycloud_usage_confirmed",
                    "identity": identity,
                    "profile": USAGE_PROFILE,
                    "usage": usage,
                }
            )
            self._state()

    def credit_usage(self, identity, receipt):
        with self.lock:
            self.refresh()
            item = self.model_reservations[identity]
            expected = settlement_receipt(
                identity,
                self.model_reservations[identity],
                usage_cost(
                    self.confirmations[identity], profile=item.get("usage_profile", USAGE_PROFILE)
                ),
            )
            if receipt != expected:
                raise WahaSafetyError("ycloud_usage_conflict")
            if identity not in self.credits:
                self.append(
                    {"kind": "ycloud_usage_credit", "identity": identity, "receipt": receipt}
                )
                self._state()

    def policy_current(self):
        with self.lock:
            return self._policy_current_snapshot()

    def adopt_audience(self, authorization, *, control_revision, authority_revision):
        with self.lock:
            self.refresh()
            authorization = validate_audience_authorization(authorization, self.persistent_policy)
            if (
                not self.paused
                or self.unresolved
                or not self.policy_current()
                or type(control_revision) is not int
                or control_revision != self.control_revision
                or type(authority_revision) is not int
                or authority_revision < 1
                or self.budget_clock() < authorization["approved_at"]
            ):
                raise WahaSafetyError("ycloud_audience_requires_current_paused_state")
            if self.audience_authorization is not None:
                if self.audience_authorization != authorization:
                    raise WahaSafetyError("ycloud_audience_cannot_be_replaced")
                return
            self.append(
                {
                    "kind": "ycloud_audience_authorization",
                    "authorization": authorization,
                    "authority_revision": authority_revision,
                }
            )
            self._state()

    def _policy_current_snapshot(self):
        if self.persistent_policy is None or self.policy_revoked or self.monthly_budget is None:
            return False
        try:
            at = self.budget_clock()
            return self.budget_last_at <= at < self.monthly_budget["valid_until"]
        except MonthlyBudgetError:
            return False

    def change(self, action, participant=None):
        with self.lock:
            if action == "resume":
                self.refresh()
                cutoff = max(
                    self.admission_after or datetime.min.replace(tzinfo=UTC), datetime.now(UTC)
                )
                self.append({"kind": "ycloud_admission_cutoff", "after": cutoff.isoformat()})
            return super().change(action, participant)

    def permits_generation(self, participant):
        with self.lock:
            allowed = super().permits_generation(participant)
            if self.continuous_required or self.persistent_policy is not None:
                return allowed and self.policy_current()
            return allowed

    def adopt_policy(self, policy, *, control_revision, authority_revision):
        with self.lock:
            self.refresh()
            policy = validate_policy(policy, self.scope)
            if (
                not self.paused
                or self.unresolved
                or self.policy_revoked
                or type(control_revision) is not int
                or control_revision != self.control_revision
                or type(authority_revision) is not int
                or authority_revision < 1
                or self.budget_clock() < max(policy["approved_at"], self.budget_last_at)
            ):
                raise WahaSafetyError("ycloud_policy_requires_current_paused_state")
            if self.persistent_policy is not None and self.persistent_policy != policy:
                raise WahaSafetyError("ycloud_policy_cannot_be_replaced")
            if self.persistent_policy is None:
                self.append(
                    {
                        "kind": "ycloud_continuous_policy",
                        "policy": policy,
                        "authority_revision": authority_revision,
                        "usage": {
                            "calls": self.calls,
                            "tokens": self.reserved_tokens,
                            "microusd": self.reserved_microusd,
                        },
                    }
                )
                self._state()
            if self.monthly_budget is None:
                # The remote approval fixes the initial carry's month, including
                # recovery after a response loss across a calendar boundary.
                self.append(
                    {
                        "kind": "monthly_budget",
                        "configuration": policy["monthly_budget"],
                        "carry_microusd": self.reserved_microusd,
                        "control_revision": self.control_revision,
                        "authority_revision": authority_revision,
                    }
                )
                self._state()
            return self.monthly_budget_status()

    def reserve(self, *, model_reservation=None, **kwargs):
        with self.lock:
            self.refresh()
            if self.continuous_required or self.persistent_policy is not None:
                if (self.monthly_budget and self.monthly_budget["profile"] != PROFILE) or (
                    self.persistent_policy
                    and self.persistent_policy["monthly_budget"]["profile"] != PROFILE
                ):
                    raise GenerationFailure("luna_policy_migration_required")
                if not self.policy_current():
                    raise GenerationFailure("monthly_budget_configuration_required")
                status = self.monthly_budget_status()
                if not status["available"]:
                    raise GenerationFailure(status["block_reason"])
                if (
                    kwargs.get("model") != MODEL
                    or type(kwargs.get("input_tokens")) is not int
                    or not 0 <= kwargs["input_tokens"] <= MAX_INPUT_TOKENS
                    or type(kwargs.get("output_tokens")) is not int
                    or not 0 < kwargs["output_tokens"] <= MAX_OUTPUT_TOKENS
                ):
                    raise GenerationFailure("ycloud_unpriced_model_request")
            if model_reservation is not None:
                if model_key(model_reservation) in self.model_reservations:
                    raise GenerationFailure("ycloud_model_already_reserved")
                if not self._sequence_valid(model_reservation, PROFILE) or (
                    "attempt" in model_reservation and self.manual_only
                ):
                    raise GenerationFailure("ycloud_correction_denied")
                expected = reservation_details(
                    model_reservation["identity"],
                    self.persistent_policy["id"],
                    kwargs["input_tokens"],
                    kwargs["output_tokens"],
                    correction="attempt" in model_reservation,
                    purpose=model_reservation.get("purpose"),
                )
                if model_reservation != expected:
                    raise GenerationFailure("ycloud_reservation_conflict")
            self._next_model_reservation = (
                {"model_reservation": model_reservation} if model_reservation else {}
            )
            try:
                return super().reserve(**kwargs)
            finally:
                self._next_model_reservation = {}

    def monthly_budget_status(self):
        with self.lock:
            return self._continuous_budget_status_snapshot()

    def _continuous_budget_status_snapshot(self):
        status = super().monthly_budget_status()
        if status is not None:
            if hasattr(self, "company_limit"):
                limit = min(status["limit_microbrl"], self.company_limit)
                status["limit_microbrl"] = limit
                used = status["reserved_microbrl"]
                status["remaining_microbrl"] = max(0, limit - used)
                status["alert_percent"] = (
                    100 if used >= limit else 80 if used * 5 >= limit * 4 else 0
                )
            released = sum(
                r["released_microbrl"]
                for r in self.credits.values()
                if r["period"] == status["period"]
            )
            status["released_microbrl"] = released
            status["gross_reserved_microbrl"] = status["reserved_microbrl"] + released
            status["confirmed_estimated_microbrl"] = sum(
                r["actual_microbrl"]
                for r in self.credits.values()
                if r["period"] == status["period"]
            )
            status["pending_usage_settlements"] = len(
                self.confirmations.keys() - self.credits.keys()
            )
            status["lifetime_caps_still_apply"] = self.persistent_policy is None
            status["monthly_model_cap"] = MONTHLY_MODEL_CAP
            status["monthly_submission_cap"] = MONTHLY_SUBMISSION_CAP
            status["previous_operations_microbrl"] = (
                microbrl(self.persistent_policy["prior_reservations"]["microusd"])
                if self.persistent_policy
                and period(self.persistent_policy["approved_at"]) == status["period"]
                else 0
            )
            if status["remaining_microbrl"] < microbrl(10) and status["block_reason"] is None:
                status["available"] = False
                status["block_reason"] = "monthly_budget_exhausted"
            status["models_reserved"] = sum(
                entry["kind"] == "reserve" and entry.get("budget_period") == status["period"]
                for entry in self.entries
            )
            status["transcriptions_reserved"] = sum(
                item["period"] == status["period"] for item in self.audio_reservations.values()
            )
            status["models_reserved"] += status["transcriptions_reserved"]
            for entry in self.entries:
                if (
                    entry["kind"] == "ycloud_continuous_policy"
                    and period(entry["policy"]["approved_at"]) == status["period"]
                ):
                    status["models_reserved"] += entry["usage"]["calls"]
            if status["models_reserved"] >= MONTHLY_MODEL_CAP:
                status["available"] = False
                status["block_reason"] = "monthly_model_cap_reached"
        return status


class YCloudModelReservation:
    """Called after local durable reservation and strictly before paid model I/O."""

    def __init__(
        self,
        witness,
        *,
        defer_reconciliation=False,
        correction_check=None,
        purpose=None,
        draft=False,
    ):
        if (draft or purpose is not None) and purpose not in PURPOSES:
            raise ValueError("invalid_model_purpose")
        self._identity = draft_identity if draft else logical_identity
        self.purpose = purpose
        self.check = correction_check
        self.witness = witness
        self.defer_reconciliation = defer_reconciliation

    def key(self, message):
        identity = self._identity(message.provider_message_id)
        if self.purpose:
            return call_key(identity, self.purpose)
        return ("2:" if self.check else "") + identity

    def prepare(self, journal):
        if not self.defer_reconciliation:
            self.reconcile(journal)

    def finish_unknown(self, journal, message, error):
        if error.error_code in {
            "provider_timeout",
            "provider_connection",
            "provider_rate_limit",
            "provider_unavailable",
        }:
            journal.retire_finished_unknown_model(self.key(message))

    def reserve_local(self, journal, message, **bounds):
        self.prepare(journal)
        journal.reserve(
            **bounds,
            model_reservation=reservation_details(
                self._identity(message.provider_message_id),
                self.witness.policy_id,
                bounds["input_tokens"],
                bounds["output_tokens"],
                correction=self.check is not None and not self.purpose,
                purpose=self.purpose,
            ),
        )

    def confirm(self, journal, message, metric):
        try:
            usage = confirmed_usage(metric)
            journal.confirm_usage(self.key(message), usage)
        except (ValueError, KeyError):
            return  # Uncertain accounting keeps the entire reservation.
        if self.purpose:
            self.reconcile(journal, only=self.key(message))
        else:
            self.prepare(journal)

    def reconcile(self, journal, *, only=None):
        # Credit failures must not turn a valid model reply into a second model
        # call. Confirmation survives restart; retrying only this mutation is safe.
        with journal.lock:
            journal.refresh()
            pending = [
                (
                    identity,
                    dict(journal.model_reservations[identity]),
                    dict(journal.confirmations[identity]),
                )
                for identity in journal.confirmations.keys() - journal.credits.keys()
                if only is None or identity == only
            ]
        # The background supervisor and post-completion path must stay bounded
        # even after a long outage. Boot/manual reconciliation keeps its original
        # complete sweep; each deferred tick submits at most one idempotent proof.
        if self.defer_reconciliation:
            pending = pending[:1]
        for identity, item, usage in pending:
            try:
                result = self.witness.command(
                    "settle_model",
                    identity=item["identity"],
                    **call_fields(item),
                    digest=item["digest"],
                    policy_id=item["policy_id"],
                    profile=item.get("usage_profile", USAGE_PROFILE),
                    usage=usage,
                )
                journal.credit_usage(identity, result.get("usage_settlement"))
            except (ValueError, WahaSafetyError, KeyError):
                continue
            except Exception:
                # Network/response loss retains local funds and durable proof.
                continue

    def __call__(self, message, *, input_tokens, output_tokens, model):
        if (
            model != MODEL
            or type(input_tokens) is not int
            or not 0 <= input_tokens <= MAX_INPUT_TOKENS
            or type(output_tokens) is not int
            or not 0 < output_tokens <= MAX_OUTPUT_TOKENS
        ):
            raise ValueError("ycloud_unpriced_model_request")
        identity = self._identity(message.provider_message_id)
        fields = reservation_details(
            identity,
            self.witness.policy_id,
            input_tokens,
            output_tokens,
            correction=self.check is not None and not self.purpose,
            purpose=self.purpose,
        )
        if getattr(self.witness, "pilot_binding", None):
            from .livia_pg.pilot import current_generation, grant

            result = grant(self.witness, "model", message.customer_address, **fields)
            if not current_generation(self.witness.pilot_store, message):
                raise ValueError("generation_authorization_changed")
        else:
            result = self.witness.command("model", **fields)
        if self.purpose:
            if (
                result.get("model_grant")
                != {"identity": identity, "purpose": self.purpose, "digest": fields["digest"]}
                or result.get("active") is not True
                or result.get("revoked") is not False
                or (result.get("policy") or {}).get("id") != self.witness.policy_id
                or (self.check and not self.check(True))
            ):
                raise ValueError("generation_authorization_changed")
        elif self.check and (
            result.get("correction_grant")
            != {"identity": identity, "attempt": 2, "digest": fields["digest"]}
            or not self.check(True)
        ):
            raise ValueError("generation_authorization_changed")


def call_fields(item):
    return {field: item[field] for field in ("attempt", "purpose") if field in item}


def reservation_details(
    identity, policy_id, input_tokens, output_tokens, *, correction=False, purpose=None
):
    reservation = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "amount_microbrl": microbrl(reservation_cost(input_tokens, output_tokens)),
    }
    if purpose is not None:
        if correction or purpose not in PURPOSES:
            raise ValueError("invalid_model_purpose")
        reservation["purpose"] = purpose
    elif correction:
        reservation["attempt"] = 2
    digest = hashlib.sha256(json.dumps(reservation, sort_keys=True).encode()).hexdigest()
    return {**reservation, "identity": identity, "policy_id": policy_id, "digest": digest}


def settlement_receipt(identity, item, actual):
    return {
        "identity": item["identity"],
        **call_fields(item),
        "digest": item["digest"],
        "profile": item.get("usage_profile", USAGE_PROFILE),
        "period": item["period"],
        "actual_microbrl": actual,
        "released_microbrl": item["amount_microbrl"] - actual,
    }
