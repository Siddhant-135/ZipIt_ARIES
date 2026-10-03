"""All-day Mac mini calibration. Writes CSVs only — never invents Bref.

  caffeinate -i -d python3 ranking/pre_event/calibrate.py --set suite_8_8 --hours 8
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ranking import ensure_dir, pre_config  # noqa: E402
from zipcomp.isolate import drop_page_cache, run_isolated, touch_boards  # noqa: E402
from zipcomp.paths import RANKING  # noqa: E402
from zipcomp.stats import cv, median, relative_discrepancy  # noqa: E402


def _csv_write(path, fieldnames, row, header_needed: bool):
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if header_needed:
            w.writeheader()
        w.writerow(row)


def idle_sample() -> float:
    t0 = time.perf_counter()
    time.sleep(0)
    _ = sum(range(1000))
    return time.perf_counter() - t0


def suggest_from_measurements(baseline_times: list[float],
                              discrepancies: list[float]) -> dict:
    """Derive protocol suggestions from THIS run only. Empty if not enough data."""
    out = {
        "computed_from_this_run": True,
        "n_baseline_samples": len(baseline_times),
        "bref_seconds": None,
        "stability_threshold": None,
        "cv": None,
        "p95_discrepancy": None,
        "note": "Review before pasting into ranking/during_event/config.json",
    }
    if len(baseline_times) >= 8:
        out["bref_seconds"] = median(baseline_times)
        out["cv"] = cv(baseline_times)
    if len(discrepancies) >= 8:
        xs = sorted(discrepancies)
        out["p95_discrepancy"] = xs[int(0.95 * (len(xs) - 1))]
        # Suggested threshold: a bit above observed p95, not a made-up constant.
        out["stability_threshold"] = out["p95_discrepancy"] * 1.25 if out["p95_discrepancy"] is not None else None
    if out["bref_seconds"] is None:
        out["note"] = "Not enough samples yet; keep running. Do not invent numbers."
    return out


def main():
    ap = argparse.ArgumentParser(description="Pre-event all-day calibration")
    ap.add_argument("--set", dest="set_name", default="suite_8_8")
    ap.add_argument("--hours", type=float, default=None)
    ap.add_argument("--minutes", type=float, default=None)
    ap.add_argument("--cycle-sleep", type=float, default=None)
    ap.add_argument("--purge", action="store_true", help="attempt sudo-less purge each cycle (usually fails)")
    args = ap.parse_args()
    cfg = pre_config()
    hours = args.hours if args.hours is not None else float(cfg.get("hours", 8))
    if args.minutes is not None:
        hours = args.minutes / 60.0
    sleep_s = args.cycle_sleep if args.cycle_sleep is not None else float(cfg.get("cycle_sleep_seconds", 30))
    probes = cfg.get("probe_boards") or ["board_01"]
    kind = cfg.get("probe_kind", "snake_feedback")
    n_idle = int(cfg.get("idle_samples_per_cycle", 20))
    n_base = int(cfg.get("baseline_repeats_per_cycle", 5))
    warm_tl = float(cfg.get("warmup_seconds", 2.0))
    do_purge = args.purge or bool(cfg.get("drop_page_cache", False))

    out_dir = ensure_dir(os.path.join(RANKING, "pre_event", "output"))
    idle_p = os.path.join(out_dir, "idle_noise.csv")
    base_p = os.path.join(out_dir, "baseline_repeats.csv")
    therm_p = os.path.join(out_dir, "thermal_drift.csv")
    cache_p = os.path.join(out_dir, "cache_cold_warm.csv")
    cycles_p = os.path.join(out_dir, "cycles.jsonl")
    for p in (idle_p, base_p, therm_p, cache_p):
        if os.path.exists(p):
            # append; do not wipe a long run
            pass

    deadline = time.time() + hours * 3600
    cycle = 0
    all_base = []
    all_disc = []
    print(f"calibration start  set={args.set_name}  hours={hours}  out={out_dir}")
    print("Leave the Mac mini idle besides this process. Ctrl-C keeps the CSVs.")

    idle_fields = ["ts", "cycle", "i", "seconds"]
    base_fields = ["ts", "cycle", "i", "board", "kind", "elapsed", "status", "expansions"]
    therm_fields = ["ts", "cycle", "probe_sum", "cv_cycle"]
    cache_fields = ["ts", "cycle", "board", "run_index", "elapsed", "purged"]

    try:
        while time.time() < deadline:
            ts = time.strftime("%Y-%m-%dT%H:%M:%S")
            purged = None
            if do_purge:
                purged = drop_page_cache()

            touch_boards(args.set_name, probes)
            idle_header = cycle == 0 and not os.path.getsize(idle_p) if os.path.exists(idle_p) else True
            if os.path.exists(idle_p) and os.path.getsize(idle_p) > 0:
                idle_header = False
            for i in range(n_idle):
                _csv_write(idle_p, idle_fields,
                           {"ts": ts, "cycle": cycle, "i": i, "seconds": idle_sample()},
                           idle_header and i == 0)

            cycle_times = []
            base_header = not (os.path.exists(base_p) and os.path.getsize(base_p) > 0)
            cache_header = not (os.path.exists(cache_p) and os.path.getsize(cache_p) > 0)
            for i in range(n_base):
                for bid in probes:
                    st = run_isolated(kind, args.set_name, bid, time_limit=max(8.0, warm_tl * 4),
                                      extra_timeout=20.0)
                    elapsed = float(st.get("elapsed", st.get("wall", 0.0)))
                    cycle_times.append(elapsed)
                    all_base.append(elapsed)
                    _csv_write(base_p, base_fields, {
                        "ts": ts, "cycle": cycle, "i": i, "board": bid, "kind": kind,
                        "elapsed": elapsed, "status": st.get("status"),
                        "expansions": st.get("expansions"),
                    }, base_header)
                    _csv_write(cache_p, cache_fields, {
                        "ts": ts, "cycle": cycle, "board": bid, "run_index": i,
                        "elapsed": elapsed,
                        "purged": json.dumps(purged) if purged else "",
                    }, cache_header)
                    base_header = False
                    cache_header = False

            if len(cycle_times) >= 2:
                first, second = cycle_times[0], cycle_times[1]
                all_disc.append(relative_discrepancy(first, second))

            therm_header = not (os.path.exists(therm_p) and os.path.getsize(therm_p) > 0)
            _csv_write(therm_p, therm_fields, {
                "ts": ts, "cycle": cycle,
                "probe_sum": sum(cycle_times) if cycle_times else "",
                "cv_cycle": cv(cycle_times) if cycle_times else "",
            }, therm_header)

            rec = {
                "ts": ts, "cycle": cycle, "n_base": len(cycle_times),
                "median": median(cycle_times), "cv": cv(cycle_times),
                "purge": purged,
            }
            with open(cycles_p, "a") as f:
                f.write(json.dumps(rec) + "\n")

            suggestion = suggest_from_measurements(all_base, all_disc)
            with open(os.path.join(out_dir, "suggested_protocol.json"), "w") as f:
                json.dump(suggestion, f, indent=1)
            with open(os.path.join(out_dir, "summary.txt"), "w") as f:
                f.write(f"cycles={cycle + 1}\nbaseline_samples={len(all_base)}\n")
                f.write(json.dumps(suggestion, indent=2) + "\n")
                f.write("\nSend this folder (ranking/pre_event/output/) back. "
                        "Do not invent replacement numbers.\n")

            print(f"cycle {cycle}  median={rec['median']}  cv={rec['cv']}  "
                  f"samples={len(all_base)}", flush=True)
            cycle += 1
            remaining = deadline - time.time()
            if remaining <= 0:
                break
            time.sleep(min(sleep_s, max(remaining, 0)))
    except KeyboardInterrupt:
        print("\nstopped — CSVs kept.")

    print(f"done. send {out_dir} back.")


if __name__ == "__main__":
    main()
