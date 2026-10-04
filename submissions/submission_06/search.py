"""06 - Segment guard.

In plain English: 05, but also check the NEXT segment: the number after the
next one must still be reachable from the next one (n+1 -> n+2). Score by
the whole two-segment walk, so the head approaches n+1 from the side that
keeps the way to n+2 open.
"""

from helpers import CostFunction, bfs_next_to_after, bfs_to_next, is_hopeless


class Cost(CostFunction):
    name = "segment_guard"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        after = bfs_next_to_after(state)
        if is_hopeless(state) or after is None:
            return n ** 3
        return state.numbers_left * 2 * n + bfs_to_next(state) + after
