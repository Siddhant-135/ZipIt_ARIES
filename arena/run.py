"""Local arena: every submission against every suite, one CSV, a ranking per suite
and a weighted overall ranking.

  python3 cli.py arena
  python3 cli.py arena --suites suite_6_8 --submissions submission_01,submission_02

Writes arena/output/results.csv (one row per suite x board x submission),
arena/output/rankings.md and arena/output/rankings.json. Guide: helpful_text/ARENA.md
"""

from __future__ import annotations

import csv
import json
import os
import statistics
import time

from zipcomp.engine import best_cost_search
from zipcomp.factory import suite_weights
from zipcomp.game import load_suite, validate_solution
from zipcomp.loader import load_submission, validate_submission
from zipcomp.paths import ARENA, list_submissions, list_suites, submission_dir, suite_baselines_path, suite_boards_path
from zipcomp.record import write_path_replay

OUTPUT = os.path.join(ARENA, "output")

FIELDS = [
    "suite", "n", "k", "board", "submission", "name", "solved", "status", "time_ms",
    "expansions", "backtracks", "backtrack_cells", "generated", "dead_ends", "tiebreaks",
    "snake_ms", "snake_solved", "snake_feedback_ms", "snake_feedback_solved",
]


def _penalised_ms(row: dict, time_limit: float) -> float:
    """Unsolved boards count as twice the time limit (PAR-2), so giving up early never pays."""
    return row["time_ms"] if row["solved"] else 2 * time_limit * 1e3


def _run_board(cost_fn, board, runs: int, time_limit: float, max_expansions: int) -> dict:
    times, first = [], None
    for _ in range(runs):
        st = best_cost_search(board, cost_fn, max_expansions, time_limit)
        times.append(st["elapsed"])
        if first is None:
            first = st
            if st["status"] != "solved":
                break                      # unsolved scores PAR-2 regardless of time
        elif "time_limit" not in (st["status"], first["status"]) and st["expansions"] != first["expansions"]:
            raise RuntimeError(f"{board.board_id}: non-deterministic search (expansions differ between runs)")
    first["elapsed"] = statistics.median(times)
    return first


def _suite_table(rows: list[dict], time_limit: float) -> list[dict]:
    by_sub: dict[str, list[dict]] = {}
    for r in rows:
        by_sub.setdefault(r["submission"], []).append(r)
    table = []
    for sub, rs in by_sub.items():
        table.append({
            "submission": sub,
            "name": rs[0]["name"],
            "solved": sum(r["solved"] for r in rs),
            "boards": len(rs),
            "par2_ms": sum(_penalised_ms(r, time_limit) for r in rs),
            "expansions": sum(r["expansions"] for r in rs),
            "backtracks": sum(r["backtracks"] for r in rs),
            "backtrack_cells": sum(r["backtrack_cells"] for r in rs),
        })
    table.sort(key=lambda t: (-t["solved"], t["par2_ms"]))
    for i, t in enumerate(table, 1):
        t["rank"] = i
    return table


