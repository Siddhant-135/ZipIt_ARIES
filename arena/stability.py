"""Is the difficulty right, and do better heuristics win reliably?

  python3 cli.py arena --stability                  # committed boards + 40 extra per suite
  python3 cli.py arena --stability --extra 20 --workers 6

For every suite it evaluates the committed boards plus ``--extra`` freshly
generated boards (same N, K and walls, new seeds; generated in memory and
never written to testcases/). Every submission and both baselines run on
every board, in parallel worker processes, so expansions/backtracks are exact
but times are only indicative (use ``cli.py arena`` for clean timings).

Writes arena/output/stability.md and arena/output/stability.csv.
Guide: helpful_text/EVALUATION.md
"""

from __future__ import annotations

import csv
import math
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor

from zipcomp.paths import ARENA

OUTPUT = os.path.join(ARENA, "output")
BASELINE_NAMES = ("snake", "snake_feedback")
GROUP = 10          # boards per seed group (= size of a committed suite)


# ---- work items (run in worker processes) -------------------------------------
def _board(spec: dict, idx: int):
    """idx < 0: committed board -idx; idx >= 1: extra board from a fresh seed."""
    from zipcomp.game import Board, load_suite
    from zipcomp.generator import generate_board
    from zipcomp.paths import suite_boards_path
    if idx < 0:
        return next(b for b in load_suite(suite_boards_path(spec["name"])) if b.board_id == f"board_{-idx:02d}")
    seed = int(spec["seed"]) + 100_000 + idx * 1009
    lo, hi = spec.get("walls", [0, 0])
    board, _ = generate_board(seed=seed, width=spec["n"], height=spec["n"], num_checkpoints=spec["k"],
                              num_walls=random.Random(seed).randint(lo, hi), board_id=f"extra_{idx:03d}")
    assert isinstance(board, Board)
    return board


def _run(task):
    spec, idx, entrant, max_expansions, time_limit = task
    from zipcomp.baselines import BASELINES
    from zipcomp.engine import best_cost_search
    from zipcomp.game import validate_solution
    from zipcomp.loader import load_submission
    board = _board(spec, idx)
    if entrant in BASELINES:
        st = BASELINES[entrant](board, max_expansions=max_expansions, time_limit=time_limit)
        st.setdefault("backtrack_cells", None)
    else:
        cost_fn, _ = load_submission(entrant)
        st = best_cost_search(board, cost_fn, max_expansions, time_limit)
    ok = bool(st.get("solution")) and validate_solution(board, st["solution"])[0]
    return {"suite": spec["name"], "board": board.board_id, "group": 0 if idx < 0 else 1 + (idx - 1) // GROUP,
            "entrant": entrant, "solved": ok, "status": st["status"], "expansions": st["expansions"],
            "backtracks": st["backtracks"], "backtrack_cells": st.get("backtrack_cells"),
            "time_ms": st["elapsed"] * 1e3}


# ---- statistics ---------------------------------------------------------------------
def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(math.ceil(q * len(xs))) - 1)] if xs else None


