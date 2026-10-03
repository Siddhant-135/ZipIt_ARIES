"""Mac mini / POSIX process isolation and cache-conditioning helpers.

Userspace cannot flush Apple Silicon CPU caches. Disk page-cache drop
(``purge``) needs sudo and is optional. Conditioning is a *workload*, not
a hardware reset — see ranking/during_event/timing.txt.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

from .paths import ROOT


def python_exe() -> str:
    return sys.executable


def drop_page_cache() -> dict:
    """Best-effort macOS page-cache drop. Returns what happened; never invents success."""
    info = {"attempted": False, "ok": False, "detail": "not attempted"}
    if sys.platform != "darwin":
        info["detail"] = f"purge is macOS-only (platform={sys.platform})"
        return info
    info["attempted"] = True
    try:
        proc = subprocess.run(["purge"], capture_output=True, text=True, timeout=60)
        info["ok"] = proc.returncode == 0
        info["detail"] = (proc.stderr or proc.stdout or f"exit {proc.returncode}")[:500]
        info["returncode"] = proc.returncode
    except FileNotFoundError:
        info["detail"] = "purge not found (needs macOS, often sudo)"
    except subprocess.TimeoutExpired:
        info["detail"] = "purge timed out"
    except PermissionError as e:
        info["detail"] = str(e)
    return info


def caffeinate_prefix() -> list[str]:
    """Prevent idle sleep while the child runs (macOS). Empty list elsewhere."""
    if sys.platform != "darwin":
        return []
    path = "/usr/bin/caffeinate"
    if os.path.isfile(path):
        return [path, "-i", "-d"]
    return []


def worker_cmd(kind: str, set_name: str, board_id: str, submission: str | None = None,
               max_expansions: int = 200_000, time_limit: float = 20.0,
               baseline_max_expansions: int = 2_000_000) -> list[str]:
    cmd = caffeinate_prefix() + [
        python_exe(), "-m", "zipcomp.worker",
        "--kind", kind,
        "--suite", set_name,
        "--board", board_id,
        "--max-expansions", str(max_expansions),
        "--time-limit", str(time_limit),
        "--baseline-max-expansions", str(baseline_max_expansions),
    ]
    if submission:
        cmd.extend(["--submission", submission])
    return cmd


def run_isolated(kind: str, set_name: str, board_id: str, submission: str | None = None,
                 max_expansions: int = 200_000, time_limit: float = 20.0,
                 baseline_max_expansions: int = 2_000_000,
                 extra_timeout: float = 15.0) -> dict:
    """Spawn a fresh process for one board. Returns stats plus ru_maxrss if available."""
    cmd = worker_cmd(kind, set_name, board_id, submission, max_expansions, time_limit,
                     baseline_max_expansions)
    env = os.environ.copy()
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    # Discourage App Nap / App sleep for this child; not a guarantee.
    env["NSAppSleepDisabled"] = "YES"
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=time_limit + extra_timeout,
        env=env,
    )
    wall = time.perf_counter() - t0
    if proc.returncode != 0:
        return {
            "ok": False,
            "returncode": proc.returncode,
            "stderr": (proc.stderr or "")[-4000:],
            "stdout": (proc.stdout or "")[-1000:],
            "wall": wall,
            "status": "worker_error",
            "solved": False,
            "elapsed": wall,
        }
    try:
        stats = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        return {
            "ok": False,
            "status": "bad_worker_json",
            "stdout": proc.stdout[-2000:],
            "stderr": proc.stderr[-2000:],
            "wall": wall,
            "solved": False,
            "elapsed": wall,
        }
    stats["ok"] = True
    stats["wall"] = wall
    return stats


def touch_boards(set_name: str, board_ids: list[str] | None = None) -> None:
    """Filesystem conditioning: read board JSON into the page cache."""
    from .paths import suite_boards_path
    path = suite_boards_path(set_name)
    with open(path) as f:
        data = json.load(f)
    if board_ids:
        wanted = set(board_ids)
        for b in data.get("boards", []):
            if b.get("id") in wanted:
                json.dumps(b)


def dummy_warmup(set_name: str, board_id: str, time_limit: float = 2.0) -> dict:
    """Short snake_feedback run to warm CPU + page cache. Not a scored measurement."""
    return run_isolated("snake_feedback", set_name, board_id, time_limit=time_limit,
                        extra_timeout=10.0)
