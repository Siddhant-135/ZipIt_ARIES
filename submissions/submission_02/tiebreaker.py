"""Default tie-breaker: greater row i, then greater column j."""


class TieBreaker:
    name = "greater_i_then_j"

    def key(self, node, board):
        i, j = board.rc(node.head)
        return (i, j)
