"""08 - Pacer.

In plain English: drop lost states, keep extending the path, and keep an
even pace: the share of cells filled should match the share of numbers
reached. Running far ahead (filling cells but not reaching numbers) or far
behind (rushing numbers, leaving cells) both cost extra.
"""

from helpers import CostFunction, bfs_to_next, is_hopeless, pace_error


class Cost(CostFunction):
    name = "pacer"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 8 * n * n
                + state.cells_left * 8 * n
                + abs(pace_error(state)) * 4 * n
                + bfs_to_next(state))
