"""09 - Body hugger (wall follower).

In plain English: drop lost states, keep extending the path, and prefer
moves where the head touches the path already drawn on as many sides as
possible, like keeping one hand on the wall in a maze. The path coils
tightly against itself and leaves no thin gaps.
"""

from helpers import CostFunction, body_contacts, bfs_to_next, is_hopeless


class Cost(CostFunction):
    name = "body_hugger"

    def cost(self, state):
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):
            return n ** 4
        return (state.numbers_left * 8 * n * n
                + state.cells_left * 8 * n
                - body_contacts(state) * n
                + bfs_to_next(state))
