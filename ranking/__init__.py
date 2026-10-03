"""Shared ranking helpers."""

from __future__ import annotations

import json
import os
import statistics

from zipcomp.paths import RANKING


def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def during_config() -> dict:
    return load_json(os.path.join(RANKING, "during_event", "config.json"))


def pre_config() -> dict:
    return load_json(os.path.join(RANKING, "pre_event", "config.json"))


def post_config() -> dict:
    return load_json(os.path.join(RANKING, "post_event", "config.json"))


def ensure_dir(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def accepted_submissions(subs: list[str]) -> list[str]:
    """Drop submissions that fail the contract, printing why."""
    from zipcomp.loader import validate_submission
    ok = []
    for s in subs:
        problems = validate_submission(s)
        if problems:
            print(f"REJECTED {s}: " + "; ".join(problems))
        else:
            ok.append(s)
    return ok


def condition(set_name: str, probe_boards: list[str], warmup: bool = True,
              warmup_limit: float = 2.0) -> None:
    from zipcomp.isolate import dummy_warmup, touch_boards
    touch_boards(set_name, probe_boards)
    if warmup and probe_boards:
        dummy_warmup(set_name, probe_boards[0], time_limit=warmup_limit)


def probe_block(set_name: str, boards: list[str], kind: str, time_limit: float,
                max_exp: int) -> dict:
    from zipcomp.isolate import run_isolated
    samples = []
    for bid in boards:
        st = run_isolated(kind, set_name, bid, time_limit=time_limit,
                          baseline_max_expansions=max_exp)
        samples.append(st)
    times = [s.get("elapsed", s.get("wall", 0.0)) for s in samples]
    return {
        "times": times,
        "sum": sum(times),
        "median": statistics.median(times) if times else None,
        "samples": [{k: v for k, v in s.items() if k not in ("solution",)} for s in samples],
    }


def suite_time(set_name: str, submission: str, board_ids: list[str],
               max_expansions: int, time_limit: float) -> dict:
    from zipcomp.isolate import run_isolated
    boards = []
    total = 0.0
    solved = 0
    for bid in board_ids:
        st = run_isolated("cost", set_name, bid, submission=submission,
                          max_expansions=max_expansions, time_limit=time_limit)
        elapsed = float(st.get("elapsed", st.get("wall", 0.0)))
        total += elapsed
        ok = bool(st.get("solved"))
        solved += int(ok)
        boards.append({
            "board": bid,
            "elapsed": elapsed,
            "solved": ok,
            "status": st.get("status"),
            "expansions": st.get("expansions"),
            "backtracks": st.get("backtracks"),
            "tiebreaks": st.get("tiebreaks"),
        })
    return {"total": total, "solved": solved, "boards": boards, "n": len(board_ids)}
