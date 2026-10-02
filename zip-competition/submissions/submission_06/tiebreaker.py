"""Among equal scores, expand nodes closer to the next checkpoint first."""

from helpers import bfs_distance, next_checkpoint


class TieBreaker:
    name = "toward_next_checkpoint"

    def key(self, node, board):
        target = next_checkpoint(node, board)
        if target is None:
            i, j = board.rc(node.head)
            return (node.depth, i, j)
        walk = bfs_distance(board, node.head, target, node)
        if walk is None:
            walk = 9999
        dist = board.manhattan(node.head, target)
        # Engine picks GREATER key; −walk / −dist so closer is better.
        return (-walk, -dist, node.depth)
