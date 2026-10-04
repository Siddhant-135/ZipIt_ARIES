"""16 - Kitchen sink.

In plain English: 15 (every "is it lost?" test, commit, fewest exits), and
then three soft preferences in order: fewer doors in the empty area, fewer
thin corridors, and a shorter two-segment walk (n+1, then n+2).
"""

from helpers import (CostFunction, articulation_cells, bfs_next_to_after, bfs_to_next,
                     corridor_cells, forced_moves, free_degree, head_splits_region, is_hopeless,
                     split_cells)


class Cost(CostFunction):
    name = "kitchen_sink"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        after = bfs_next_to_after(state)
        if (forced_moves(state) > 1 or is_hopeless(state) or head_splits_region(state)
                or split_cells(state) or after is None):
            return n ** 5
        return (state.numbers_left * 512 * n * n
                + state.cells_left * 512 * n
                + free_degree(state) * 64 * n
                + articulation_cells(state) * 8 * n
                + corridor_cells(state) * 2 * n
                + bfs_to_next(state) + after)
