"""Evaluate a named submission against a named test set; write results.csv."""

from __future__ import annotations

import csv
import json
import os
import statistics
import time

from .baselines import BASELINES
from .engine import best_score_search
from .game import load_suite, validate_solution
from .loader import load_submission
from .paths import ROOT, set_baselines_path, set_boards_path
from .stats import geomean, mean_var_std


def timed_runs(fn, board, runs: int) -> dict:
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
    mean, var, std = mean_var_std(times)
    summary.update(solved=ok, time_mean=mean, time_var=var, time_std=std, times=times)
    return summary


def load_baseline_cache(set_name: str) -> dict:
    path = set_baselines_path(set_name)
    if os.path.isfile(path):
        with open(path) as f:
            return json.load(f)
    return {"boards": {}}


def time_baselines_for_board(board, runs: int, time_limit: float, max_expansions: int) -> dict:
    out = {}
    for name, fn in BASELINES.items():
        out[name] = timed_runs(
            lambda b, f=fn: f(b, max_expansions=max_expansions, time_limit=time_limit),
            board,
            runs,
        )
        # Drop solution lists from cache (large, not needed for ratios).
        out[name].pop("solution", None)
    return out


def ratio_vs(base: dict, sub: dict) -> tuple[float | None, bool]:
    if not sub.get("solved") or not sub.get("time_mean"):
        return None, False
    lower = not base.get("solved")
    return base["time_mean"] / sub["time_mean"], lower


def evaluate_submission(
    submission: str,
    set_name: str,
    runs: int = 5,
    max_expansions: int = 200_000,
    time_limit: float = 20.0,
    boards_filter: list[str] | None = None,
    fresh_baselines: bool = False,
    baseline_runs: int | None = None,
    baseline_time_limit: float | None = None,
    baseline_max_expansions: int = 2_000_000,
) -> dict:
    scorer, tb, folder = load_submission(submission)
    name = getattr(scorer, "name", submission)
    tb_name = getattr(tb, "name", "tiebreaker")
    boards = load_suite(set_boards_path(set_name))
    if boards_filter:
        wanted = set(boards_filter)
        boards = [b for b in boards if b.board_id in wanted]
        if not boards:
            raise ValueError("no boards matched --boards filter")

    cache = {"boards": {}} if fresh_baselines else load_baseline_cache(set_name)
    cache.setdefault("boards", {})
    b_runs = baseline_runs if baseline_runs is not None else runs
    b_tl = baseline_time_limit if baseline_time_limit is not None else time_limit

    def run_sub(board):
        return best_score_search(board, scorer, tb, max_expansions, time_limit)

    rows = []
    logs_dir = os.path.join(folder, "logs")
    os.makedirs(logs_dir, exist_ok=True)

    for board in boards:
        sub = timed_runs(run_sub, board, runs)
        base = cache["boards"].get(board.board_id)
        if base is None:
            base = time_baselines_for_board(board, b_runs, b_tl, baseline_max_expansions)
            cache["boards"][board.board_id] = base
            os.makedirs(os.path.dirname(set_baselines_path(set_name)), exist_ok=True)
            with open(set_baselines_path(set_name), "w") as f:
                json.dump(cache, f, indent=1)
        row = {
            "board": board.board_id,
            "solved": sub["solved"],
            "status": sub["status"],
            "time_mean": sub["time_mean"],
            "time_var": sub["time_var"],
            "time_std": sub["time_std"],
            "expansions": sub["expansions"],
            "backtracks": sub["backtracks"],
            "tiebreaks": sub["tiebreaks"],
            "tiebreak_fifo": sub.get("tiebreak_fifo", 0),
            "generated": sub.get("generated", 0),
            "dead_ends": sub.get("dead_ends", 0),
            "duplicates": sub.get("duplicates", 0),
        }
        for bn in BASELINES:
            b = base[bn]
            r, lower = ratio_vs(b, sub)
            row[f"{bn}_time_mean"] = b["time_mean"]
            row[f"{bn}_solved"] = b["solved"]
            row[f"speed_vs_{bn}"] = r
            row[f"speed_vs_{bn}_lower_bound"] = lower
        row["_submission"] = {k: v for k, v in sub.items() if k != "solution"}
        row["_baselines"] = base
        rows.append(row)

    subs = rows
    solved_n = sum(1 for r in rows if r["solved"])
    summary = {
        "submission": name,
        "submission_id": submission,
        "tiebreaker": tb_name,
        "set": set_name,
        "runs": runs,
        "boards": len(rows),
        "solved": solved_n,
        "avg_time_mean": statistics.fmean(r["time_mean"] for r in rows) if rows else 0.0,
        "avg_time_var": statistics.fmean(r["time_var"] for r in rows) if rows else 0.0,
        "total_expansions": sum(r["expansions"] for r in rows),
        "total_backtracks": sum(r["backtracks"] for r in rows),
        "total_tiebreaks": sum(r["tiebreaks"] for r in rows),
        "geomean_speed_vs_snake": geomean([r["speed_vs_snake"] for r in rows]),
        "geomean_speed_vs_snake_feedback": geomean([r["speed_vs_snake_feedback"] for r in rows]),
        "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "root": ROOT,
    }
    snake_t = sum(r["snake_time_mean"] for r in rows)
    sub_t = sum(r["time_mean"] for r in rows)
    fb_t = sum(r["snake_feedback_time_mean"] for r in rows)
    summary["total_time_ratio_vs_snake"] = (snake_t / sub_t) if sub_t else None
    summary["total_time_ratio_vs_snake_feedback"] = (fb_t / sub_t) if sub_t else None

    csv_path = os.path.join(folder, "results.csv")
    fieldnames = [
        "board", "solved", "status", "time_mean", "time_var", "time_std",
        "expansions", "backtracks", "tiebreaks", "tiebreak_fifo", "generated",
        "dead_ends", "duplicates",
        "snake_time_mean", "snake_solved", "speed_vs_snake", "speed_vs_snake_lower_bound",
        "snake_feedback_time_mean", "snake_feedback_solved",
        "speed_vs_snake_feedback", "speed_vs_snake_feedback_lower_bound",
    ]
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)

    payload = {"summary": summary, "rows": [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]}
    json_path = os.path.join(logs_dir, f"eval_{set_name}.json")
    with open(json_path, "w") as f:
        json.dump(payload, f, indent=1)

    return {"summary": summary, "rows": rows, "csv": csv_path, "json": json_path,
            "scorer_name": name, "tb_name": tb_name, "folder": folder}


