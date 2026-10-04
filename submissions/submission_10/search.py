"""10 - Pocket filler.

In plain English: drop lost states, then "don't leave a mess behind": among
equally advanced states, prefer the one with the fewest empty cells close to
the head (within two steps). The path cleans up its neighbourhood before
moving on, instead of leaving pockets it must come back for.
"""

from helpers import CostFunction, bfs_to_next, is_hopeless, local_free


class Cost(CostFunction):
    name = "pocket_filler"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 16 * n * n
                + state.cells_left * 16 * n
                + local_free(state) * n
                + bfs_to_next(state))
