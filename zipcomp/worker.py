"""One isolated search/baseline run. Used by the ranking robot.

  python3 -m zipcomp.worker --kind score --submission submission_01 --set set_01 --board board_01
"""

from __future__ import annotations

import argparse
import json
import os
import sys

# Ensure repo root is importable even when launched as -m from elsewhere.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["score", "snake", "snake_feedback"], required=True)
    ap.add_argument("--submission")
    ap.add_argument("--set", dest="set_name", required=True)
    ap.add_argument("--board", required=True)
    ap.add_argument("--max-expansions", type=int, default=200_000)
    ap.add_argument("--time-limit", type=float, default=20.0)
    ap.add_argument("--baseline-max-expansions", type=int, default=2_000_000)
    args = ap.parse_args()

    from zipcomp.baselines import BASELINES
    from zipcomp.engine import best_score_search
    from zipcomp.game import load_suite, validate_solution
    from zipcomp.loader import load_submission
    from zipcomp.paths import set_boards_path

    boards = load_suite(set_boards_path(args.set_name))
    board = next((b for b in boards if b.board_id == args.board), None)
    if board is None:
        raise SystemExit(f"unknown board {args.board}")

    if args.kind == "score":
        if not args.submission:
            raise SystemExit("--submission required for kind=score")
        scorer, tb, _ = load_submission(args.submission)
        stats = best_score_search(board, scorer, tb, args.max_expansions, args.time_limit)
    else:
        fn = BASELINES[args.kind]
        stats = fn(board, max_expansions=args.baseline_max_expansions, time_limit=args.time_limit)

    ok = False
    if stats.get("solution"):
        ok, _ = validate_solution(board, stats["solution"])
    out = {k: v for k, v in stats.items() if k != "solution"}
    out["solved"] = ok
    json.dump(out, sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
