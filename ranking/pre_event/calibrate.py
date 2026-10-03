"""All-day Mac mini calibration. Writes CSVs only — never invents Bref.

  caffeinate -i -d python3 ranking/pre_event/calibrate.py --set suite_8_8 --hours 8

FIX (vs previous version): everything that feeds Bref / the stability threshold is now
computed on PROBE-BLOCK SUMS, exactly like ranking/during_event/rank.py does
(B = sum of one run of every probe board; discrepancy = |B1-B2| / mean(B1,B2)).
Before, single runs of *different* boards were mixed/compared, which made cv ~ 0.9,
Bref meaningless and the threshold ~2. Raw CSVs are unchanged.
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


def suggest_from_measurements(block_sums: list[float],
                              discrepancies: list[float],
                              probes: list[str] | None = None) -> dict:
    """Derive protocol suggestions from THIS run only. Empty if not enough data.

    block_sums     : one value per probe block = sum of one run of every probe board
                     (the same quantity rank.py calls b1["sum"] / b2["sum"]).
    discrepancies  : |B_i - B_{i+1}| / mean of consecutive probe blocks.
    """
    out = {
        "computed_from_this_run": True,
        "probe_boards": probes,
        "n_probe_blocks": len(block_sums),
        "bref_seconds": None,
        "stability_threshold": None,
        "cv": None,
        "p95_discrepancy": None,
        "note": "Review before pasting into ranking/during_event/config.json. "
                "Bref is a probe-BLOCK sum, so the live config must use the same probe_boards.",
    }
    if len(block_sums) >= 8:
        out["bref_seconds"] = median(block_sums)
        out["cv"] = cv(block_sums)
    if len(discrepancies) >= 8:
        xs = sorted(discrepancies)
        out["p95_discrepancy"] = xs[int(0.95 * (len(xs) - 1))]
        # Suggested threshold: a bit above observed p95, not a made-up constant.
        # (Calibration compares back-to-back blocks; in the event B1 and B2 are separated
        # by the S runs, so consider a larger margin than 1.25x.)
        out["stability_threshold"] = out["p95_discrepancy"] * 1.25
    if out["bref_seconds"] is None:
        out["note"] = "Not enough samples yet; keep running. Do not invent numbers."
    return out


def main():
    ap = argparse.ArgumentParser(description="Pre-event all-day calibration")
    ap.add_argument("--set", "--suite", dest="set_name", default="suite_8_8")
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

    deadline = time.time() + hours * 3600
    cycle = 0
    all_blocks: list[float] = []   # one probe-block sum per repeat (all cycles)
    all_disc: list[float] = []     # discrepancy of consecutive blocks within a cycle
    print(f"calibration start  set={args.set_name}  hours={hours}  out={out_dir}")
    print(f"probe boards={probes}  kind={kind}")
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
            idle_header = not (os.path.exists(idle_p) and os.path.getsize(idle_p) > 0)
            for i in range(n_idle):
                _csv_write(idle_p, idle_fields,
                           {"ts": ts, "cycle": cycle, "i": i, "seconds": idle_sample()},
                           idle_header and i == 0)

            cycle_blocks: list[float] = []   # valid probe-block sums of this cycle
            base_header = not (os.path.exists(base_p) and os.path.getsize(base_p) > 0)
            cache_header = not (os.path.exists(cache_p) and os.path.getsize(cache_p) > 0)
            for i in range(n_base):
                block_sum = 0.0
                block_ok = True
                for bid in probes:
                    st = run_isolated(kind, args.set_name, bid, time_limit=max(8.0, warm_tl * 4),
                                      extra_timeout=20.0)
                    elapsed = float(st.get("elapsed", st.get("wall", 0.0)))
                    block_sum += elapsed
                    if st.get("status") != "solved":
                        block_ok = False   # a failed/timed-out probe would poison the sum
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
                if block_ok:
                    cycle_blocks.append(block_sum)
                    all_blocks.append(block_sum)

            # same-quantity comparison, as rank.py: |B_i - B_{i+1}| / mean
            for a, b in zip(cycle_blocks, cycle_blocks[1:]):
                all_disc.append(relative_discrepancy(a, b))

            therm_header = not (os.path.exists(therm_p) and os.path.getsize(therm_p) > 0)
            _csv_write(therm_p, therm_fields, {
                "ts": ts, "cycle": cycle,
                "probe_sum": median(cycle_blocks) if cycle_blocks else "",
                "cv_cycle": cv(cycle_blocks) if len(cycle_blocks) > 1 else "",
            }, therm_header)

            rec = {
                "ts": ts, "cycle": cycle, "n_blocks": len(cycle_blocks),
                "median_block": median(cycle_blocks) if cycle_blocks else None,
                "cv_block": cv(cycle_blocks) if len(cycle_blocks) > 1 else None,
                "purge": purged,
            }
            with open(cycles_p, "a") as f:
                f.write(json.dumps(rec) + "\n")

            suggestion = suggest_from_measurements(all_blocks, all_disc, probes)
            with open(os.path.join(out_dir, "suggested_protocol.json"), "w") as f:
                json.dump(suggestion, f, indent=1)
            with open(os.path.join(out_dir, "summary.txt"), "w") as f:
                f.write(f"cycles={cycle + 1}\nprobe_blocks={len(all_blocks)}\n")
                f.write(json.dumps(suggestion, indent=2) + "\n")
                f.write("\nSend this folder (ranking/pre_event/output/) back. "
                        "Do not invent replacement numbers.\n")

            print(f"cycle {cycle}  median_block={rec['median_block']}  cv_block={rec['cv_block']}  "
                  f"blocks={len(all_blocks)}", flush=True)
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
