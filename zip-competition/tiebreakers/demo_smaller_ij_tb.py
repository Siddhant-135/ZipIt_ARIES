class TieBreaker:
    name='smaller_i_then_j'
    def key(self, node, board):
        i, j = board.rc(node.head)
        return (-i, -j)
