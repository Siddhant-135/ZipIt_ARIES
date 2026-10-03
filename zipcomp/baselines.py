"""Reference solvers used as speed baselines.

snake           Plain "grow the snake" depth-first backtracking: extend the
                head in the fixed order up/down/left/right, undo the last
                cell on a dead end. Only the game rules, no heuristic.

snake_feedback  Same DFS, but the snake's current shape feeds back into the
                search: children are ordered by Warnsdorff degree (fewest
                onward moves first, as in the puzzle generator) and the
                branch is cut as soon as the remaining free cells become
                disconnected or a non-goal cell is left with a single exit.

Both report expansions and backtracks with the same meaning as the engine.
"""

from __future__ import annotations

import time

from .game import Board


def _dfs(board: Board, ordered: bool, feedback: bool, max_expansions: int, time_limit: float) -> dict:
    stats = dict(expansions=0, backtracks=0, dead_ends=0, pruned=0)
    t0 = time.perf_counter()
    status = "exhausted"
    solution = None
    stack = [iter([board.start_node()])]
    prev_expanded = None
    try:
        while stack:
            node = next(stack[-1], None)
            if node is None:
                stack.pop()
                continue
            if prev_expanded is not None and node.parent is not prev_expanded:
                stats["backtracks"] += 1
            prev_expanded = node
            stats["expansions"] += 1
            if board.is_goal(node):
                status, solution = "solved", node.path
                break
            if stats["expansions"] >= max_expansions:
                status = "expansion_limit"
                break
            if (stats["expansions"] & 1023) == 0 and time.perf_counter() - t0 > time_limit:
                status = "time_limit"
                break
            children = board.successors(node)
            if feedback:
                kept = []
                for c in children:
                    if board.unvisited_connected(c) and board.dead_end_cells(c) == 0:
                        kept.append(c)
                    else:
                        stats["pruned"] += 1
                children = kept
            if ordered:
                children.sort(key=lambda c: board.free_degree(c, c.head))
            if not children:
                stats["dead_ends"] += 1
            stack.append(iter(children))
    finally:
        stats["elapsed"] = time.perf_counter() - t0
    stats["status"] = status
    stats["solution"] = solution
    return stats


def snake(board: Board, max_expansions: int = 2_000_000, time_limit: float = 30.0) -> dict:
    return _dfs(board, ordered=False, feedback=False, max_expansions=max_expansions, time_limit=time_limit)


def snake_feedback(board: Board, max_expansions: int = 2_000_000, time_limit: float = 30.0) -> dict:
    return _dfs(board, ordered=True, feedback=True, max_expansions=max_expansions, time_limit=time_limit)


BASELINES = {"snake": snake, "snake_feedback": snake_feedback}


def time_baselines(board: Board, time_limit: float, max_expansions: int) -> dict:
    """One run of each baseline on ``board``; cached per suite in ``baselines.json``."""
    out = {}
    for name, fn in BASELINES.items():
        st = fn(board, max_expansions=max_expansions, time_limit=time_limit)
        out[name] = {"solved": st["status"] == "solved", "status": st["status"],
                     "time": st["elapsed"], "expansions": st["expansions"], "backtracks": st["backtracks"]}
    return out
