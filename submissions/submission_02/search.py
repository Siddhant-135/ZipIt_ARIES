"""Next-checkpoint Manhattan plus gamma=0.5 discounted later checkpoints."""

from helpers import manhattan, next_checkpoint


class Score:
    name = "discounted_checkpoints"
    gamma = 0.5

    def score(self, node, board):
        total = 0.0
        weight = 1.0
        start_k = node.next_cp - 1
        if start_k < 0:
            start_k = 0
        for k in range(start_k, board.num_checkpoints):
            cell = board.cp_idx[k]
            if node.is_visited(cell):
                continue
            total += weight * manhattan(board, node.head, cell)
            weight *= self.gamma
        # Next checkpoint still dominates (weight 1); later ones fade.
        _ = next_checkpoint(node, board)
        return -total
