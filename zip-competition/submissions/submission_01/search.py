"""Manhattan to the next checkpoint. Higher score = closer to that cell."""

from helpers import next_manhattan


class Score:
    name = "next_manhattan"

    def score(self, node, board):
        # Expand nodes nearer the next required number first.
        return -next_manhattan(node, board)
