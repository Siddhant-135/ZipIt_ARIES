"""01 - Manhattan starter.

In plain English: get to the next number. Every number still to collect
costs a whole board's worth (more than any distance), so stepping onto the
next number is always the best move; among the rest, prefer whichever cell
is closest to the next number in a straight line, ignoring walls and the
path already drawn.

Weakness: the straight-line distance lies around walls and around your own
path, and nothing stops it from boxing itself in.
"""

from helpers import CostFunction, manhattan_to_next


class Cost(CostFunction):
    name = "manhattan_starter"

    def cost(self, state):
        if state.is_solved:
            return 0
        return state.numbers_left * state.n_cells + manhattan_to_next(state)
