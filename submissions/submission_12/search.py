"""12 - Edge-first Warnsdorff.

In plain English: 11, but before "fewest exits" it asks "how many edge cells
are still empty?": fewer is better. Edges first, then squeeze into the
tightest spot, then walk to the next number.
"""

from helpers import CostFunction, bfs_to_next, border_cells_left, free_degree, is_hopeless


class Cost(CostFunction):
    name = "edge_warnsdorff"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 64 * n * n
                + state.cells_left * 64 * n
                + border_cells_left(state) * 4 * n
                + free_degree(state) * n
                + bfs_to_next(state))
