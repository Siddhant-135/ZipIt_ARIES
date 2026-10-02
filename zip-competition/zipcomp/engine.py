"""Best Cost Search engine.

The engine owns the frontier, the closed set, the game rules and all metric
counting. A participant only supplies:

  * a ``Search`` class with ``cost(node, board) -> number`` (lower = expanded
    first) and optionally ``prune(node, board) -> bool`` (True = discard);
  * a ``TieBreaker`` class with ``key(node, board) -> tuple``; among nodes of
    equal cost the one with the GREATER key is expanded first.

Metrics:
  expansions     nodes popped and expanded
  generated      children pushed onto the frontier
  pruned         children rejected by ``Search.prune``
  dead_ends      expanded nodes that produced no child
  backtracks     expansions whose node is not a child of the previously
                 expanded node, i.e. the search abandoned its current line
  tiebreaks      pops where the best frontier cost was shared by more than one
                 node, so the tie-breaker decided which one to expand
  tiebreak_fifo  of those, ties the tie-breaker could not split either
                 (resolved by insertion order)
"""

from __future__ import annotations

import heapq
import itertools
import time

from .game import Board, Node


class _Entry:
    __slots__ = ("cost", "tb", "seq", "node")

    def __init__(self, cost, tb, seq, node):
        self.cost, self.tb, self.seq, self.node = cost, tb, seq, node

    def __lt__(self, other):
        if self.cost != other.cost:
            return self.cost < other.cost
        if self.tb != other.tb:
            return self.tb > other.tb
        return self.seq < other.seq


def best_cost_search(board: Board, search, tiebreaker, max_expansions: int = 200_000,
                     time_limit: float = 30.0, recorder=None) -> dict:
    prune = getattr(search, "prune", None)
    seq = itertools.count()
    stats = dict(expansions=0, generated=0, pruned=0, dead_ends=0, backtracks=0,
                 tiebreaks=0, tiebreak_fifo=0, duplicates=0)

    start = board.start_node()
    frontier = [_Entry(search.cost(start, board), tiebreaker.key(start, board), next(seq), start)]
    closed: set[tuple[int, int]] = set()
    last: Node | None = None
    solution = None
    status = "exhausted"
    t0 = time.perf_counter()

    while frontier:
        entry = heapq.heappop(frontier)
        node = entry.node
        key = (node.visited, node.head)
        if key in closed:
            stats["duplicates"] += 1
            continue
        closed.add(key)

        tie = bool(frontier) and frontier[0].cost == entry.cost
        if tie:
            stats["tiebreaks"] += 1
            if frontier[0].tb == entry.tb:
                stats["tiebreak_fifo"] += 1
        backtrack = last is not None and node.parent is not last
        if backtrack:
            stats["backtracks"] += 1

        node.eid = stats["expansions"]
        stats["expansions"] += 1
        last = node
        if recorder is not None:
            recorder.expand(node, entry.cost, tie, backtrack)

        if board.is_goal(node):
            solution = node.path
            status = "solved"
            break
        if stats["expansions"] >= max_expansions:
            status = "expansion_limit"
            break
        if (stats["expansions"] & 1023) == 0 and time.perf_counter() - t0 > time_limit:
            status = "time_limit"
            break

        pushed = 0
        for child in board.successors(node):
            if prune is not None and prune(child, board):
                stats["pruned"] += 1
                continue
            heapq.heappush(frontier, _Entry(search.cost(child, board), tiebreaker.key(child, board),
                                            next(seq), child))
            pushed += 1
        stats["generated"] += pushed
        if pushed == 0:
            stats["dead_ends"] += 1

    stats["elapsed"] = time.perf_counter() - t0
    stats["status"] = status
    stats["solution"] = solution
    if recorder is not None:
        recorder.finish(status, solution, stats)
    return stats
