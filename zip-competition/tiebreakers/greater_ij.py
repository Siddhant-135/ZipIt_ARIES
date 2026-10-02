"""Default tie-breaker: among equal-cost nodes, expand the one whose snake head
has the greater row i; if equal, the greater column j.

The engine expands the node with the GREATER key first.
"""


class TieBreaker:
    name = "greater_i_then_j"

    def key(self, node, board):
        i, j = board.rc(node.head)
        return (i, j)
