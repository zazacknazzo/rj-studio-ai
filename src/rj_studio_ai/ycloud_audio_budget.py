"""Additive audio pricing on the existing policy, journal and shared BRL ceiling."""

import json
import re

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.waha_monthly_budget import LIMIT_MICROBRL, microbrl, period
from rj_studio_ai.waha_safety import WahaSafetyError

AUDIO_MODEL = "gpt-transcribe"
MAX_AUDIO_SECONDS = 180
MAX_AUDIO_BYTES = 16 * 1024 * 1024
AUDIO_MICROUSD = 13_500  # USD0.0045/minute, reserve the full allowed three minutes.
AUDIO_MICROBRL = microbrl(AUDIO_MICROUSD)


def validate_audio_authorization(value, policy, audience):
    try:
        if (
            not policy
            or not audience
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
            "audience_authorization_id": audience["id"],
            "approved_at": value["approved_at"],
            "approval_sha256": value["approval_sha256"],
            "model": AUDIO_MODEL,
            "maximum_seconds": MAX_AUDIO_SECONDS,
            "maximum_bytes": MAX_AUDIO_BYTES,
            "reservation_microusd": AUDIO_MICROUSD,
            "reservation_microbrl": AUDIO_MICROBRL,
            "valid_until": policy["monthly_budget"]["valid_until"],
        }
        if value != expected or any(
            type(value.get(k)) is not int
            for k in (
                "version",
                "maximum_seconds",
                "maximum_bytes",
                "reservation_microusd",
                "reservation_microbrl",
                "valid_until",
            )
        ):
            raise ValueError()
        return json.loads(json.dumps(value))
    except (TypeError, ValueError, KeyError):
        raise WahaSafetyError("ycloud_audio_authorization_invalid") from None


def replay_audio(journal):
    grant, reservations = None, {}
    last_at = 0
    for entry in journal.entries:
        kind = entry["kind"]
        if kind == "reserve" and "budget_at" in entry:
            if entry["budget_at"] < last_at:
                raise WahaSafetyError("monthly_budget_clock_rollback")
            last_at = entry["budget_at"]
        elif kind == "ycloud_audio_authorization":
            if (
                grant is not None
                or type(entry.get("authority_revision")) is not int
                or entry["authority_revision"] < 1
            ):
                raise WahaSafetyError("ycloud_audio_history_conflict")
            grant = validate_audio_authorization(
                entry["authorization"], journal.persistent_policy, journal.audience_authorization
            )
        elif kind == "ycloud_audio_reservation":
            identity = entry.get("identity")
            at = entry.get("budget_at")
            if (
                grant is None
                or entry.get("authorization_id") != grant["id"]
                or not isinstance(identity, str)
                or not re.fullmatch("[a-f0-9]{64}", identity)
                or identity in reservations
                or type(at) is not int
                or not max(last_at, grant["approved_at"]) <= at < grant["valid_until"]
                or entry.get("budget_period") != period(at)
                or entry.get("microbrl") != AUDIO_MICROBRL
            ):
                raise WahaSafetyError("ycloud_audio_reservation_invalid")
            last_at = at
            reservations[identity] = {"outcome": "pending", "period": period(at)}
            journal.calls += 1
            journal.reserved_microusd += AUDIO_MICROUSD
            journal.budget_months[period(at)] = (
                journal.budget_months.get(period(at), 0) + AUDIO_MICROBRL
            )
        elif kind == "ycloud_audio_settlement":
            item = reservations.get(entry.get("identity"))
            if (
                item is None
                or item["outcome"] != "pending"
                or entry.get("outcome") not in {"transcribed", "failed", "unknown"}
            ):
                raise WahaSafetyError("ycloud_audio_settlement_invalid")
            item["outcome"] = entry["outcome"]
    if any(total > LIMIT_MICROBRL for total in journal.budget_months.values()):
        raise WahaSafetyError("monthly_budget_exhausted")
    journal.budget_last_at = max(journal.budget_last_at, last_at)
    journal.audio_authorization, journal.audio_reservations = grant, reservations


class AudioBudgetMixin:
    def adopt_audio(self, authorization, *, control_revision, authority_revision):
        with self.lock:
            self.refresh()
            value = validate_audio_authorization(
                authorization, self.persistent_policy, self.audience_authorization
            )
            if (
                not self.paused
                or self.unresolved
                or not self.policy_current()
                or type(control_revision) is not int
                or control_revision != self.control_revision
                or type(authority_revision) is not int
                or authority_revision < 1
                or self.budget_clock() < value["approved_at"]
            ):
                raise WahaSafetyError("ycloud_audio_requires_current_paused_state")
            if self.audio_authorization is not None:
                if self.audio_authorization != value:
                    raise WahaSafetyError("ycloud_audio_cannot_be_replaced")
                return
            self.append(
                {
                    "kind": "ycloud_audio_authorization",
                    "authorization": value,
                    "authority_revision": authority_revision,
                }
            )
            self._state()

    def reserve_audio(self, identity):
        with self.lock:
            self.refresh()
            grant = self.audio_authorization
            if (
                not grant
                or not self.permits_generation("global")
                or self.unresolved
                or identity in self.audio_reservations
                or not re.fullmatch("[a-f0-9]{64}", identity)
            ):
                raise GenerationFailure("ycloud_audio_reservation_denied")
            at = self.budget_clock()
            if (
                not grant["approved_at"] <= at < grant["valid_until"]
                or at < self.budget_last_at
                or self.monthly_budget_status()["models_reserved"] >= 1000
                or self.budget_months.get(period(at), 0) + AUDIO_MICROBRL
                > min(LIMIT_MICROBRL, getattr(self, "company_limit", LIMIT_MICROBRL))
            ):
                raise GenerationFailure("ycloud_audio_budget_exhausted")
            self.append(
                {
                    "kind": "ycloud_audio_reservation",
                    "identity": identity,
                    "authorization_id": grant["id"],
                    "budget_at": at,
                    "budget_period": period(at),
                    "microbrl": AUDIO_MICROBRL,
                }
            )
            self._state()

    def settle_audio(self, identity, outcome):
        with self.lock:
            self.refresh()
            if (
                identity in self.audio_reservations
                and self.audio_reservations[identity]["outcome"] == "pending"
            ):
                self.append(
                    {"kind": "ycloud_audio_settlement", "identity": identity, "outcome": outcome}
                )
                self._state()
