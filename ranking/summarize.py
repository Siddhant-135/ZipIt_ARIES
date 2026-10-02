"""Aggregate per-submission results.csv into ranking/SUMMARY.md + submissions_summary.json."""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from zipcomp.paths import RANKING, SUBMISSIONS, list_submissions, submission_dir  # noqa: E402
from zipcomp.stats import geomean  # noqa: E402


def _load_scorer_name(sub_id: str) -> str:
    path = os.path.join(submission_dir(sub_id), "search.py")
    if not os.path.isfile(path):
        return sub_id
    try:
        ns: dict = {}
        exec(compile(open(path).read(), path, "exec"), ns)
        cls = ns.get("Score")
        return getattr(cls, "name", sub_id) if cls else sub_id
    except Exception:
        return sub_id


def _read_results_csv(folder: str) -> tuple[list[dict], str | None]:
    path = os.path.join(folder, "results.csv")
    if not os.path.isfile(path):
        return [], None
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in list(r.keys()):
            if k in ("solved", "snake_solved", "snake_feedback_solved",
                     "speed_vs_snake_lower_bound", "speed_vs_snake_feedback_lower_bound"):
                r[k] = r[k] in ("True", "true", "1", True)
            elif k not in ("board", "status"):
                try:
                    r[k] = float(r[k]) if r[k] not in ("", None) else None
                except ValueError:
                    pass
    set_name = None
    eval_json = None
    logs = os.path.join(folder, "logs")
    if os.path.isdir(logs):
        for fn in sorted(os.listdir(logs)):
            if fn.startswith("eval_") and fn.endswith(".json"):
                eval_json = os.path.join(logs, fn)
                set_name = fn[5:-5]
                break
    if eval_json and os.path.isfile(eval_json):
        with open(eval_json) as f:
            data = json.load(f)
        set_name = data.get("summary", {}).get("set", set_name)
    return rows, set_name


def _aggregate(sub_id: str, rows: list[dict], set_name: str | None) -> dict:
    if not rows:
        return {
            "submission_id": sub_id,
            "scorer_name": _load_scorer_name(sub_id),
            "set": set_name,
            "evaluated": False,
            "boards": 0,
            "solved": 0,
        }
    solved = sum(1 for r in rows if r.get("solved"))
    times = [r["time_mean"] for r in rows if r.get("time_mean") is not None]
    exps = [r["expansions"] for r in rows if r.get("expansions") is not None]
    bts = [r["backtracks"] for r in rows if r.get("backtracks") is not None]
    ties = [r["tiebreaks"] for r in rows if r.get("tiebreaks") is not None]
    return {
        "submission_id": sub_id,
        "scorer_name": _load_scorer_name(sub_id),
        "set": set_name,
        "evaluated": True,
        "boards": len(rows),
        "solved": solved,
        "solve_rate": solved / len(rows) if rows else 0.0,
        "avg_time_mean_s": statistics.fmean(times) if times else None,
        "total_expansions": int(sum(exps)) if exps else None,
        "total_backtracks": int(sum(bts)) if bts else None,
        "total_tiebreaks": int(sum(ties)) if ties else None,
        "avg_backtracks": statistics.fmean(bts) if bts else None,
        "geomean_speed_vs_snake": geomean([r.get("speed_vs_snake") for r in rows]),
        "geomean_speed_vs_snake_feedback": geomean([r.get("speed_vs_snake_feedback") for r in rows]),
        "results_csv": os.path.join(submission_dir(sub_id), "results.csv"),
    }


def sort_key(row: dict) -> tuple:
    if not row.get("evaluated"):
        return (0, 0, 0, 1e18)
    solved = row.get("solved", 0)
    bt = row.get("total_backtracks")
    t = row.get("avg_time_mean_s")
    # Higher solved first; among ties, fewer backtracks; then faster time.
    return (1, solved, -(bt if bt is not None else 0), -(t if t is not None else 1e18))


def build_summary(set_filter: str | None = None) -> dict:
    entries = []
    for sub_id in list_submissions():
        folder = submission_dir(sub_id)
        rows, set_name = _read_results_csv(folder)
        if set_filter and set_name and set_name != set_filter:
            continue
        if set_filter and not rows:
            eval_path = os.path.join(folder, "logs", f"eval_{set_filter}.json")
            if not os.path.isfile(eval_path):
                rows, set_name = [], None
            else:
                with open(eval_path) as f:
                    data = json.load(f)
                rows = data.get("rows", [])
                set_name = set_filter
        agg = _aggregate(sub_id, rows, set_name)
        entries.append(agg)
    entries.sort(key=sort_key, reverse=True)
    for i, e in enumerate(entries, 1):
        e["rank"] = i
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "set_filter": set_filter,
        "submissions": entries,
    }


def write_summary(payload: dict) -> tuple[str, str]:
    out_dir = os.path.join(RANKING, "output")
    os.makedirs(out_dir, exist_ok=True)
    json_path = os.path.join(out_dir, "submissions_summary.json")
    md_path = os.path.join(out_dir, "SUMMARY.md")
    with open(json_path, "w") as f:
        json.dump(payload, f, indent=2)

    lines = [
        "# Submissions summary",
        "",
        f"Generated: {payload['generated_at']}",
        f"Set filter: {payload.get('set_filter') or 'any (from each submission results.csv)'}",
        "",
        "Ranked by: evaluated first, then **more boards solved**, then **fewer total backtracks**, "
        "then lower average time (provisional; event ranking uses `cli.py rank`).",
        "",
        "| Rank | ID | Scorer | Set | Solved | Avg time (ms) | Expansions | Backtracks | Tie-breaks | × snake | × fb |",
        "| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for e in payload["submissions"]:
        if not e.get("evaluated"):
            lines.append(
                f"| {e['rank']} | {e['submission_id']} | {e['scorer_name']} | — | — | — | — | — | — | — | — |"
            )
            continue
        t_ms = f"{e['avg_time_mean_s'] * 1e3:.2f}" if e.get("avg_time_mean_s") else "—"
        gs = e.get("geomean_speed_vs_snake")
        gf = e.get("geomean_speed_vs_snake_feedback")
        gs_s = f"{gs:.2f}" if gs is not None else "—"
        gf_s = f"{gf:.2f}" if gf is not None else "—"
        lines.append(
            f"| {e['rank']} | {e['submission_id']} | {e['scorer_name']} | {e.get('set') or '—'} | "
            f"{e['solved']}/{e['boards']} | {t_ms} | {e.get('total_expansions', '—')} | "
            f"{e.get('total_backtracks', '—')} | {e.get('total_tiebreaks', '—')} | {gs_s} | {gf_s} |"
        )
    lines.extend(["", "Per-board detail lives in `submissions/submission_NN/results.csv` and "
                  "`submissions/submission_NN/logs/`."])
    with open(md_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return json_path, md_path


def main():
    ap = argparse.ArgumentParser(description="Summarize all submission folders")
    ap.add_argument("--set", dest="set_name", help="only include results for this set (eval_*.json / matching csv)")
    args = ap.parse_args()
    payload = build_summary(args.set_name)
    json_path, md_path = write_summary(payload)
    print(f"wrote {md_path}")
    print(f"wrote {json_path}")
    for e in payload["submissions"]:
        flag = "evaluated" if e.get("evaluated") else "NOT EVALUATED"
        print(f"  #{e['rank']} {e['submission_id']}: {flag}")


if __name__ == "__main__":
    main()