def print_eval_table(result: dict) -> None:
    summary = result["summary"]
    print(f"submission: {summary['submission_id']} ({summary['submission']})  "
          f"tie-breaker: {summary['tiebreaker']}  set: {summary['set']}  runs: {summary['runs']}")
    hdr = (f"{'board':<9}{'ok':>3}{'t_mean ms':>11}{'t_var ms²':>11}{'expand':>9}{'backtr':>8}"
           f"{'ties':>7}{'snake ms':>10}{'x snake':>9}{'fb ms':>9}{'x fb':>8}")
    print(hdr)
    print("-" * len(hdr))

    def fmt(row, bn):
        x = row.get(f"speed_vs_{bn}")
        if x is None:
            return "-"
        return (">" if row.get(f"speed_vs_{bn}_lower_bound") else "") + f"{x:.2f}"

    for r in result["rows"]:
        print(f"{r['board']:<9}{'Y' if r['solved'] else 'N':>3}{r['time_mean']*1e3:>11.2f}"
              f"{r['time_var']*1e6:>11.4f}{r['expansions']:>9}{r['backtracks']:>8}{r['tiebreaks']:>7}"
              f"{r['snake_time_mean']*1e3:>10.2f}{fmt(r, 'snake'):>9}"
              f"{r['snake_feedback_time_mean']*1e3:>9.2f}{fmt(r, 'snake_feedback'):>8}")
    print("-" * len(hdr))
    for k, v in summary.items():
        if k in ("root",):
            continue
        print(f"{k:>40}: {v:.4g}" if isinstance(v, float) else f"{k:>40}: {v}")
    print(f"\nwrote {result['csv']}")
