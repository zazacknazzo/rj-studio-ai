"""Explicit local maintenance for copied reply-review context; no customer sends."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from rj_studio_ai.knowledge_versions import KnowledgeVersions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["purge-review-evidence"])
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument(
        "--before",
        type=lambda value: datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC),
        required=True,
        help="Exclusive UTC date cutoff (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--apply", action="store_true", help="Redact copies; default only reports counts"
    )
    args = parser.parse_args(argv)
    if not args.database.is_file():
        parser.error("existing intelligence database required")
    result = KnowledgeVersions(args.database).purge_review_evidence(
        args.scope, before=args.before, apply=args.apply
    )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
