"""Sanity checks for the game rules, the engine and the contract validator.

  python3 cli.py check --game --suite suite_6_8
"""

from __future__ import annotations

import json
import random

from helpers import (bfs_next_to_after, components, cut_off_cells, dead_end_cells, forced_moves,
                     head_splits_region, is_hopeless, split_cells)

from .contract import check_source
from .engine import best_cost_search
from .game import Board, validate_solution
from .state import State
from .paths import suite_boards_path


class _Blind:
    """Constant cost: pure newest-first search over the state graph."""
    name = "blind"

    def cost(self, state):
        return 0


class _UniqueExpansions:
    def __init__(self):
        self.seen = set()
        self.repeats = 0

    def expand(self, node, cost, tie, backtrack):
        key = (node.visited, node.head)
        if key in self.seen:
            self.repeats += 1
        self.seen.add(key)

    def finish(self, status, solution, stats):
        pass


def check_rules(board, samples: int = 300, seed: int = 0) -> list[str]:
    """Random legal walks: no revisits, numbers in order, last number only at the end,
    and next_cp is implied by the visited set (so (visited, head) is the full state)."""
    rng = random.Random(seed)
    problems = []
    for _ in range(samples):
        node = board.start_node()
        while True:
            implied = 1 + sum(1 for c in board.cp_idx if node.is_visited(c))
            if implied != node.next_cp:
                problems.append(f"{board.board_id}: next_cp {node.next_cp} != implied {implied}")
                return problems
            kids = board.successors(node)
            for k in kids:
                if node.is_visited(k.head):
                    problems.append(f"{board.board_id}: successor revisits {board.rc(k.head)}")
                num = board.cp_number.get(k.head)
                if num is not None and num != node.next_cp:
                    problems.append(f"{board.board_id}: stepped on {num} while next is {node.next_cp}")
                if k.head == board.goal and k.depth != board.n:
                    problems.append(f"{board.board_id}: entered last number early")
            if problems or not kids:
                break
            node = rng.choice(kids)
    return problems


def check_helpers(board, reference: list[list[int]]) -> list[str]:
    """Along the known solution every state is solvable, so no safety helper
    may ever call it hopeless."""
    path = [board.idx(r, c) for r, c in reference]
    node = board.start_node()
    for cell in path[1:] + [None]:
        st = State(node, board)
        if is_hopeless(st) or forced_moves(st) > 1 or cut_off_cells(st) or dead_end_cells(st) \
                or components(st) > 1 or split_cells(st) or head_splits_region(st) or bfs_next_to_after(st) is None:
            return [f"{board.board_id}: a safety helper calls a solvable state hopeless at {st!r}"]
        if cell is None:
            break
        node = next(k for k in board.successors(node) if k.head == cell)
    return []


def check_engine(board, max_expansions: int) -> list[str]:
    """Blind search with prune/tiebreak off must solve the board, never expand a
    state twice, and return a path the independent checker accepts."""
    rec = _UniqueExpansions()
    stats = best_cost_search(board, _Blind(), max_expansions, 60.0, recorder=rec,
                             use_prune=False, use_tiebreak=False)
    problems = []
    if rec.repeats:
        problems.append(f"{board.board_id}: {rec.repeats} states expanded twice")
    if stats["status"] != "solved":
        problems.append(f"{board.board_id}: blind search did not solve ({stats['status']}, "
                        f"{stats['expansions']} expansions)")
    else:
        ok, msg = validate_solution(board, stats["solution"])
        if not ok:
            problems.append(f"{board.board_id}: engine returned invalid solution: {msg}")
    return problems


GOOD = '''
from helpers import CostFunction, bfs_to_next

class Cost(CostFunction):
    name = "ok"

    def cost(self, state):
        return state.numbers_left * state.n_cells + (bfs_to_next(state) or 0)
'''

BAD = {
    "no class": "from helpers import bfs_to_next\n",
    "two classes": GOOD + "\nclass Extra:\n    pass\n",
    "wrong class name": GOOD.replace("class Cost(", "class Score("),
    "no base class": GOOD.replace("Cost(CostFunction)", "Cost"),
    "no name": GOOD.replace('    name = "ok"\n', ""),
    "old signature": GOOD.replace("def cost(self, state)", "def cost(self, node, board)"),
    "score method": GOOD.replace("def cost(", "def score("),
    "os import": "import os\n" + GOOD,
    "zipcomp import": "from zipcomp.game import Node\n" + GOOD,
    "private access": GOOD.replace("state.numbers_left", "state._node.depth"),
    "getattr escape": GOOD.replace("state.numbers_left", 'getattr(state, "_node").depth'),
    "bad prune args": GOOD + "\n    def prune(self, node, board):\n        return False\n",
}


def check_validator() -> list[str]:
    problems = []
    if check_source(GOOD):
        problems.append(f"validator rejects the reference template: {check_source(GOOD)}")
    for label, src in BAD.items():
        if not check_source(src):
            problems.append(f"validator accepted a bad submission ({label})")
    return problems


def run(suite: str, max_expansions: int = 2_000_000) -> list[str]:
    problems = check_validator()
    print(f"validator: {len(BAD)} bad fixtures rejected, template accepted"
          if not problems else "validator: FAILED")
    with open(suite_boards_path(suite)) as f:
        raw = json.load(f)["boards"]
    for d in raw:
        board = Board.from_dict(d)
        p = check_rules(board) + check_helpers(board, d["reference_solution"]) + check_engine(board, max_expansions)
        print(f"  {board.board_id}: {'ok' if not p else 'FAILED'}")
        problems += p
    return problems
