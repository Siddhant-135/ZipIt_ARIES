"""03 - Lookahead walker.

In plain English: 02 (real walking distance to the next number), but also
look one number further: add the walk from the next number to the one after
it. A move that reaches n+1 from the "wrong side" (so the way on to n+2 is
long or blocked) looks worse. If either walk is impossible, the state is dead.
No other safety checks.
"""

from helpers import CostFunction, bfs_next_to_after, bfs_to_next


class Cost(CostFunction):
    name = "lookahead_walker"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        walk, after = bfs_to_next(state), bfs_next_to_after(state)
        if walk is None or after is None:
            return n ** 3
        return state.numbers_left * 2 * n + walk + after
