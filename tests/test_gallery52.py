"""Blinding and measurement without API calls or model-based grading."""

import json
from pathlib import Path

import pytest


@pytest.fixture
def gallery(monkeypatch):
    monkeypatch.syspath_prepend(str(Path("checks/livia").resolve()))
    import gallery52

    return gallery52


def capture(path, sha):
    rows = []
    for n, reply in enumerate(("Só um instante.", None), 1):
        rows.append(
            dict(
                case=f"private-{n}",
                index=1,
                sha=sha,
                question="</script><b>Oi</b>",
                reply=reply,
                delivery="accepted" if reply else None,
                elapsed_ms=97 * n,
                reserved=20,
                trace=dict(
                    source="simulation",
                    original="interno",
                    final=reply,
                    cost_microbrl=0,
                    audit=dict(approved=bool(reply)),
                    stages=[dict(attempted=False)],
                    status="approved" if reply else "review",
                ),
            )
        )
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return [path]


def test_blind_comparison_and_review(gallery, tmp_path):
    base = capture(tmp_path / "base.jsonl", "old-sha")
    candidate = capture(tmp_path / "new.jsonl", "new-sha")
    out = tmp_path / "pair"
    report = gallery.build(base, candidate, out)
    assert report["candidate"]["technical"] is None
    text = (out / "galeria.html").read_text()
    assert not any(
        t in text for t in ("old-sha", "new-sha", "private-1", "interno", "</script><b>")
    )
    key = json.loads((out / "chave.json").read_text())
    assert {p["candidate"] for p in key["pairs"]} == {"A", "B"}
    labels = json.loads((out / "avaliacao.json").read_text())
    for case, review in labels["base"].items():
        resolved = case == "private-1"
        review.update(
            resolved=resolved,
            handoff="none" if resolved else "technical",
            repeated=0,
            lost=0,
            false_veto=int(not resolved),
            missed=0,
            material=0,
        )
    rows = gallery.collect(base)
    stats = gallery.summary(rows, labels["base"])
    assert stats["delivered"] == 1 and stats["turns"] == 2
    assert (stats["p50_ms"], stats["p95_ms"], stats["calls"]) == (97, 194, 0)
    assert stats["technical"]["resolved"] == 1 and stats["technical"]["false_veto"] == 1
    rows["private-2"][0]["question"] = "changed"
    with pytest.raises(ValueError):
        gallery.summary(rows, labels["base"])
    with pytest.raises(ValueError):
        gallery.collect(base + base)
