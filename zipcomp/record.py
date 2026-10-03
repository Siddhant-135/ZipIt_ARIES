"""Write replays into ``submissions/<id>/logs/`` for the visualiser.

  <id>__<suite>__<board>.jsonl        full search (every expansion), from ``cli.py record``
  <id>__<suite>__<board>__path.jsonl  header + final path only, written by the arena
"""

from __future__ import annotations

import json
import os

from .engine import best_cost_search
from .game import Board, load_suite
from .loader import load_submission
from .paths import submission_dir, suite_boards_path
from .replay import Recorder


def _board(suite: str, board_id: str) -> Board:
    board = next((b for b in load_suite(suite_boards_path(suite)) if b.board_id == board_id), None)
    if board is None:
        raise ValueError(f"unknown board {board_id} in {suite}")
    return board


def _logs(submission: str) -> str:
    logs = os.path.join(submission_dir(submission), "logs")
    os.makedirs(logs, exist_ok=True)
    return logs


def tiebreak_label(on: bool) -> str:
    return "tiebreak()" if on else "newest-first"


def write_path_replay(submission: str, name: str, suite: str, board: Board, stats: dict) -> str:
    """Compact replay from an already finished search."""
    out = os.path.join(_logs(submission), f"{submission}__{suite}__{board.board_id}__path.jsonl")
    solution = stats.get("solution")
    clean = {k: v for k, v in stats.items() if k != "solution"}
    with open(out, "w") as f:
        f.write(json.dumps({"type": "header", "algorithm": name,
                            "tiebreaker": tiebreak_label(stats.get("tiebreak", False)),
                            "board": board.to_dict()}, separators=(",", ":")) + "\n")
        f.write(json.dumps({"type": "end", "status": stats["status"],
                            "solution": [list(board.rc(c)) for c in solution] if solution else None,
                            "stats": clean}, separators=(",", ":")) + "\n")
    return out


def record_match(submission: str, board_id: str, suite: str, path_only: bool = False,
                 max_expansions: int = 200_000, time_limit: float = 20.0) -> dict:
    cost_fn, _ = load_submission(submission)
    name = getattr(cost_fn, "name", submission)
    board = _board(suite, board_id)
    if path_only:
        stats = best_cost_search(board, cost_fn, max_expansions, time_limit)
        out = write_path_replay(submission, name, suite, board, stats)
    else:
        from .engine import engine_config
        out = os.path.join(_logs(submission), f"{submission}__{suite}__{board_id}.jsonl")
        rec = Recorder(out, board, name, tiebreak_label(bool(engine_config().get("tiebreak", False))))
        stats = best_cost_search(board, cost_fn, max_expansions, time_limit, recorder=rec)
    return {"path": out, "status": stats["status"], "expansions": stats["expansions"],
            "elapsed": stats["elapsed"]}
