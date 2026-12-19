"""Project the existing budget bound on either revision, without reserving anything."""

import json
from statistics import mean

from replay_livia30 import CASES, turn

from rj_studio_ai.ycloud_policy import reservation_details


def estimate():
    rows = []
    for case in CASES:
        wire = turn(case)[0]
        bound = len(json.dumps(wire, ensure_ascii=False).encode()) + 1024
        reservation = reservation_details(
            "synthetic", "synthetic", bound, wire["max_output_tokens"]
        )
        rows.append(
            dict(
                case=case[0],
                input_bound=bound,
                output_bound=wire["max_output_tokens"],
                microbrl=reservation["amount_microbrl"],
            )
        )
    return dict(mean_brl=mean(r["microbrl"] for r in rows) / 1e6, rows=rows)


if __name__ == "__main__":
    print(json.dumps(estimate(), indent=2))
