"""03 - Safe walker.

In plain English: 02 (walk the real distance to the next number), but first
ask "is this state already lost?". It is lost if
  - some empty cells are cut off from the head, or
  - some empty cell has only one way in/out (you could enter it but never leave), or
  - the next number can't be reached any more.
Lost states go to the very back, so the search drops them immediately instead
of discovering the problem hundreds of moves later. This one check is the
biggest single jump on the ladder.
"""

from helpers import CostFunction, bfs_to_next, is_hopeless


class Cost(CostFunction):
    name = "safe_walker"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 3
        return state.numbers_left * n + bfs_to_next(state)
