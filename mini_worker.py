#!/usr/bin/env python3
"""Mac mini grader worker: poll Supabase, grade one submission at a time.

Setup (on the mini, secrets stay only in this file — never paste them into chat):

  nano ~/.zipit_worker.env
  # SUPABASE_URL=https://xxxx.supabase.co
  # SUPABASE_SERVICE_KEY=eyJ...   (service_role, not anon)
  chmod 600 ~/.zipit_worker.env

Modes:

  python3 mini_worker.py --local path/to/search.py          # grade, no DB
  python3 mini_worker.py --enqueue path/to/search.py --user alice
  python3 mini_worker.py --once                             # claim + grade one
  python3 mini_worker.py                                    # loop forever

Grading:
  1) contract check → rejected if it fails
  2) stage 1: every board of every suite once → points
  3) stage 2: during-event timing protocol on suite_8_8
Never run two jobs in parallel (timings would be wrong).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

ENV_PATH = os.path.expanduser("~/.zipit_worker.env")
STAGING = "submission_00"  # reserved slot for the job currently being graded
STAGE2_SUITE = "suite_8_8"


# ---------------------------------------------------------------------------
# env / HTTP (PostgREST)
# ---------------------------------------------------------------------------

def load_env(path: str = ENV_PATH) -> dict[str, str]:
    if not os.path.isfile(path):
        raise SystemExit(
            f"missing {path}\n"
            "Create it with:\n"
            "  SUPABASE_URL=https://xxxx.supabase.co\n"
            "  SUPABASE_SERVICE_KEY=eyJ...\n"
            "Then: chmod 600 ~/.zipit_worker.env"
        )
    out: dict[str, str] = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    for req in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
        if not out.get(req):
            raise SystemExit(f"{path} must set {req}")
    return out


class Supabase:
    def __init__(self, url: str, key: str):
        self.base = url.rstrip("/") + "/rest/v1"
        self.key = key

    def _request(self, method: str, path: str, body: Any | None = None,
                 prefer: str | None = None, params: dict | None = None) -> Any:
        qs = ("?" + urllib.parse.urlencode(params, doseq=True)) if params else ""
        url = f"{self.base}{path}{qs}"
        data = None if body is None else json.dumps(body).encode()
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                if not raw:
                    return None
                return json.loads(raw.decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")
            raise RuntimeError(f"Supabase {method} {path} → {e.code}: {detail}") from e

    def rpc(self, name: str, args: dict) -> Any:
        return self._request("POST", f"/rpc/{name}", body=args)

    def insert(self, table: str, row: dict) -> dict:
        rows = self._request("POST", f"/{table}", body=row, prefer="return=representation")
        return rows[0]

    def upsert(self, table: str, row: dict, on_conflict: str) -> None:
        self._request(
            "POST", f"/{table}", body=row,
            prefer=f"resolution=merge-duplicates,return=minimal",
            params={"on_conflict": on_conflict},
        )

    def patch(self, table: str, match: dict, row: dict) -> None:
        params = {f"{k}": f"eq.{v}" for k, v in match.items()}
        self._request("PATCH", f"/{table}", body=row, prefer="return=minimal", params=params)

    def delete(self, table: str, match: dict) -> None:
        params = {f"{k}": f"eq.{v}" for k, v in match.items()}
        self._request("DELETE", f"/{table}", prefer="return=minimal", params=params)


# ---------------------------------------------------------------------------
# staging + grading
# ---------------------------------------------------------------------------

def staging_dir() -> str:
    from zipcomp.paths import SUBMISSIONS
    path = os.path.join(SUBMISSIONS, STAGING)
    os.makedirs(path, exist_ok=True)
    return path


def stage_source(source: str) -> str:
    """Write search.py into submission_00 and return the submission name."""
    folder = staging_dir()
    # Drop leftover logs so isolate/arena paths stay clean.
    logs = os.path.join(folder, "logs")
    if os.path.isdir(logs):
        shutil.rmtree(logs)
    path = os.path.join(folder, "search.py")
    with open(path, "w") as f:
        f.write(source)
    # Remove any extra .py files that would fail the contract folder check.
    for name in os.listdir(folder):
        if name.endswith(".py") and name != "search.py":
            os.remove(os.path.join(folder, name))
    return STAGING


def contract_check(source: str) -> list[str]:
    from zipcomp.contract import check_source
    from zipcomp.loader import load_cost_file

    problems = check_source(source, "search.py")
    if problems:
        return problems
    name = stage_source(source)
    from zipcomp.paths import submission_dir
    try:
        load_cost_file(os.path.join(submission_dir(name), "search.py"))
    except Exception as e:  # noqa: BLE001 — surface as rejection reasons
        from zipcomp.contract import SubmissionRejected
        if isinstance(e, SubmissionRejected):
            return e.problems
        return [f"{type(e).__name__}: {e}"]
    return []


def run_stage1(submission: str, time_limit: float, max_expansions: int) -> dict:
    """Every suite × every board once. Points = sum(weight * boards_solved)."""
    from zipcomp.engine import best_cost_search
    from zipcomp.factory import suite_weights
    from zipcomp.game import load_suite, validate_solution
    from zipcomp.loader import load_submission
    from zipcomp.paths import list_suites, suite_boards_path

    cost_fn, _ = load_submission(submission)
    weights = suite_weights()
    rows = []
    points = 0.0
    solved_total = 0
    board_total = 0
    heuristic = getattr(cost_fn, "name", None)

    for suite in list_suites():
        boards = load_suite(suite_boards_path(suite))
        suite_solved = 0
        for board in boards:
            board_total += 1
            st = best_cost_search(board, cost_fn, max_expansions, time_limit)
            ok = False
            if st.get("solution"):
                ok, _ = validate_solution(board, st["solution"])
            suite_solved += int(ok)
            solved_total += int(ok)
            rows.append({
                "suite": suite,
                "board": board.board_id,
                "solved": ok,
                "status": st.get("status"),
                "time_ms": float(st.get("elapsed", 0.0)) * 1000.0,
                "expansions": st.get("expansions"),
                "backtracks": st.get("backtracks"),
                "backtrack_cells": st.get("backtrack_cells"),
            })
            print(f"  stage1 {suite}/{board.board_id}: "
                  f"{'OK' if ok else st.get('status')}  "
                  f"{st.get('elapsed', 0):.3f}s  exp={st.get('expansions')}",
                  flush=True)
        w = float(weights.get(suite, 0.0))
        points += w * suite_solved

    return {
        "heuristic_name": heuristic,
        "points": points,
        "boards_solved": solved_total,
        "boards_total": board_total,
        "results": rows,
    }


def run_stage2(submission: str) -> dict:
    """During-event timing protocol on suite_8_8 (see ranking/during_event/)."""
    from ranking.during_event.rank import evaluate_one
    from ranking import during_config
    from zipcomp.game import load_suite
    from zipcomp.paths import suite_boards_path

    cfg = during_config()
    board_ids = [b.board_id for b in load_suite(suite_boards_path(STAGE2_SUITE))]
    print(f"  stage2 timing on {STAGE2_SUITE} "
          f"(Bref={cfg.get('bref_seconds')}, threshold={cfg.get('stability_threshold')})",
          flush=True)
    raw = evaluate_one(submission, STAGE2_SUITE, cfg, board_ids)
    chosen = raw["chosen"]
    return {
        "stage2_raw_s": chosen.get("S"),
        "stage2_norm_s": chosen.get("normalized"),
        "stage2_unstable": bool(chosen.get("unstable")),
        "stage2_detail": {
            "Blocal": chosen.get("Blocal"),
            "discrepancy": chosen.get("discrepancy"),
            "solved": chosen.get("solved"),
            "attempts": len(raw.get("attempts") or []),
        },
    }


def grade(source: str, *, skip_stage2: bool = False,
          time_limit: float = 10.0, max_expansions: int = 200_000) -> dict:
    problems = contract_check(source)
    if problems:
        return {
            "status": "rejected",
            "rejection_reasons": problems,
            "heuristic_name": None,
            "points": None,
            "boards_solved": None,
            "boards_total": None,
            "results": [],
            "stage2_raw_s": None,
            "stage2_norm_s": None,
            "stage2_unstable": None,
            "stage2_detail": None,
        }

    submission = STAGING
    try:
        s1 = run_stage1(submission, time_limit, max_expansions)
        out = {
            "status": "done",
            "rejection_reasons": [],
            **{k: s1[k] for k in ("heuristic_name", "points", "boards_solved",
                                  "boards_total", "results")},
            "stage2_raw_s": None,
            "stage2_norm_s": None,
            "stage2_unstable": None,
            "stage2_detail": None,
        }
        if not skip_stage2:
            s2 = run_stage2(submission)
            out.update(s2)
        return out
    except Exception as e:  # noqa: BLE001
        return {
            "status": "error",
            "error_message": f"{type(e).__name__}: {e}",
            "rejection_reasons": [],
            "heuristic_name": None,
            "points": None,
            "boards_solved": None,
            "boards_total": None,
            "results": [],
            "stage2_raw_s": None,
            "stage2_norm_s": None,
            "stage2_unstable": None,
            "stage2_detail": None,
            "traceback": traceback.format_exc(),
        }


# ---------------------------------------------------------------------------
# DB-facing actions
# ---------------------------------------------------------------------------

def heartbeat(db: Supabase, worker_id: str, status: str,
              current: str | None = None) -> None:
    db.upsert("grader_heartbeat", {
        "worker_id": worker_id,
        "last_seen": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": status,
        "current_submission": current,
    }, on_conflict="worker_id")


def enqueue(db: Supabase, source: str, user_id: str) -> dict:
    row = db.insert("submissions", {
        "user_id": user_id,
        "source": source,
        "status": "queued",
    })
    print(f"enqueued id={row['id']} user={user_id}")
    return row


def write_grade(db: Supabase, submission_id: str, result: dict) -> None:
    patch = {
        "status": result["status"],
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "heuristic_name": result.get("heuristic_name"),
        "rejection_reasons": result.get("rejection_reasons") or [],
        "error_message": result.get("error_message"),
        "points": result.get("points"),
        "boards_solved": result.get("boards_solved"),
        "boards_total": result.get("boards_total"),
        "stage2_raw_s": result.get("stage2_raw_s"),
        "stage2_norm_s": result.get("stage2_norm_s"),
        "stage2_unstable": result.get("stage2_unstable"),
        "stage2_detail": result.get("stage2_detail"),
    }
    db.patch("submissions", {"id": submission_id}, patch)

    # Replace board rows (rejudge-safe).
    db.delete("results", {"submission_id": submission_id})
    for r in result.get("results") or []:
        db.insert("results", {
            "submission_id": submission_id,
            "suite": r["suite"],
            "board": r["board"],
            "solved": r["solved"],
            "status": r.get("status"),
            "time_ms": r.get("time_ms"),
            "expansions": r.get("expansions"),
            "backtracks": r.get("backtracks"),
            "backtrack_cells": r.get("backtrack_cells"),
        })


def claim_and_grade(db: Supabase, worker_id: str, *, skip_stage2: bool,
                    time_limit: float, max_expansions: int) -> bool:
    """Claim one job if any. Returns True if work was done."""
    rows = db.rpc("claim_next_submission", {"p_worker": worker_id}) or []
    if not rows:
        return False
    job = rows[0] if isinstance(rows, list) else rows
    sid = job["id"]
    print(f"claimed {sid} user={job.get('user_id')}", flush=True)
    heartbeat(db, worker_id, "grading", sid)
    result = grade(job["source"], skip_stage2=skip_stage2,
                   time_limit=time_limit, max_expansions=max_expansions)
    if result.get("traceback"):
        print(result["traceback"], file=sys.stderr)
    write_grade(db, sid, result)
    print(f"finished {sid} status={result['status']} points={result.get('points')}",
          flush=True)
    heartbeat(db, worker_id, "idle", None)
    return True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def read_source(path: str) -> str:
    with open(path) as f:
        return f.read()


def main() -> None:
    ap = argparse.ArgumentParser(description="Zip Mac mini Supabase worker")
    ap.add_argument("--local", metavar="FILE", help="grade a search.py with no DB")
    ap.add_argument("--enqueue", metavar="FILE", help="insert a queued submission")
    ap.add_argument("--user", help="user_id for --enqueue")
    ap.add_argument("--once", action="store_true", help="claim and grade one job, then exit")
    ap.add_argument("--poll", type=float, default=5.0, help="loop sleep seconds (default 5)")
    ap.add_argument("--worker-id", default=None, help="defaults to hostname")
    ap.add_argument("--skip-stage2", action="store_true",
                    help="skip timing protocol (faster smoke test)")
    ap.add_argument("--time-limit", type=float, default=10.0)
    ap.add_argument("--max-expansions", type=int, default=200_000)
    ap.add_argument("--env", default=ENV_PATH, help="path to env file")
    args = ap.parse_args()

    if args.local:
        source = read_source(args.local)
        result = grade(source, skip_stage2=args.skip_stage2,
                       time_limit=args.time_limit, max_expansions=args.max_expansions)
        # Don't dump every board row to the terminal by default.
        summary = {k: v for k, v in result.items() if k not in ("results", "traceback")}
        summary["n_results"] = len(result.get("results") or [])
        print(json.dumps(summary, indent=2))
        if result.get("traceback"):
            print(result["traceback"], file=sys.stderr)
            raise SystemExit(1)
        return

    env = load_env(args.env)
    db = Supabase(env["SUPABASE_URL"], env["SUPABASE_SERVICE_KEY"])
    worker_id = args.worker_id or env.get("WORKER_ID") or socket.gethostname()

    if args.enqueue:
        if not args.user:
            raise SystemExit("--enqueue needs --user")
        enqueue(db, read_source(args.enqueue), args.user)
        return

    if args.once:
        heartbeat(db, worker_id, "idle", None)
        did = claim_and_grade(db, worker_id, skip_stage2=args.skip_stage2,
                              time_limit=args.time_limit, max_expansions=args.max_expansions)
        if not did:
            print("queue empty")
        return

    # Default: forever loop, one job at a time.
    print(f"worker {worker_id} polling every {args.poll}s", flush=True)
    while True:
        try:
            heartbeat(db, worker_id, "idle", None)
            did = claim_and_grade(db, worker_id, skip_stage2=args.skip_stage2,
                                  time_limit=args.time_limit,
                                  max_expansions=args.max_expansions)
            if not did:
                time.sleep(args.poll)
        except KeyboardInterrupt:
            print("\nbye")
            heartbeat(db, worker_id, "stopped", None)
            return
        except Exception as e:  # noqa: BLE001
            print(f"loop error: {type(e).__name__}: {e}", file=sys.stderr)
            traceback.print_exc()
            time.sleep(args.poll)


if __name__ == "__main__":
    main()
