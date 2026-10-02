from helpers import bfs_distance, next_checkpoint


class TieBreaker:
    name = "toward_next_checkpoint"

    def key(self, node, board):
        target = next_checkpoint(node, board)
        if target is None:
            i, j = board.rc(node.head)
            return (node.next_cp, node.depth, i, j)
        walk = bfs_distance(board, node.head, target, node)
        if walk is None:
            walk = 9999
        return (-walk, -board.manhattan(node.head, target), node.next_cp, node.depth)
