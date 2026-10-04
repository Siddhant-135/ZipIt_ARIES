"""04 - Border sweeper.

In plain English: clear the outer edge first. Edge and corner cells have the
fewest ways in, so they are the easiest to strand; this one prefers states
with fewer empty edge cells, then walks to the next number. Only checks that
the next number is still reachable.
"""

from helpers import CostFunction, bfs_to_next, border_cells_left


class Cost(CostFunction):
    name = "border_sweeper"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        walk = bfs_to_next(state)
        if walk is None:
            return n ** 3
        return state.numbers_left * n * n + border_cells_left(state) * n + walk
