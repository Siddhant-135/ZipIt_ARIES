"""15 - Full-gate Warnsdorff.

In plain English: 14 (Warnsdorff + forced moves), with every "is it lost?"
test on the list: cut-off or dead-end cells, the next number unreachable,
two forced neighbours, the head splitting the empty area, a door to three
parts, or the segment after the next number blocked.
"""

from helpers import (CostFunction, bfs_next_to_after, bfs_to_next, forced_moves, free_degree,
                     head_splits_region, is_hopeless, split_cells)


class Cost(CostFunction):
    name = "full_gate_warnsdorff"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if (forced_moves(state) > 1 or is_hopeless(state) or head_splits_region(state)
                or split_cells(state) or bfs_next_to_after(state) is None):
            return n ** 4
        return (state.numbers_left * 8 * n * n
                + state.cells_left * 8 * n
                + free_degree(state) * n
                + bfs_to_next(state))
