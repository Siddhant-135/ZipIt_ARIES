"""Large negative score for disconnected leftovers or obvious dead-end cells."""

from helpers import free_degree, next_manhattan, unvisited_component_size


class Score:
    name = "connectivity_deadend_penalty"

    def score(self, node, board):
        remaining = board.n - node.depth
        if unvisited_component_size(node, board) != remaining:
            return -1e12
        dead = 0
        for c in range(board.n):
            if node.is_visited(c) or c == board.goal:
                continue
            exits = free_degree(node, board, c)
            if node.head in board.adj[c]:
                exits += 1
            if exits <= 1:
                dead += 1
        if dead:
            return -1e9 - dead
        return -next_manhattan(node, board)
