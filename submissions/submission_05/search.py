"""Prefer the actual shortest walk to the next label, penalize pocketed whites.

Why older samples wandered instead of 1→2→3:
  * Plain ``-next_manhattan`` ties on whole "rings" around the target; the
    tie-breaker (greater i, j) picks the search order, not the straight chain.
  * ``depth * 100`` (old submission_05) beat manhattan and rewarded wandering.
  * ``-free_degree`` (submission_03) prefers tight corridors over open direct lines.

Here the dominant term is **negative BFS steps** to the next checkpoint through
still-free cells (walls respected). Pocketed unvisited cells (path curved around
them) get a heavy penalty via ``trapped_unvisited``.
"""

from helpers import bfs_distance, next_checkpoint, next_manhattan, trapped_unvisited


class Score:
    name = "direct_chain_pocket_penalty"

    def score(self, node, board):
        target = next_checkpoint(node, board)
        pockets = trapped_unvisited(node, board)

        # Any white square cut off by the snake so far is very bad.
        s = -pockets * 200_000

        if target is None:
            return s + node.depth * 100

        walk = bfs_distance(board, node.head, target, node)
        if walk is None:
            return s - 50_000_000

        # Shortest walk to the next number dominates (direct chain first).
        s -= walk * 500_000
        s -= next_manhattan(node, board) * 5_000

        if walk == 1:
            s += 2_000_000
        if walk == 0:
            s += 5_000_000

        return s
