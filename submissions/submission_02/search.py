"""02 - BFS walker.

In plain English: same as the starter, but measure the REAL walking distance
to the next number (around walls, around the path already drawn, and around
numbers you are not allowed to touch yet). If the next number can no longer
be reached at all, this state is dead: push it to the very back.

Weakness: it still happily wanders sideways, and it only notices trouble
when the next number itself gets walled off.
"""

from helpers import CostFunction, bfs_to_next


class Cost(CostFunction):
    name = "bfs_walker"

    def cost(self, state):
        n = state.n_cells
        walk = bfs_to_next(state)
        if state.is_solved:
            return 0
        if walk is None:
            return n ** 3
        return state.numbers_left * n + walk
