"""Provisional in-event ranking: condition → B1 → S×3 → B2.

  python3 ranking/during_event/rank.py --set suite_8_8
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ranking import accepted_submissions, condition, during_config, ensure_dir, probe_block, suite_time  # noqa: E402
from zipcomp.game import load_suite  # noqa: E402
from zipcomp.paths import RANKING, list_submissions, suite_boards_path  # noqa: E402
from zipcomp.stats import median, relative_discrepancy  # noqa: E402


def _board_ids(set_name: str) -> list[str]:
    return [b.board_id for b in load_suite(suite_boards_path(set_name))]


def evaluate_one(submission: str, set_name: str, cfg: dict, board_ids: list[str]) -> dict:
    repeats = int(cfg.get("repeats") or 3)
    probes = cfg.get("probe_boards") or [board_ids[0]]
    kind = cfg.get("probe_kind", "snake_feedback")
    tl = float(cfg.get("time_limit", 20.0))
    mx = int(cfg.get("max_expansions", 200_000))
    bmx = int(cfg.get("baseline_max_expansions", 400_000))
    threshold = cfg.get("stability_threshold")
    bref = cfg.get("bref_seconds")
    max_reruns = int(cfg.get("max_reruns", 1))

    attempts = []
    for attempt in range(max_reruns + 1):
        condition(set_name, probes)
        b1 = probe_block(set_name, probes, kind, tl, bmx)
        s_runs = []
        for _ in range(repeats):
            if cfg.get("condition_between_repeats", True):
                condition(set_name, probes)
            s_runs.append(suite_time(set_name, submission, board_ids, mx, tl))
        b2 = probe_block(set_name, probes, kind, tl, bmx)
        s_totals = [r["total"] for r in s_runs]
        s_med = statistics.median(s_totals)
        disc = relative_discrepancy(b1["sum"], b2["sum"])
        unstable = threshold is not None and disc > float(threshold)
        blocal = statistics.median([b1["sum"], b2["sum"]])
        normalized = None
        applied = False
        if bref is not None and blocal:
            normalized = s_med * float(bref) / blocal
            applied = True
        rec = {
            "attempt": attempt,
            "b1": b1,
            "b2": b2,
            "s_runs": s_runs,
            "S": s_med,
            "Blocal": blocal,
            "discrepancy": disc,
            "unstable": unstable,
            "normalized": normalized,
            "normalization_applied": applied,
            "solved": s_runs[0]["solved"] if s_runs else 0,
        }
        attempts.append(rec)
        if not unstable:
            break
    chosen = next((a for a in reversed(attempts) if not a["unstable"]), attempts[-1])
    return {
        "submission": submission,
        "chosen": chosen,
        "attempts": attempts,
        "provisional": True,
    }


def leaderboard_rows(results: list[dict]) -> list[dict]:
    rows = []
    for r in results:
        c = r["chosen"]
        rows.append({
            "submission": r["submission"],
            "solved": c["solved"],
            "S": c["S"],
            "normalized": c["normalized"],
            "normalization_applied": c["normalization_applied"],
            "unstable": c["unstable"],
            "Blocal": c["Blocal"],
            "discrepancy": c["discrepancy"],
            "provisional": True,
        })

    def sort_key(row):
        # Higher solved first. Then lower normalized time if present, else raw S.
        time_key = row["normalized"] if row["normalized"] is not None else row["S"]
        return (-row["solved"], time_key if time_key is not None else 1e100)

    rows.sort(key=sort_key)
    for i, row in enumerate(rows, 1):
        row["rank"] = i
    return rows


def main():
    ap = argparse.ArgumentParser(description="Provisional in-event ranking robot")
    ap.add_argument("--set", dest="set_name", default="suite_8_8")
    ap.add_argument("--only", help="comma-separated submission_NN names")
    args = ap.parse_args()
    cfg = during_config()
    boards = _board_ids(args.set_name)
    subs = accepted_submissions(args.only.split(",") if args.only else list_submissions())
    print(f"in-event rank  set={args.set_name}  submissions={subs}")
    print(f"awaiting_calibration={cfg.get('awaiting_calibration')}  "
          f"Bref={cfg.get('bref_seconds')}  threshold={cfg.get('stability_threshold')}")
    if cfg.get("bref_seconds") is None:
        print("WARNING: Bref is unset — ranking will use raw times (provisional, unnormalized).")

    results = []
    for name in subs:
        print(f"  measuring {name} ...", flush=True)
        results.append(evaluate_one(name, args.set_name, cfg, boards))

    rows = leaderboard_rows(results)
    out_dir = ensure_dir(os.path.join(RANKING, "during_event", "output"))
    payload = {
        "mode": "in-event",
        "set": args.set_name,
        "provisional": True,
        "config": cfg,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "leaderboard": rows,
        "raw": results,
    }
    out = os.path.join(out_dir, f"leaderboard_{args.set_name}.json")
    with open(out, "w") as f:
        json.dump(payload, f, indent=1)
    print(f"{'rank':<6}{'submission':<18}{'solved':>8}{'S s':>12}{'norm s':>12}{'unstable':>10}")
    for row in rows:
        ns = "-" if row["normalized"] is None else f"{row['normalized']:.4f}"
        print(f"{row['rank']:<6}{row['submission']:<18}{row['solved']:>8}"
              f"{row['S']:>12.4f}{ns:>12}{str(row['unstable']):>10}")
    print(f"\nwrote {out}  (PROVISIONAL)")


if __name__ == "__main__":
    main()
