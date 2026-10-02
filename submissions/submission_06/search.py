"""Guided checkpoint chain with connectivity / dead-end gates (submission_04) plus
BFS-first ordering (submission_05). Designed to solve 8×8 competition sets quickly.

Score layers (higher = expanded sooner):
  1. Reject disconnected leftovers or unvisited degree-1 traps (large negative).
  2. Penalize pocketed whites behind the snake.
  3. Dominate with shortest BFS walk to the next checkpoint through free cells.
  4. Fine-tune with −Manhattan, small +free_degree on the head among ties.
"""

from helpers import (
    bfs_distance,
    free_degree,
    next_checkpoint,
    next_manhattan,
    trapped_unvisited,
    unvisited_component_size,
)


def _dead_end_count(node, board) -> int:
    dead = 0
    for c in range(board.n):
        if node.is_visited(c) or c == board.goal:
            continue
        exits = free_degree(node, board, c)
        if node.head in board.adj[c]:
            exits += 1
        if exits <= 1:
            dead += 1
    return dead


class Score:
    name = "guided_chain_safe"

    def score(self, node, board):
        remaining = board.n - node.depth
        if unvisited_component_size(node, board) != remaining:
            return -1e15

        dead = _dead_end_count(node, board)
        if dead:
            return -1e12 - dead * 1_000_000

        pockets = trapped_unvisited(node, board)
        s = -pockets * 400_000

        target = next_checkpoint(node, board)
        if target is None:
            return s + node.depth * 2_000

        walk = bfs_distance(board, node.head, target, node)
        if walk is None:
            return -1e14

        s -= walk * 2_000_000
        s -= next_manhattan(node, board) * 10_000
        s += free_degree(node, board) * 80

        if walk == 1:
            s += 5_000_000
        return s
