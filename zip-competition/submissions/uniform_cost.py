"""Second example: pure uniform-cost search (cost = path length so far).

Every node at the same depth ties, so this one leans heavily on the
tie-breaker and is expected to hit the expansion limit on most boards.
"""


class Search:
    name = "uniform_cost"

    def cost(self, node, board):
        return node.depth

    def prune(self, node, board):
        return not board.unvisited_connected(node)
