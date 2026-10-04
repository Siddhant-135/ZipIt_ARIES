"""Levels and the leaderboard.

  python3 cli.py leaderboard                          # every submission -> arena/output/leaderboard.md
  python3 cli.py leaderboard --submissions submission_14,submission_15
  python3 cli.py leaderboard --noise 5 --submissions submission_05   # how stable is the time ratio?

A level is a list of (suite, max_expansions) requirements in config/levels.json.
A board counts as solved only if the search finishes within that many
expansions: deterministic and identical on every machine. The wall clock is
only a safety timeout. Clearing level L needs ``clear_fraction`` of its boards
(default: all), and every lower level.

Ranking: highest level cleared, then the time ratio on that level's boards:
geometric mean over boards of (submission time / baseline time), each the
median of ``repeats`` runs, interleaved with the baseline in the same session.
LOWER IS BETTER (0.50 = twice as fast as the baseline on those boards).

Writes arena/output/leaderboard.md, leaderboard.csv, level_boards.csv
(and noise.md for --noise). Guide: helpful_text/LEVELS.md
"""

from __future__ import annotations

import csv
import gc
import json
import math
import os
import statistics
import time
from concurrent.futures import ProcessPoolExecutor

from zipcomp.paths import ARENA, CONFIG

OUTPUT = os.path.join(ARENA, "output")
LEVELS_CONFIG = os.path.join(CONFIG, "levels.json")


def load_levels(path: str | None = None) -> dict:
    with open(path or LEVELS_CONFIG) as f:
        cfg = json.load(f)
    for lv in cfg["levels"]:
        lv.setdefault("status", "open")
        lv.setdefault("clear_fraction", cfg.get("clear_fraction", 1.0))
    return cfg


def _boards(suite: str, only=None):
    from zipcomp.game import load_suite
    from zipcomp.paths import suite_boards_path
    return [b for b in load_suite(suite_boards_path(suite)) if not only or b.board_id in only]


def level_boards(level: dict) -> list[tuple[str, str, int]]:
    """(suite, board_id, max_expansions) for every board the level requires."""
    out = []
    for req in level["requirements"]:
        for b in _boards(req["suite"], req.get("boards")):
            out.append((req["suite"], b.board_id, int(req["max_expansions"])))
    return out


def requirement_met(req: dict, level: dict, solved_within) -> tuple[int, int, bool]:
    """(boards met, boards, requirement satisfied?) given solved_within(suite, board_id, cap)."""
    boards = _boards(req["suite"], req.get("boards"))
    met = sum(1 for b in boards if solved_within(req["suite"], b.board_id, int(req["max_expansions"])))
    need = req.get("min_solved")
    if need is None:
        need = math.ceil(level["clear_fraction"] * len(boards) - 1e-9)
    return met, len(boards), met >= int(need)


# ---- one search (worker process or inline) ----------------------------------------
_BOARD_CACHE: dict = {}
_SUB_CACHE: dict = {}


def _board(suite: str, board_id: str):
    key = (suite, board_id)
    if key not in _BOARD_CACHE:
        for b in _boards(suite):
            _BOARD_CACHE[(suite, b.board_id)] = b
    return _BOARD_CACHE[key]


def _solve(entrant: str, suite: str, board_id: str, max_expansions: int, timeout: float) -> dict:
    from zipcomp.baselines import BASELINES
    from zipcomp.engine import best_cost_search
    from zipcomp.game import validate_solution
    from zipcomp.loader import load_submission
    board = _board(suite, board_id)
    if entrant in BASELINES:
        st = BASELINES[entrant](board, max_expansions=max_expansions, time_limit=timeout)
        st.setdefault("backtrack_cells", 0)
    else:
        if entrant not in _SUB_CACHE:
            _SUB_CACHE[entrant] = load_submission(entrant)[0]
        st = best_cost_search(board, _SUB_CACHE[entrant], max_expansions, timeout)
    st["solved"] = bool(st.get("solution")) and validate_solution(board, st["solution"])[0]
    return st


