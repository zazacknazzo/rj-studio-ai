"""YCloud's explicit continuous authorization, retaining the existing sealed journal."""

import hashlib
import json
import re
from datetime import UTC, datetime
from uuid import uuid4

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.waha_monthly_budget import (
    MAX_INPUT_TOKENS,
    MODEL,
    MonthlyBudgetError,
    configuration,
    microbrl,
    period,
    validate_configuration,
)
from rj_studio_ai.waha_safety import WahaSafetyError, WahaSafetyJournal
from rj_studio_ai.ycloud_audio_budget import AudioBudgetMixin, replay_audio

MONTHLY_MODEL_CAP = 1000
MONTHLY_SUBMISSION_CAP = 1000
MAX_OUTPUT_TOKENS = 8192


def logical_identity(provider_message_id):
    # Matches the original external model keys; changing policy cannot rearm them.
    return hashlib.sha256(("ycloud:" + provider_message_id).encode()).hexdigest()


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


class YCloudJournal(AudioBudgetMixin, WahaSafetyJournal):
    """Upgrade only this provider; legacy WAHA caps and policies remain unchanged."""

    def __init__(self, *args, continuous_required=False, **kwargs):
        self.continuous_required = continuous_required
        super().__init__(*args, **kwargs)

    def _state(self):
        super()._state()
        self.admission_after = None
        policy, revoked, audience = None, False, None
        usage = {"calls": 0, "tokens": 0, "microusd": 0}
        for entry in self.entries:
            if entry["kind"] == "ycloud_admission_cutoff":
                try:
                    cutoff = datetime.fromisoformat(entry["after"])
                    if cutoff.utcoffset() is None or (
                        self.admission_after is not None and cutoff < self.admission_after
                    ):
                        raise ValueError()
                    self.admission_after = cutoff
                except (ValueError, KeyError, TypeError):
                    raise WahaSafetyError("ycloud_admission_history_invalid") from None
            if entry["kind"] == "reserve":
                usage["calls"] += 1
                usage["tokens"] += entry["tokens"]
                usage["microusd"] += entry["microusd"]
            elif entry["kind"] == "ycloud_continuous_policy":
                if policy is not None or entry["usage"] != usage:
                    raise WahaSafetyError("ycloud_policy_history_conflict")
                policy = validate_policy(entry["policy"], self.scope)
            elif entry["kind"] == "emergency" and policy is not None:
                revoked = True
            elif entry["kind"] == "ycloud_audience_authorization":
                if (
                    audience is not None
                    or type(entry.get("authority_revision")) is not int
                    or entry["authority_revision"] < 1
                ):
                    raise WahaSafetyError("ycloud_audience_history_conflict")
                audience = validate_audience_authorization(entry["authorization"], policy)
        self.audience_authorization = audience
        if policy is not None:
            self.persistent_policy = policy
            self.policy_revoked = revoked
            # The owner replaced the test's lifetime ceilings with monthly gates.
            # Historical counters remain monotonic; the financial gate is mandatory.
            self.call_cap = self.token_cap = self.cost_cap = 2**63 - 1
            if self.monthly_budget is not None:
                month = period(policy["approved_at"])
                total = self.budget_months.get(month, 0) + microbrl(
                    policy["prior_reservations"]["microusd"]
                )
                if total > 50_000_000:
                    raise WahaSafetyError("monthly_budget_exhausted")
                self.budget_months[month] = total
        replay_audio(self)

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

    def reserve(self, **kwargs):
        with self.lock:
            self.refresh()
            if self.continuous_required or self.persistent_policy is not None:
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
            return super().reserve(**kwargs)

    def monthly_budget_status(self):
        with self.lock:
            return self._continuous_budget_status_snapshot()

    def _continuous_budget_status_snapshot(self):
        status = super().monthly_budget_status()
        if status is not None:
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

    def __init__(self, witness):
        self.witness = witness

    def __call__(self, message, *, input_tokens, output_tokens, model):
        if (
            model != MODEL
            or type(input_tokens) is not int
            or not 0 <= input_tokens <= MAX_INPUT_TOKENS
            or type(output_tokens) is not int
            or not 0 < output_tokens <= MAX_OUTPUT_TOKENS
        ):
            raise ValueError("ycloud_unpriced_model_request")
        identity = logical_identity(message.provider_message_id)
        reservation = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "amount_microbrl": microbrl(input_tokens * 5 + output_tokens * 10),
        }
        digest = hashlib.sha256(json.dumps(reservation, sort_keys=True).encode()).hexdigest()
        self.witness.command(
            "model",
            identity=identity,
            digest=digest,
            policy_id=self.witness.policy_id,
            **reservation,
        )
