"""Example competition submission.

Contract:
  class Search:
      def cost(self, node, board) -> number   # required, lower = expanded first
      def prune(self, node, board) -> bool    # optional, True = discard node

`node` fields: head (flat idx), parent, depth, next_cp, visited (bitmask), path.
`board` helpers: rc(idx) -> (i, j), manhattan(a, b), next_checkpoint_cell(node),
remaining(node), free_degree(node, cell), unvisited_connected(node),
dead_end_cells(node), adj[idx], n, width, height.
"""


class Search:
    name = "example_greedy_warnsdorff"

    def cost(self, node, board):
        target = board.next_checkpoint_cell(node)
        dist = board.manhattan(node.head, target) if target is not None else 0
        # Go deep first (fewest cells left), prefer tight cells (Warnsdorff),
        # then stay close to the next checkpoint.
        return board.remaining(node) * 100 + board.free_degree(node, node.head) * 10 + dist

    def prune(self, node, board):
        return not board.unvisited_connected(node) or board.dead_end_cells(node) > 0