def _probe(task):
    entrant, suite, board_id, cap, timeout = task
    st = _solve(entrant, suite, board_id, cap, timeout)
    return {"submission": entrant, "suite": suite, "board": board_id, "cap_run": cap,
            "solved": st["solved"], "status": st["status"], "expansions": st["expansions"],
            "backtracks": st["backtracks"], "backtrack_cells": st.get("backtrack_cells", 0),
            "time_ms": st["elapsed"] * 1e3}


def _timed(entrant, suite, board_id, cap, timeout, disable_gc) -> tuple[float, bool]:
    gc.collect()
    if disable_gc:
        gc.disable()
    try:
        st = _solve(entrant, suite, board_id, cap, timeout)
        return st["elapsed"], st["solved"]
    finally:
        gc.enable()


# ---- clearance ------------------------------------------------------------------------------
def clearance(subs: list[str], cfg: dict, workers: int) -> tuple[dict, dict]:
    """Highest level cleared per submission, plus per-board probe results.

    Each (submission, board) is searched once with the largest cap any level
    puts on that suite; because the search is deterministic, "solved within
    cap C" is then just ``solved and expansions <= C`` for every smaller C.
    """
    timeout = float(cfg.get("safety_timeout_s", 120))
    max_cap: dict[str, int] = {}
    for lv in cfg["levels"]:
        for req in lv["requirements"]:
            max_cap[req["suite"]] = max(max_cap.get(req["suite"], 0), int(req["max_expansions"]))

    probes: dict[tuple, dict] = {}
    alive = list(subs)
    highest = {s: 0 for s in subs}
    progress = {s: {} for s in subs}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for lv in cfg["levels"]:
            boards = level_boards(lv)
            todo = [(s, su, b, max_cap[su], timeout) for s in alive for su, b, _ in boards
                    if (s, su, b) not in probes]
            for r in pool.map(_probe, todo, chunksize=1):
                probes[(r["submission"], r["suite"], r["board"])] = r
            still = []
            for s in alive:
                def within(su, b, cap, s=s):
                    p = probes[(s, su, b)]
                    return p["solved"] and p["expansions"] <= cap
                checks = [requirement_met(req, lv, within) for req in lv["requirements"]]
                progress[s][lv["level"]] = (sum(c[0] for c in checks), sum(c[1] for c in checks))
                if all(c[2] for c in checks):
                    highest[s] = lv["level"]
                    still.append(s)
            print(f"  level {lv['level']} ({lv['status']}): "
                  + ", ".join(f"{s[-2:]} {progress[s][lv['level']][0]}/{len(boards)}" for s in alive), flush=True)
            alive = still
            if not alive:
                break
    return {"highest": highest, "progress": progress}, probes


# ---- timing -----------------------------------------------------------------------------------
def time_ratio(sub: str, boards: list[tuple[str, str, int]], cfg: dict) -> dict:
    """Interleaved, median-of-N timing of ``sub`` vs the baseline on ``boards``.

    The submission runs with the level's cap; a board it doesn't solve within
    the cap costs twice the time it spent (PAR-2), so giving up never pays.
    """
    t = cfg.get("timing", {})
    base, base_cap = t.get("baseline", "snake_feedback"), int(t.get("baseline_max_expansions", 50_000))
    reps, warm = int(t.get("repeats", 3)), int(t.get("warmup", 1))
    nogc, timeout = bool(t.get("disable_gc", True)), float(cfg.get("safety_timeout_s", 120))
    per_board, logs = [], []
    for suite, board_id, cap in boards:
        for _ in range(warm):
            _timed(sub, suite, board_id, cap, timeout, nogc)
            _timed(base, suite, board_id, base_cap, timeout, nogc)
        ts, tb, solved = [], [], True
        for i in range(reps):
            order = [(sub, cap, ts), (base, base_cap, tb)]
            if t.get("interleave", True) and i % 2:
                order.reverse()
            for who, c, sink in order:
                el, ok = _timed(who, suite, board_id, c, timeout, nogc)
                sink.append(el)
                if who == sub:
                    solved = ok
        ms, mb = statistics.median(ts) * (1 if solved else 2), statistics.median(tb)
        per_board.append(ms / mb)
        logs.append({"suite": suite, "board": board_id, "sub_ms": ms * 1e3, "base_ms": mb * 1e3,
                     "ratio": ms / mb})
    return {"ratio": math.exp(statistics.mean(math.log(r) for r in per_board)), "boards": logs}