def _binom_two_sided(k: int, n: int) -> float:
    """Exact two-sided sign-test p-value for k wins out of n decided boards."""
    if n == 0:
        return 1.0
    k = max(k, n - k)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _boards_needed(win_rate: float, decided_frac: float, power: float = 0.8, alpha: float = 0.05,
                   max_n: int = 400) -> int | None:
    """Boards needed so a sign test detects ``win_rate`` with the given power (None if > max_n)."""
    if win_rate <= 0.5 or decided_frac <= 0:
        return None
    for n in range(5, max_n + 1):
        null = [math.comb(n, i) / 2 ** n for i in range(n + 1)]
        tail, crit = 0.0, None
        for c in range(n, n // 2, -1):
            tail += null[c]
            if 2 * tail >= alpha:
                break
            crit = c
        if crit is None:
            continue
        p = sum(math.comb(n, i) * win_rate ** i * (1 - win_rate) ** (n - i) for i in range(crit, n + 1))
        if p >= power:
            return math.ceil(n / decided_frac)
    return None


def _key(r: dict, metric: str):
    """Smaller is better: unsolved always loses; two unsolved boards tie."""
    if not r["solved"]:
        return (1, 0)
    return (0, r[metric])


def compare(a_rows: dict, b_rows: dict, metric: str) -> dict:
    """B (more complex) vs A (simpler) on shared boards."""
    win = loss = tie = 0
    for board, a in a_rows.items():
        b = b_rows[board]
        ka, kb = _key(a, metric), _key(b, metric)
        if kb < ka:
            win += 1
        elif kb > ka:
            loss += 1
        else:
            tie += 1
    decided = win + loss
    return {"win": win, "loss": loss, "tie": tie, "n": win + loss + tie,
            "win_rate": win / decided if decided else None,
            "p": _binom_two_sided(win, decided)}


# ---- report ---------------------------------------------------------------------------------
def run_stability(extra: int = 40, workers: int | None = None, max_expansions: int = 200_000,
                  time_limit: float = 10.0, suites=None, submissions=None) -> dict:
    from zipcomp.factory import suite_specs
    from zipcomp.loader import validate_submission
    from zipcomp.paths import list_submissions

    specs = [s for s in suite_specs() if not suites or s["name"] in suites]
    subs = [s for s in (submissions or list_submissions()) if not validate_submission(s)]
    entrants = subs + list(BASELINE_NAMES)
    tasks = [(spec, idx, e, max_expansions, time_limit)
             for spec in specs for idx in [-i for i in range(1, GROUP + 1)] + list(range(1, extra + 1))
             for e in entrants]
    workers = workers or max(1, (os.cpu_count() or 2) - 2)
    print(f"stability: {len(specs)} suites x {GROUP + extra} boards x {len(entrants)} entrants "
          f"= {len(tasks)} runs on {workers} workers (max {max_expansions} expansions, {time_limit}s)")
    t0 = time.time()
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, r in enumerate(pool.map(_run, tasks, chunksize=4), 1):
            rows.append(r)
            if i % 200 == 0:
                print(f"  {i}/{len(tasks)}  ({time.time() - t0:.0f}s)", flush=True)

    os.makedirs(OUTPUT, exist_ok=True)
    with open(os.path.join(OUTPUT, "stability.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"runs done in {time.time() - t0:.0f}s")
    return report(rows, [s["name"] for s in specs], subs, extra, max_expansions, time_limit)


def report_from_csv(path: str | None = None) -> dict:
    """Rebuild stability.md from a saved stability.csv without re-running anything."""
    path = path or os.path.join(OUTPUT, "stability.csv")
    with open(path) as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["solved"] = r["solved"] == "True"
        r["group"] = int(r["group"])
        for k in ("expansions", "backtracks"):
            r[k] = int(r[k])
        r["backtrack_cells"] = int(r["backtrack_cells"]) if r["backtrack_cells"] not in ("", "None") else None
        r["time_ms"] = float(r["time_ms"])
    suites = list(dict.fromkeys(r["suite"] for r in rows))
    entrants = list(dict.fromkeys(r["entrant"] for r in rows))
    subs = [e for e in entrants if e not in BASELINE_NAMES]
    boards = {r["board"] for r in rows if r["suite"] == suites[0]}
    extra = len(boards) - GROUP
    capped = max(r["expansions"] for r in rows if r["entrant"] in subs)
    return report(rows, suites, subs, extra, capped, None)


def report(rows, suite_names, subs, extra, max_expansions, time_limit) -> dict:
    t0 = time.time()
    entrants = subs + list(BASELINE_NAMES)
    specs = [{"name": s} for s in suite_names]
    idx = {}
    for r in rows:
        idx.setdefault((r["suite"], r["entrant"]), {})[r["board"]] = r

    md = ["# Stability and difficulty report", "",
          f"Generated {time.strftime('%Y-%m-%d %H:%M:%S')}. Each suite: {GROUP} committed boards + {extra} extra "
          f"boards (new seeds, same N/K/walls). Budget {max_expansions} expansions"
          f"{f' / {time_limit}s' if time_limit else ''} per run. "
          "Runs were parallel, so times are indicative only; expansions and backtracks are exact.", ""]

    # 1. difficulty
    md += ["## 1. Difficulty per suite", "",
           "| Suite | Entrant | Solved | Expansions med / p90 / max | Backtracks med / p90 | Time ms med / p90 |",
           "| --- | --- | ---: | ---: | ---: | ---: |"]
    for spec in specs:
        for e in entrants:
            rs = list(idx[(spec["name"], e)].values())
            ex = [r["expansions"] for r in rs]
            bt = [r["backtracks"] for r in rs]
            tm = [r["time_ms"] for r in rs]
            md.append(f"| {spec['name']} | {e} | {sum(r['solved'] for r in rs)}/{len(rs)} | "
                      f"{statistics.median(ex):.0f} / {_pct(ex, .9)} / {max(ex)} | "
                      f"{statistics.median(bt):.0f} / {_pct(bt, .9)} | "
                      f"{statistics.median(tm):.1f} / {_pct(tm, .9):.1f} |")
    md.append("")

    # 2. pairwise dominance on the ladder
    pairs = list(zip(subs, subs[1:]))
    md += ["## 2. Ladder: does each rung beat the one below, board by board?", "",
           "Win = the more complex submission solved and the simpler didn't, or both solved and it needed less. "
           "Both unsolved = tie. `p` = exact two-sided sign test on decided boards. "
           "`need` = boards for 80% power at that win rate.", ""]
    overall = {}
    for metric in ("expansions", "backtracks", "time_ms"):
        md += [f"### Metric: {metric}", "",
               "| Pair (new vs old) | Suite | W / L / T | Win rate | p | need |",
               "| --- | --- | ---: | ---: | ---: | ---: |"]
        for a, b in pairs:
            tot = {"win": 0, "loss": 0, "tie": 0}
            for spec in specs:
                c = compare(idx[(spec["name"], a)], idx[(spec["name"], b)], metric)
                for k in tot:
                    tot[k] += c[k]
                wr = "-" if c["win_rate"] is None else f"{c['win_rate']:.0%}"
                need = _boards_needed(c["win_rate"] or 0, (c["win"] + c["loss"]) / c["n"])
                need_s = need or (">400" if (c["win_rate"] or 0) > 0.5 else "never")
                md.append(f"| {b} vs {a} | {spec['name']} | {c['win']} / {c['loss']} / {c['tie']} | {wr} | "
                          f"{c['p']:.2g} | {need_s} |")
            dec = tot["win"] + tot["loss"]
            wr = tot["win"] / dec if dec else None
            overall[(a, b, metric)] = dict(tot, win_rate=wr, p=_binom_two_sided(tot["win"], dec))
            md.append(f"| **{b} vs {a}** | **all** | **{tot['win']} / {tot['loss']} / {tot['tie']}** | "
                      f"**{'-' if wr is None else f'{wr:.0%}'}** | **{_binom_two_sided(tot['win'], dec):.2g}** | |")
        md.append("")

    # 3. seed stability: per group of 10 boards, who wins the suite total?
    md += ["## 3. Seed stability: who wins each 10-board group?", "",
           "Each group of 10 boards is scored like a suite: boards solved first, then total expansions. "
           "Group 0 is the committed suite, groups 1+ are extra boards. `+` newer rung wins, `-` older rung "
           "wins, `=` tie (in practice: both solved nothing).", "",
           "| Pair | Suite | Groups (0 = committed) | Newer rung wins / ties / losses |",
           "| --- | --- | --- | ---: |"]
    for a, b in pairs:
        for spec in specs:
            groups = sorted({r["group"] for r in idx[(spec["name"], a)].values()})
            marks = []
            for g in groups:
                def score(e):
                    rs = [r for r in idx[(spec["name"], e)].values() if r["group"] == g]
                    return (-sum(r["solved"] for r in rs), sum(r["expansions"] for r in rs if r["solved"]))
                sa, sb = score(a), score(b)
                marks.append("+" if sb < sa else "-" if sb > sa else "=")
            md.append(f"| {b} vs {a} | {spec['name']} | `{' '.join(marks)}` | "
                      f"{marks.count('+')} / {marks.count('=')} / {marks.count('-')} |")
    md.append("")

    md += ["## 3b. Committed boards only (what the arena actually sees)", "",
           "| Pair | Metric | W / L / T | Win rate | p |", "| --- | --- | ---: | ---: | ---: |"]
    for a, b in pairs:
        for metric in ("expansions", "time_ms"):
            tot = {"win": 0, "loss": 0, "tie": 0}
            for spec in specs:
                ra = {k: v for k, v in idx[(spec["name"], a)].items() if v["group"] == 0}
                rb = {k: v for k, v in idx[(spec["name"], b)].items() if v["group"] == 0}
                c = compare(ra, rb, metric)
                for k in tot:
                    tot[k] += c[k]
            dec = tot["win"] + tot["loss"]
            wr = f"{tot['win'] / dec:.0%}" if dec else "-"
            md.append(f"| {b} vs {a} | {metric} | {tot['win']} / {tot['loss']} / {tot['tie']} | {wr} | "
                      f"{_binom_two_sided(tot['win'], dec):.2g} |")
    md.append("")

    # 4. time vs expansions
    md += ["## 4. Does the time winner match the expansion winner?", "",
           "| Pair | Boards where both metrics pick the same winner |", "| --- | ---: |"]
    for a, b in pairs:
        same = n = 0
        for spec in specs:
            for board, ra in idx[(spec["name"], a)].items():
                rb = idx[(spec["name"], b)][board]
                ke = (_key(rb, "expansions") > _key(ra, "expansions")) - (_key(rb, "expansions") < _key(ra, "expansions"))
                kt = (_key(rb, "time_ms") > _key(ra, "time_ms")) - (_key(rb, "time_ms") < _key(ra, "time_ms"))
                if ke != 0:
                    n += 1
                    same += ke == kt
        md.append(f"| {b} vs {a} | {same}/{n} ({same / n:.0%}) |" if n else f"| {b} vs {a} | - |")
    md.append("")

    path = os.path.join(OUTPUT, "stability.md")
    with open(path, "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md[: 4]))
    for (a, b, m), o in overall.items():
        wr = "-" if o["win_rate"] is None else f"{o['win_rate']:.0%}"
        print(f"  {b} vs {a} [{m}]: W/L/T {o['win']}/{o['loss']}/{o['tie']}  win rate {wr}  p={o['p']:.2g}")
    print(f"\nwrote {path}  (report {time.time() - t0:.1f}s)")
    return {"rows": rows, "overall": overall}
