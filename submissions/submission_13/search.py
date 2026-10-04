"""13 - Corridor-averse Warnsdorff.

In plain English: 11 (drop lost states, commit, fewest exits first), and
among those, prefer states that leave fewer thin corridors (empty cells with
exactly two empty neighbours). Corridors are one-way streets: too many of
them and the remaining area falls apart.
"""

from helpers import CostFunction, bfs_to_next, corridor_cells, free_degree, is_hopeless


class Cost(CostFunction):
    name = "corridor_warnsdorff"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 64 * n * n
                + state.cells_left * 64 * n
                + free_degree(state) * 8 * n
                + corridor_cells(state) * n
                + bfs_to_next(state))
