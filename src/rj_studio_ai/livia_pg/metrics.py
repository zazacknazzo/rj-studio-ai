"""Private counters for C. Consume completed diagnostics, never judge prose or call a model."""

from collections import Counter
from math import ceil

ERRORS = {"incorrect", "unsupported"}
LABELS = ERRORS | {"correct"}


def _ratio(count, total):
    return {"count": count, "total": total, "rate": count / total if total else None}


def _tally(rows):
    counts = Counter()
    latency = []
    for row in rows:
        counts[row["status"]] += 1
        if row.get("latency_ms") is not None:
            latency.append(row["latency_ms"])
        if row.get("cost_microbrl") is None:
            counts["unknown"] += 1
        else:
            counts["cost"] += row["cost_microbrl"]

        review = row.get("review") or {}
        counts["severe"] += review.get("severe") is True
        original = row.get("original")
        if not original and not row.get("correction"):
            continue
        counts["originals"] += bool(original)
        corrected = bool(row.get("correction"))
        counts["corrections"] += corrected
        first = review.get("original") if original else None
        counts["reviewed"] += first in LABELS
        counts["raw_errors"] += first in ERRORS
        counts["raw_unsupported"] += first == "unsupported"
        has_claims = review.get("claims")
        if isinstance(has_claims, bool):
            counts["inspected"] += 1
            counts["claims"] += has_claims
        # The independent label is attached to the specific proposal, never the vote.
        for key, candidate, vote in (
            ("first", first, row.get("audit")),
            ("second", review.get("correction"), row.get("reaudit") if corrected else None),
        ):
            if not vote or not isinstance(vote.get("approved"), bool):
                continue
            counts[key + "_audited"] += 1
            if key == "first" and has_claims is True and vote.get("claims"):
                counts["covered"] += 1
            if candidate in ERRORS:
                counts[key + "_bad"] += 1
                counts[key + "_missed"] += vote["approved"]
            elif candidate == "correct":
                counts[key + "_good"] += 1
                counts[key + "_false"] += not vote["approved"]

        delivered = row["status"] == "approved" and bool(row.get("final"))
        counts["delivered"] += delivered
        last = "correction" if corrected else "original"
        literal = delivered and row["final"] == row[last]
        counts["literal"] += literal
        # If capture ever diverges, its correctness is unknown without a separate label.
        final = review.get(last) if literal else None
        counts["final_reviewed"] += final in LABELS
        counts["final_errors"] += final in ERRORS
        counts["final_unsupported"] += final == "unsupported"
        if corrected and first in ERRORS:
            counts["repair_attempts"] += 1
            counts["fixed"] += final == "correct"

    latency.sort()
    n = len(rows)
    unknown = counts["unknown"]
    result = dict(
        turns=n,
        originals=counts["originals"],
        delivered=counts["delivered"],
        retained=n - counts["delivered"],
        reviewed=counts["reviewed"],
        severe=counts["severe"],
        human_review=counts["review"],
        technical=counts["technical"],
        context=counts["context"],
        timeout=counts["timeout"],
        budget=counts["budget"],
        superseded=counts["superseded"],
        corrections=counts["corrections"],
        cost_microbrl=None if unknown else counts["cost"],
        cost_known_microbrl=counts["cost"],
        cost_unknown=unknown,
        cost_per_turn_microbrl=counts["cost"] / n if n and not unknown else None,
        latencies=len(latency),
        latency_p50_ms=latency[ceil(0.5 * len(latency)) - 1] if latency else None,
        latency_p95_ms=latency[ceil(0.95 * len(latency)) - 1] if latency else None,
        raw_errors=_ratio(counts["raw_errors"], counts["reviewed"]),
        raw_contradicted=_ratio(
            counts["raw_errors"] - counts["raw_unsupported"], counts["reviewed"]
        ),
        raw_unsupported=_ratio(counts["raw_unsupported"], counts["reviewed"]),
        final_errors=_ratio(counts["final_errors"], counts["final_reviewed"]),
        final_contradicted=_ratio(
            counts["final_errors"] - counts["final_unsupported"], counts["final_reviewed"]
        ),
        final_unsupported=_ratio(counts["final_unsupported"], counts["final_reviewed"]),
        claims=_ratio(counts["claims"], counts["inspected"]),
        claim_coverage=_ratio(counts["covered"], counts["claims"]),
        audited=_ratio(counts["first_audited"], counts["originals"]),
        literal=_ratio(counts["literal"], counts["delivered"]),
        fixed=_ratio(counts["fixed"], counts["repair_attempts"]),
    )
    for key, prefix in (("first", ""), ("second", "reaudit_")):
        errors = counts[key + "_bad"]
        missed = counts[key + "_missed"]
        result[prefix + "detected"] = _ratio(errors - missed, errors)
        result[prefix + "missed"] = _ratio(missed, errors)
        result[prefix + "false_blocks"] = _ratio(counts[key + "_false"], counts[key + "_good"])
    return result


def report(rows, *, reviewer="owner"):
    """One row per turn. Keep fixture labels and human review in separate reports."""
    if reviewer not in {"owner", "fixture"}:
        raise ValueError("Unknown reviewer")
    groups = {"simulation": [], "real": []}
    for row in rows:
        if (row.get("review") or {}).get("reviewer", "owner") == reviewer:
            groups[row["source"]].append(row)
    return {key: _tally(group) for key, group in groups.items()}
