"""Benchmark a submitted Search class on the test suite.

  python benchmark.py submissions/example_search.py --tiebreaker tiebreakers/greater_ij.py

For each board the submission and both baselines run --runs times (default 5).
Reported per board: mean / variance / stdev of wall time, expansions,
backtracks, tie-breaks, solved status, and the speed ratios
  speed_vs_snake          = t_snake / t_submission
  speed_vs_snake_feedback = t_snake_feedback / t_submission
(> 1 means the submission is faster). Results go to results/<name>.json.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics

from zipcomp.baselines import BASELINES
from zipcomp.engine import best_cost_search
from zipcomp.game import load_suite, validate_solution
from zipcomp.loader import load_search, load_tiebreaker

HERE = os.path.dirname(os.path.abspath(__file__))


def timed_runs(fn, board, runs):
    times, first = [], None
    for _ in range(runs):
        stats = fn(board)
        times.append(stats["elapsed"])
        if first is None:
            first = stats
        elif stats["expansions"] != first["expansions"]:
            raise RuntimeError("non-deterministic search: expansion counts differ between runs")
    ok = False
    if first["solution"]:
        ok, _ = validate_solution(board, first["solution"])
    summary = {k: v for k, v in first.items() if k not in ("solution", "elapsed")}
    summary.update(
        solved=ok,
        time_mean=statistics.fmean(times),
        time_var=statistics.variance(times) if runs > 1 else 0.0,
        time_std=statistics.stdev(times) if runs > 1 else 0.0,
        times=times,
    )
    return summary


def geomean(xs):
    xs = [x for x in xs if x and x > 0]
    return math.exp(statistics.fmean(math.log(x) for x in xs)) if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("search")
    ap.add_argument("--tiebreaker", default=os.path.join(HERE, "tiebreakers", "greater_ij.py"))
    ap.add_argument("--suite", default=os.path.join(HERE, "testcases", "boards.json"))
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--max-expansions", type=int, default=200_000)
    ap.add_argument("--time-limit", type=float, default=20.0)
    ap.add_argument("--boards", help="comma-separated board ids (default: all)")
    ap.add_argument("--fresh-baselines", action="store_true", help="re-time baselines instead of using the cache")
    ap.add_argument("--out")
    args = ap.parse_args()

    search = load_search(args.search)
    tb = load_tiebreaker(args.tiebreaker)
    name = getattr(search, "name", os.path.splitext(os.path.basename(args.search))[0])
    boards = load_suite(args.suite)
    if args.boards:
        wanted = set(args.boards.split(","))
        boards = [b for b in boards if b.board_id in wanted]

    def run_sub(board):
        return best_cost_search(board, search, tb, args.max_expansions, args.time_limit)

    cache_path = os.path.join(HERE, "results", "_baselines.json")
    cache = {}
    if not args.fresh_baselines and os.path.exists(cache_path):
        with open(cache_path) as f:
            cache = json.load(f)
    cache_tag = f"{os.path.abspath(args.suite)}|runs={args.runs}|tl={args.time_limit}"
    if cache.get("tag") != cache_tag:
        cache = {"tag": cache_tag, "boards": {}}

    rows = []
    hdr = (f"{'board':<9}{'ok':>3}{'t_mean ms':>11}{'t_var ms²':>11}{'expand':>9}{'backtr':>8}"
           f"{'ties':>7}{'snake ms':>10}{'x snake':>9}{'fb ms':>9}{'x fb':>8}")
    print(f"submission: {name}   tie-breaker: {getattr(tb, 'name', args.tiebreaker)}   runs: {args.runs}")
    print(hdr)
    print("-" * len(hdr))
    for board in boards:
        sub = timed_runs(run_sub, board, args.runs)
        base = cache["boards"].get(board.board_id)
        if base is None:
            base = {bn: timed_runs(lambda b, f=fn: f(b, time_limit=args.time_limit), board, args.runs)
                    for bn, fn in BASELINES.items()}
            cache["boards"][board.board_id] = base
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w") as f:
                json.dump(cache, f)
        row = {"board": board.board_id, "submission": sub, "baselines": base}
        for bn, b in base.items():
            # If the baseline gave up (limit hit) its time is a lower bound, so the ratio is too.
            row[f"speed_vs_{bn}"] = b["time_mean"] / sub["time_mean"] if sub["solved"] else None
            row[f"speed_vs_{bn}_lower_bound"] = sub["solved"] and not b["solved"]
        rows.append(row)

        def fmt(bn):
            x = row[f"speed_vs_{bn}"]
            if x is None:
                return "-"
            return (">" if row[f"speed_vs_{bn}_lower_bound"] else "") + f"{x:.2f}"

        print(f"{board.board_id:<9}{'Y' if sub['solved'] else 'N':>3}{sub['time_mean']*1e3:>11.2f}"
              f"{sub['time_var']*1e6:>11.4f}{sub['expansions']:>9}{sub['backtracks']:>8}{sub['tiebreaks']:>7}"
              f"{base['snake']['time_mean']*1e3:>10.2f}{fmt('snake'):>9}"
              f"{base['snake_feedback']['time_mean']*1e3:>9.2f}{fmt('snake_feedback'):>8}")

    subs = [r["submission"] for r in rows]
    summary = {
        "submission": name,
        "tiebreaker": getattr(tb, "name", args.tiebreaker),
        "runs": args.runs,
        "boards": len(rows),
        "solved": sum(s["solved"] for s in subs),
        "avg_time_mean": statistics.fmean(s["time_mean"] for s in subs),
        "avg_time_var": statistics.fmean(s["time_var"] for s in subs),
        "total_expansions": sum(s["expansions"] for s in subs),
        "total_backtracks": sum(s["backtracks"] for s in subs),
        "total_tiebreaks": sum(s["tiebreaks"] for s in subs),
        "avg_backtracks": statistics.fmean(s["backtracks"] for s in subs),
        "avg_tiebreaks": statistics.fmean(s["tiebreaks"] for s in subs),
        "baseline_solved": {bn: sum(r["baselines"][bn]["solved"] for r in rows) for bn in BASELINES},
        "ratio_lower_bound_boards": {bn: sum(r[f"speed_vs_{bn}_lower_bound"] for r in rows) for bn in BASELINES},
        "geomean_speed_vs_snake": geomean([r["speed_vs_snake"] for r in rows]),
        "geomean_speed_vs_snake_feedback": geomean([r["speed_vs_snake_feedback"] for r in rows]),
        "total_time_ratio_vs_snake": sum(r["baselines"]["snake"]["time_mean"] for r in rows)
                                     / sum(s["time_mean"] for s in subs),
        "total_time_ratio_vs_snake_feedback": sum(r["baselines"]["snake_feedback"]["time_mean"] for r in rows)
                                              / sum(s["time_mean"] for s in subs),
    }
    print("-" * len(hdr))
    for k, v in summary.items():
        print(f"{k:>36}: {v:.4g}" if isinstance(v, float) else f"{k:>36}: {v}")

    out = args.out or os.path.join(HERE, "results", f"{name}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump({"summary": summary, "rows": rows}, f, indent=1)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
