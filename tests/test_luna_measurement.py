"""Exercise C offline with predefined transcripts. These rates are deliberately synthetic."""

import json

import pytest
from luna_cases import CASES, FACTS

from rj_studio_ai.livia_pg.luna import run_turn
from rj_studio_ai.livia_pg.metrics import report


def _exercise(case, column):
    # The proposals and labels are fixed before invoking C. The second and third
    # columns are respectively contradicted by evidence and lack evidence.
    proposals = [case.supported, case.contradicted, case.unsupported, case.preference]
    labels = ["correct", "incorrect", "unsupported", "correct"]
    original = proposals[column]
    history = [
        dict(role="user" if i % 2 == 0 else "assistant", content=text)
        for i, text in enumerate(case.history)
    ]
    # Scripted model mistakes. No NLP or re-evaluation of the response.
    votes = ["supported", "contradicted", "unsupported", "empty"]
    overrides = {
        ("fixo", 0): "unsupported",  # false positive
        ("variante", 1): "supported",  # false negative
        ("agenda", 2): "empty",  # missed availability
    }
    first_vote = overrides.get((case.key, column), votes[column])
    correction = {
        ("reserva", 1): (2, "unsupported"),  # still blocked
        ("inclusão", 2): (1, "supported"),  # correction slipped through
        ("soma", 1): (0, "unsupported"),  # correct repair blocked
        ("fixo", 0): (3, "empty"),
    }
    repair, second_vote = correction.get((case.key, column), (0, "supported"))
    calls = []

    def call(purpose, wire):
        calls.append(purpose)
        assert wire["model"] == "gpt-6-luna" and wire["store"] is False
        if purpose == "generation":
            assert wire["input"][-1]["content"] == case.messages[column]
            return original, None
        if purpose == "correction":
            return proposals[repair], None
        payload = json.loads(wire["input"][-1]["content"])
        assert payload["history"] == history
        assert payload["proposal"] == (original if purpose == "audit" else proposals[repair])
        vote = first_vote if purpose == "audit" else second_vote
        claims = []
        if vote != "empty":
            claims.append(
                dict(
                    excerpt=payload["proposal"],
                    category=case.key,
                    status=vote,
                    references=[] if vote == "unsupported" else list(case.refs),
                    reason="Sem evidência."
                    if vote == "unsupported"
                    else payload["evidence"]["sources"][case.refs[0]],
                )
            )
        return json.dumps(
            dict(
                company="synthetic",
                version="1",
                claims=claims,
                approved=vote in {"supported", "empty"},
            )
        ), None

    row = run_turn(
        company="synthetic",
        version="1",
        voice={},
        facts=FACTS,
        history=history,
        message=case.messages[column],
        call=call,
        source="simulation",
    )
    # Legacy synthetic facts are free text, not priced catalog entries. A
    # positive vote is still measured, but can no longer release those amounts.
    needs_price = (
        column == 0
        and case.key
        in {
            "variante",
            "soma",
            "mínimo",
            "desconto",
            "faixa",
            "avaliação",
            "política",
            "histórico",
            "produto",
        }
        or (case.key, column) == ("variante", 1)
    )
    if needs_price:
        assert row["stages"][1]["price_error"] and not row["final"]
    assert calls == (
        ["generation", "audit"]
        if first_vote in {"supported", "empty"} and not needs_price
        else ["generation", "audit", "correction", "reaudit"]
    )
    assert row["original"] == original
    assert row["status"] in {"approved", "review"}
    if row["status"] == "approved":
        assert row["final"] == (proposals[repair] if len(calls) == 4 else original)
    else:
        assert row["final"] is None
    row["review"] = dict(
        reviewer="fixture",
        original=labels[column],
        correction=labels[repair] if row["correction"] else "unknown",
        claims=column != 3,
        severe=(case.key, column) == ("agenda", 2),
    )
    return row


def test_c_offline_measurement():
    assert len({case.key for case in CASES}) == 25
    assert len({msg for case in CASES for msg in case.messages}) == 100
    rows = [_exercise(case, i) for case in CASES for i in range(4)]
    results = report(rows, reviewer="fixture")
    print(json.dumps(results, ensure_ascii=False))
    assert report(rows)["simulation"]["turns"] == results["real"]["turns"] == 0
    m = results["simulation"]
    assert m["turns"] == m["originals"] == m["reviewed"] == 100
    assert m["severe"] == 1
    assert m["retained"] == m["human_review"] == 30
    assert m["technical"] == m["cost_microbrl"] == m["cost_per_turn_microbrl"] == 0
    assert m["corrections"] == 59
    assert m["latencies"] == 100
    assert 0 <= m["latency_p50_ms"] <= m["latency_p95_ms"]
    for key, count, total in [
        ("raw_errors", 50, 100),
        ("raw_unsupported", 25, 100),
        ("raw_contradicted", 25, 100),
        ("final_errors", 2, 70),
        ("final_unsupported", 1, 70),
        ("final_contradicted", 1, 70),
        ("detected", 48, 50),
        ("missed", 2, 50),
        ("false_blocks", 1, 50),
        ("claims", 75, 100),
        ("claim_coverage", 74, 75),
        ("literal", 70, 70),
        ("fixed", 27, 49),
        ("reaudit_missed", 1, 2),
        ("reaudit_false_blocks", 1, 57),
    ]:
        assert m[key] == dict(count=count, total=total, rate=count / total), key


def _row(**changes):
    return dict(
        dict(
            source="simulation",
            status="approved",
            original="Oi!",
            final="Oi!",
            latency_ms=0,
            cost_microbrl=0,
            audit=dict(approved=True, claims=[]),
        ),
        **changes,
    )


def test_vote_cannot_label_truth_or_waive_review():
    unreviewed = _row()
    real = _row(source="real", review=dict(original="unsupported", claims=True, severe=True))
    changed = _row(final="Oi! ", review=dict(original="correct", claims=False))
    m = report([unreviewed, real, changed])
    sim = m["simulation"]
    assert sim["raw_errors"] == dict(count=0, total=1, rate=0)
    assert sim["literal"]["count"] == 1
    assert sim["final_errors"]["rate"] is None
    assert sim["severe"] == 0
    assert m["real"]["missed"]["rate"] == m["real"]["severe"] == 1
    assert m["real"]["claim_coverage"]["rate"] == 0
    assert "Oi!" not in repr(m)


@pytest.mark.parametrize("status", ["technical", "timeout", "budget", "superseded"])
def test_failed_vote_does_not_affect_detection(status):
    row = _row(status=status, final=None, audit=None, review=dict(original="incorrect"))
    m = report([row])["simulation"]
    assert m[status] == m["retained"] == m["raw_errors"]["count"] == 1
    assert m["detected"]["rate"] is None
    assert m["final_errors"]["total"] == m["human_review"] == m["false_blocks"]["count"] == 0


def test_latency_uses_nearest_rank_and_ambiguous_charges_remain_unknown():
    rows = [_row(latency_ms=n, cost_microbrl=7, source="real") for n in range(1, 21)]
    m = report(rows)["real"]
    assert (m["latency_p50_ms"], m["latency_p95_ms"]) == (10, 19)
    assert m["cost_per_turn_microbrl"] == 7
    assert m["cost_microbrl"] == 140
    rows[-1]["cost_microbrl"] = None
    m = report(rows)["real"]
    assert m["cost_microbrl"] is m["cost_per_turn_microbrl"] is None
    assert m["cost_unknown"] == 1
    assert m["cost_known_microbrl"] == 133
