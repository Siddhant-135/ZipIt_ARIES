"""Sequential tracking via score: huge bonus for the next number collected."""

from helpers import next_manhattan


class Score:
    name = "sequential_checkpoint_bonus"

    def score(self, node, board):
        # Best-first on node scores (not a path sum). next_cp is how far the
        # ordered numbers have been collected; depth prefers filling cells.
        return node.next_cp * 1_000_000 + node.depth * 100 - next_manhattan(node, board)
