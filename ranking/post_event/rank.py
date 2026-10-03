"""Interleaved post-event ranking.

  python3 ranking/post_event/rank.py --set suite_8_8
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ranking import accepted_submissions, condition, during_config, ensure_dir, post_config, probe_block  # noqa: E402
from zipcomp.game import load_suite  # noqa: E402
from zipcomp.isolate import run_isolated  # noqa: E402
from zipcomp.paths import RANKING, list_submissions, suite_boards_path  # noqa: E402
from zipcomp.stats import bootstrap_ci, geomean  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Post-event interleaved ranking")
    ap.add_argument("--set", dest="set_name", default="suite_8_8")
    ap.add_argument("--only", help="comma-separated submission_NN names")
    args = ap.parse_args()
    cfg = post_config()
    live = during_config()
    boards = [b.board_id for b in load_suite(suite_boards_path(args.set_name))]
    subs = accepted_submissions(args.only.split(",") if args.only else list_submissions())
    rng = random.Random(int(cfg.get("seed", 0)))
    if cfg.get("shuffle_boards", True):
        rng.shuffle(boards)
    if cfg.get("shuffle_submissions", True):
        rng.shuffle(subs)

    passes = int(cfg.get("passes", 2))
    reverse_second = bool(cfg.get("reverse_second_pass", True))
    repeats = int(cfg.get("repeats_per_cell", 1))
    probes = cfg.get("probe_boards") or [boards[0]]
    kind = cfg.get("probe_kind", "snake_feedback")
    every = int(cfg.get("probe_every_k_blocks", 4))
    tl = float(cfg.get("time_limit", 20.0))
    mx = int(cfg.get("max_expansions", 200_000))
    n_boot = int(cfg.get("bootstrap_samples", 2000))
    alpha = float(cfg.get("ci_alpha", 0.05))
    bref = live.get("bref_seconds")

    cells = []
    probes_log = []
    block = 0
    for p in range(passes):
        order = list(reversed(boards)) if (p == 1 and reverse_second) else list(boards)
        for bid in order:
            if cfg.get("cache_conditioning", True):
                condition(args.set_name, probes)
            if every and block % every == 0:
                probes_log.append(probe_block(args.set_name, probes, kind, tl, 400_000))
            for sub in subs:
                for r in range(repeats):
                    st = run_isolated("cost", args.set_name, bid, submission=sub,
                                      max_expansions=mx, time_limit=tl)
                    cells.append({
                        "pass": p,
                        "board": bid,
                        "submission": sub,
                        "repeat": r,
                        "elapsed": float(st.get("elapsed", st.get("wall", 0.0))),
                        "solved": bool(st.get("solved")),
                        "status": st.get("status"),
                        "expansions": st.get("expansions"),
                        "backtracks": st.get("backtracks"),
                        "tiebreaks": st.get("tiebreaks"),
                    })
            block += 1

    # Blocal from interleaved probes (median of probe sums).
    blocal = None
    if probes_log:
        blocal = statistics.median(p["sum"] for p in probes_log)

    by_sub: dict[str, list] = {s: [] for s in subs}
    for cell in cells:
        by_sub[cell["submission"]].append(cell)

    leaderboard = []
    for sub, xs in by_sub.items():
        times = [c["elapsed"] for c in xs]
        solved_boards = {}
        for c in xs:
            solved_boards.setdefault(c["board"], False)
            solved_boards[c["board"]] = solved_boards[c["board"]] or c["solved"]
        solved = sum(1 for v in solved_boards.values() if v)
        med, lo, hi = bootstrap_ci(times, statistics.median, n_boot, alpha, seed=cfg.get("seed", 0))
        gm = geomean(times)
        S = sum(times) / max(len(set(c["board"] for c in xs)), 1) * len(solved_boards)
        # Use median board-time * n_boards as a robust suite estimate
        board_medians = []
        for bid in {c["board"] for c in xs}:
            bt = [c["elapsed"] for c in xs if c["board"] == bid]
            board_medians.append(statistics.median(bt))
        suite = sum(board_medians) if board_medians else None
        normalized = None
        applied = False
        if bref is not None and blocal and suite is not None:
            normalized = suite * float(bref) / blocal
            applied = True
        leaderboard.append({
            "submission": sub,
            "solved": solved,
            "median_board_s": med,
            "median_ci95": [lo, hi],
            "geomean_board_s": gm,
            "suite_median_sum_s": suite,
            "normalized": normalized,
            "normalization_applied": applied,
            "n_measurements": len(xs),
        })

    def sk(row):
        t = row["normalized"] if row["normalized"] is not None else row["suite_median_sum_s"]
        return (-row["solved"], t if t is not None else 1e100)

    leaderboard.sort(key=sk)
    for i, row in enumerate(leaderboard, 1):
        row["rank"] = i

    out_dir = ensure_dir(os.path.join(RANKING, "post_event", "output"))
    payload = {
        "mode": "post-event",
        "set": args.set_name,
        "config": cfg,
        "during_event_config_snapshot": {
            "bref_seconds": bref,
            "stability_threshold": live.get("stability_threshold"),
            "awaiting_calibration": live.get("awaiting_calibration"),
        },
        "Blocal_from_probes": blocal,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "leaderboard": leaderboard,
        "cells": cells,
        "probes": probes_log,
        "board_order_pass0": boards,
        "submission_order": subs,
    }
    out = os.path.join(out_dir, f"final_{args.set_name}.json")
    with open(out, "w") as f:
        json.dump(payload, f, indent=1)
    print(f"{'rank':<6}{'submission':<18}{'solved':>8}{'suite s':>12}{'med board':>12}{'ci95 lo':>10}{'ci95 hi':>10}")
    for row in leaderboard:
        print(f"{row['rank']:<6}{row['submission']:<18}{row['solved']:>8}"
              f"{(row['suite_median_sum_s'] or 0):>12.4f}{(row['median_board_s'] or 0):>12.4f}"
              f"{(row['median_ci95'][0] or 0):>10.4f}{(row['median_ci95'][1] or 0):>10.4f}")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
