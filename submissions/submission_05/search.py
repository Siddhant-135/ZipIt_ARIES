"""05 - Forced-move Warnsdorff.

In plain English: 04, plus one more way to spot a lost state early. Look at
the empty cells right next to the head: a cell with only ONE other empty
neighbour must be entered on the very next move, or it can never be passed
through. One such cell means the next move is forced; TWO means the state is
lost (you can't enter both), even though nothing is cut off yet. Those
states go to the back with the other lost ones.
"""

from helpers import CostFunction, bfs_to_next, forced_moves, free_degree, is_hopeless


class Cost(CostFunction):
    name = "forced_warnsdorff"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if forced_moves(state) > 1 or is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 8 * n * n
                + state.cells_left * 8 * n
                + free_degree(state) * n
                + bfs_to_next(state))
