"""11 - Warnsdorff walker.

In plain English: 05 (drop lost states), plus two priorities borrowed from
the knight's tour:
  - more cells filled is better (commit to the path you are on), and
  - among moves that fill equally much, go where the head has the FEWEST
    free neighbours (Warnsdorff's rule). Squeezing into tight spots first
    makes the path hug walls, edges and its own body, so awkward corners get
    filled before they are stranded.
The walk to the next number only breaks the remaining ties.
"""

from helpers import CostFunction, bfs_to_next, free_degree, is_hopeless


class Cost(CostFunction):
    name = "warnsdorff_walker"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 8 * n * n
                + state.cells_left * 8 * n
                + free_degree(state) * n
                + bfs_to_next(state))
