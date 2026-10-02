"""Next Manhattan plus a Warnsdorff-style low remaining-degree bonus."""

from helpers import free_degree, next_manhattan


class Score:
    name = "warnsdorff_degree_bonus"

    def score(self, node, board):
        # Prefer tight heads (few exits left) while still aiming at the next number.
        return -next_manhattan(node, board) * 10 - free_degree(node, board)