# ---- leaderboard ------------------------------------------------------------------------------
def run_leaderboard(submissions=None, workers: int | None = None, noise: int = 0, timing: bool = True) -> dict:
    from zipcomp.loader import load_submission, validate_submission
    from zipcomp.paths import list_submissions
    cfg = load_levels()
    subs = []
    for s in submissions or list_submissions():
        problems = validate_submission(s)
        if problems:
            print(f"REJECTED {s}: " + "; ".join(problems))
        else:
            subs.append(s)
    workers = workers or max(1, (os.cpu_count() or 2) - 2)
    levels = {lv["level"]: lv for lv in cfg["levels"]}
    t0 = time.time()

    if noise:
        return _noise(subs, cfg, noise, workers)

    print(f"leaderboard: {len(subs)} submissions, {len(levels)} levels "
          f"({sum(lv['status'] == 'open' for lv in levels.values())} open)")
    clr, probes = clearance(subs, cfg, workers)
    print(f"clearance done ({time.time() - t0:.0f}s)")

    rows = []
    for s in subs:
        lvl = clr["highest"][s]
        open_lvl = max([l for l in levels if l <= lvl and levels[l]["status"] == "open"], default=0)
        name = getattr(load_submission(s)[0], "name", s)
        row = {"submission": s, "name": name, "level": open_lvl, "ratio": None,
               "locked_met": ",".join(str(l) for l in levels if levels[l]["status"] != "open" and l <= lvl)}
        scored = levels.get(open_lvl or 1)
        bl = level_boards(scored)
        exp = [probes[(s, su, b)]["expansions"] for su, b, _ in bl if (s, su, b) in probes]
        bts = [probes[(s, su, b)]["backtracks"] for su, b, _ in bl if (s, su, b) in probes]
        tms = [probes[(s, su, b)]["time_ms"] for su, b, _ in bl if (s, su, b) in probes]
        row.update({
            "scored_level": open_lvl, "expansions": sum(exp), "backtracks": sum(bts),
            "us_per_expansion": round(1e3 * sum(tms) / max(1, sum(exp)), 1),
            "next_level_progress": "", "review": "",
        })
        nxt = clr["progress"][s].get(open_lvl + 1)
        if nxt:
            row["next_level_progress"] = f"{nxt[0]}/{nxt[1]}"
        if row["us_per_expansion"] > float(cfg.get("review_us_per_expansion", 2000)):
            row["review"] = "slow per expansion: check cost() for hidden search"
        rows.append(row)

    if timing:
        for row in rows:
            if row["scored_level"] >= 1:
                print(f"  timing {row['submission']} on level {row['scored_level']} boards ...", flush=True)
                tr = time_ratio(row["submission"], level_boards(levels[row["scored_level"]]), cfg)
                row["ratio"] = round(tr["ratio"], 4)

    def key(r):
        return (-r["level"], r["ratio"] if r["ratio"] is not None else math.inf,
                -sum(clr["progress"][r["submission"]].get(r["level"] + 1, (0, 1))[:1]), r["expansions"])
    rows.sort(key=key)
    for i, r in enumerate(rows, 1):
        r["rank"] = i

    os.makedirs(OUTPUT, exist_ok=True)
    fields = ["rank", "submission", "name", "level", "ratio", "scored_level", "next_level_progress",
              "locked_met", "expansions", "backtracks", "us_per_expansion", "review"]
    with open(os.path.join(OUTPUT, "leaderboard.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows({k: r[k] for k in fields} for r in rows)
    with open(os.path.join(OUTPUT, "level_boards.csv"), "w", newline="") as f:
        pf = ["submission", "suite", "board", "cap_run", "solved", "status", "expansions",
              "backtracks", "backtrack_cells", "time_ms"]
        w = csv.DictWriter(f, fieldnames=pf)
        w.writeheader()
        w.writerows(sorted(probes.values(), key=lambda r: (r["submission"], r["suite"], r["board"])))

    md = ["# Leaderboard", "",
          f"Generated {time.strftime('%Y-%m-%d %H:%M:%S')}. A board counts as solved only within the "
          "level's expansion cap. Ranked by highest level cleared, then **time ratio** on that level's "
          "boards = geometric mean of (submission time / "
          f"{cfg.get('timing', {}).get('baseline', 'snake_feedback')} time), median of "
          f"{cfg.get('timing', {}).get('repeats', 3)} interleaved runs. **Lower ratio is better.** "
          "Expansions / backtracks are totals on the scored level's boards (diagnostics only).", "",
          "| Rank | Submission | Name | Level | Time ratio | Next level | Expansions | Backtracks | us/exp | Review |",
          "| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for r in rows:
        ratio = "-" if r["ratio"] is None else f"{r['ratio']:.3f}"
        md.append(f"| {r['rank']} | {r['submission']} | {r['name']} | {r['level']} | {ratio} | "
                  f"{r['next_level_progress'] or '-'} | {r['expansions']} | {r['backtracks']} | "
                  f"{r['us_per_expansion']} | {r['review']} |")
    md += ["", "## Levels", "",
           "| Level | Status | Name | Requirements (suite: max expansions per board) | Cleared by |",
           "| ---: | --- | --- | --- | --- |"]
    for l, lv in levels.items():
        req = ", ".join(f"{q['suite']}: {q['max_expansions']}" for q in lv["requirements"])
        who = [r["submission"][-2:] for r in rows if clr["highest"][r["submission"]] >= l]
        md.append(f"| {l} | {lv['status']} | {lv.get('name', '')} | {req} | {', '.join(who) or 'nobody'} |")
    md.append("")
    with open(os.path.join(OUTPUT, "leaderboard.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md[6:6 + len(rows) + 2]))
    print(f"\nwrote {os.path.join(OUTPUT, 'leaderboard.md')} ({time.time() - t0:.0f}s)")
    return {"rows": rows, "clearance": clr}


def _noise(subs, cfg, n, workers) -> dict:
    """Repeat the timing phase ``n`` times per submission and report the spread of the ratio."""
    clr, _ = clearance(subs, cfg, workers)
    levels = {lv["level"]: lv for lv in cfg["levels"]}
    md = ["# Time-ratio noise", "",
          f"Each row: the full timing phase repeated {n} times on the submission's scored level "
          f"(repeats={cfg.get('timing', {}).get('repeats', 3)}, interleaved, gc off).", "",
          "| Submission | Level | Ratios | Mean | Std | Max - min | Relative spread |",
          "| --- | ---: | --- | ---: | ---: | ---: | ---: |"]
    out = {}
    for s in subs:
        lvl = max([l for l in levels if l <= clr["highest"][s] and levels[l]["status"] == "open"], default=0)
        if lvl == 0:
            continue
        ratios = []
        for i in range(n):
            ratios.append(time_ratio(s, level_boards(levels[lvl]), cfg)["ratio"])
            print(f"  {s} run {i + 1}/{n}: ratio {ratios[-1]:.4f}", flush=True)
        mean, sd = statistics.mean(ratios), statistics.pstdev(ratios)
        out[s] = ratios
        md.append(f"| {s} | {lvl} | {' '.join(f'{r:.4f}' for r in ratios)} | {mean:.4f} | {sd:.4f} | "
                  f"{max(ratios) - min(ratios):.4f} | {(max(ratios) - min(ratios)) / mean:.1%} |")
    os.makedirs(OUTPUT, exist_ok=True)
    with open(os.path.join(OUTPUT, "noise.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    return out
