"""Record a named submission vs a named board into that submission's logs/."""

from __future__ import annotations

import os

from .engine import best_score_search
from .game import load_suite
from .loader import load_submission
from .paths import set_boards_path, submission_dir
from .replay import Recorder


def record_match(submission: str, board_id: str, set_name: str,
                 max_expansions: int = 200_000, time_limit: float = 20.0) -> dict:
    scorer, tb, folder = load_submission(submission)
    name = getattr(scorer, "name", submission)
    tb_name = getattr(tb, "name", "tiebreaker")
    board = next((b for b in load_suite(set_boards_path(set_name)) if b.board_id == board_id), None)
    if board is None:
        raise ValueError(f"unknown board {board_id} in {set_name}")
    logs = os.path.join(folder, "logs")
    os.makedirs(logs, exist_ok=True)
    out = os.path.join(logs, f"{submission}__{set_name}__{board_id}.jsonl")
    rec = Recorder(out, board, name, tb_name)
    stats = best_score_search(board, scorer, tb, max_expansions, time_limit, recorder=rec)
    return {"path": out, "status": stats["status"], "expansions": stats["expansions"],
            "elapsed": stats["elapsed"]}