def _fmt_table(title: str, table: list[dict]) -> list[str]:
    lines = [f"### {title}", "",
             "| Rank | Submission | Name | Solved | Time (PAR-2, s) | Expansions | Backtracks | Cells undone |",
             "| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for t in table:
        lines.append(f"| {t['rank']} | {t['submission']} | {t['name']} | {t['solved']}/{t['boards']} | "
                     f"{t['par2_ms'] / 1e3:.2f} | {t['expansions']} | {t['backtracks']} | {t['backtrack_cells']} |")
    return lines + [""]


def _arena_task(task):
    sub, suite, board_id, runs, time_limit, max_expansions = task
    board = next(b for b in load_suite(suite_boards_path(suite)) if b.board_id == board_id)
    cost_fn, _ = load_submission(sub)
    return (sub, suite, board_id), _run_board(cost_fn, board, runs, time_limit, max_expansions)


def run_arena(submissions=None, suites=None, boards=None, runs: int = 1,
              time_limit: float = 120.0, max_expansions: int = 200_000, replays: bool = True,
              workers: int = 1) -> dict:
    weights = suite_weights()
    suites = suites or list_suites()
    subs = []
    for s in submissions or list_submissions():
        problems = validate_submission(s)
        if problems:
            print(f"REJECTED {s}: " + "; ".join(problems))
        else:
            subs.append(s)
    if not subs or not suites:
        raise SystemExit("nothing to run (no accepted submissions or no suites; try `cli.py generate`)")

    full_run = replays and not boards and suites == list_suites()
    loaded = {}
    for s in subs:
        cost_fn, _ = load_submission(s)
        loaded[s] = cost_fn
        if full_run:
            logs = os.path.join(submission_dir(s), "logs")
            for fn in os.listdir(logs) if os.path.isdir(logs) else []:
                if fn.endswith("__path.jsonl"):
                    os.remove(os.path.join(logs, fn))

    print(f"arena: {len(subs)} submissions x {len(suites)} suites, runs={runs}, "
          f"safety timeout={time_limit}s, max_expansions={max_expansions}, workers={workers}\n")
    done = {}
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor
        tasks = [(s, suite, b.board_id, runs, time_limit, max_expansions) for suite in suites
                 for b in load_suite(suite_boards_path(suite)) if not boards or b.board_id in boards
                 for s in subs]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for key, st in pool.map(_arena_task, tasks, chunksize=1):
                done[key] = st
    all_rows, per_suite = [], {}
    for suite in suites:
        board_list = load_suite(suite_boards_path(suite))
        if boards:
            board_list = [b for b in board_list if b.board_id in boards]
        with open(suite_baselines_path(suite)) as f:
            base = json.load(f).get("boards", {})
        n, k = board_list[0].width, board_list[0].num_checkpoints
        rows = []
        for s in subs:
            cost_fn = loaded[s]
            name = getattr(cost_fn, "name", s)
            for board in board_list:
                st = done.get((s, suite, board.board_id)) or _run_board(cost_fn, board, runs, time_limit,
                                                                         max_expansions)
                ok = bool(st["solution"]) and validate_solution(board, st["solution"])[0]
                b = base.get(board.board_id, {})
                rows.append({
                    "suite": suite, "n": n, "k": k, "board": board.board_id, "submission": s, "name": name,
                    "solved": ok, "status": st["status"], "time_ms": round(st["elapsed"] * 1e3, 3),
                    "expansions": st["expansions"], "backtracks": st["backtracks"],
                    "backtrack_cells": st["backtrack_cells"], "generated": st["generated"],
                    "dead_ends": st["dead_ends"], "tiebreaks": st["tiebreaks"],
                    "snake_ms": round(b.get("snake", {}).get("time", 0) * 1e3, 3),
                    "snake_solved": b.get("snake", {}).get("solved"),
                    "snake_feedback_ms": round(b.get("snake_feedback", {}).get("time", 0) * 1e3, 3),
                    "snake_feedback_solved": b.get("snake_feedback", {}).get("solved"),
                })
                if replays:
                    write_path_replay(s, name, suite, board, st)
        table = _suite_table(rows, time_limit)
        per_suite[suite] = table
        all_rows += rows
        print("\n".join(_fmt_table(f"{suite}  (N={n}, K={k}, weight {weights.get(suite, 1.0)})", table)))

    overall = []
    for s in subs:
        pts = wtime = max_pts = 0.0
        solved = total = 0
        for suite, table in per_suite.items():
            t = next(x for x in table if x["submission"] == s)
            w = weights.get(suite, 1.0)
            pts += w * t["solved"]
            max_pts += w * t["boards"]
            wtime += w * t["par2_ms"]
            solved += t["solved"]
            total += t["boards"]
        overall.append({"submission": s, "name": getattr(loaded[s], "name", s), "points": pts,
                        "max_points": max_pts, "solved": solved, "boards": total, "weighted_par2_s": wtime / 1e3})
    overall.sort(key=lambda o: (-o["points"], o["weighted_par2_s"]))
    for i, o in enumerate(overall, 1):
        o["rank"] = i

    os.makedirs(OUTPUT, exist_ok=True)
    csv_path = os.path.join(OUTPUT, "results.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(all_rows)

    md = ["# Arena rankings", "",
          f"Generated {time.strftime('%Y-%m-%d %H:%M:%S')}, runs={runs}, time limit {time_limit}s, "
          f"max {max_expansions} expansions. Per-board numbers: `arena/output/results.csv`.", "",
          "Per suite: more boards solved first, then lower total time where an unsolved board counts as "
          "2 x time limit (PAR-2). Overall: points = sum of suite weight x boards solved, ties broken by "
          "weighted PAR-2 time.", "", "## Overall (weighted)", "",
          "| Rank | Submission | Name | Points | Solved | Weighted time (s) |",
          "| ---: | --- | --- | ---: | ---: | ---: |"]
    for o in overall:
        md.append(f"| {o['rank']} | {o['submission']} | {o['name']} | {o['points']:.1f} / {o['max_points']:.1f} | "
                  f"{o['solved']}/{o['boards']} | {o['weighted_par2_s']:.2f} |")
    md += ["", "## Per suite", ""]
    for suite, table in per_suite.items():
        md += _fmt_table(f"{suite} (weight {weights.get(suite, 1.0)})", table)
    md_path = os.path.join(OUTPUT, "rankings.md")
    with open(md_path, "w") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(OUTPUT, "rankings.json"), "w") as f:
        json.dump({"overall": overall, "per_suite": per_suite, "weights": weights,
                   "runs": runs, "time_limit": time_limit, "max_expansions": max_expansions}, f, indent=1)

    print("## Overall (weighted)")
    for o in overall:
        print(f"  #{o['rank']} {o['submission']:<15} {o['name']:<28} points {o['points']:.1f}/{o['max_points']:.1f}  "
              f"solved {o['solved']}/{o['boards']}  weighted time {o['weighted_par2_s']:.2f}s")
    print(f"\nwrote {csv_path}\nwrote {md_path}")
    return {"rows": all_rows, "per_suite": per_suite, "overall": overall}
