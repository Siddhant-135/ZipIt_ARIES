"""07 - Chokepoint guard.

In plain English: 05, plus a door test. A "door" is an empty cell that is the
only link between parts of the empty area. The path goes through each cell
once, so one door can connect at most two parts: a door to three parts (or
the head itself splitting the area in two) means the state is lost.
"""

from helpers import CostFunction, bfs_to_next, head_splits_region, is_hopeless, split_cells


class Cost(CostFunction):
    name = "chokepoint_guard"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state) or head_splits_region(state) or split_cells(state):
            return n ** 3
        return state.numbers_left * n + bfs_to_next(state)
