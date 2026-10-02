"""Fail-fast checkpoint chaser: stay on BFS-shortest route to the next label, heavily
reward collecting numbers, penalize wall pockets and rectangular cavities.

Higher score = expanded sooner. Tends to push until the path breaks rather than
stop early on a weak partial score.
"""

from helpers import (
    bfs_distance,
    free_degree,
    next_checkpoint,
    next_manhattan,
    trapped_unvisited,
    unvisited_component_size,
)


def _dead_end_count(node, board) -> int:
    dead = 0
    for c in range(board.n):
        if node.is_visited(c) or c == board.goal:
            continue
        exits = free_degree(node, board, c)
        if node.head in board.adj[c]:
            exits += 1
        if exits <= 1:
            dead += 1
    return dead


def _reachable_unvisited(node, board) -> set[int]:
    stack = [node.head]
    seen = node.visited
    reach = set()
    while stack:
        c = stack.pop()
        for d in board.adj[c]:
            if not (seen >> d) & 1:
                seen |= 1 << d
                reach.add(d)
                stack.append(d)
    return reach


def _wall_strip_unvisited(node, board) -> int:
    """Unvisited edge cells cut off from the head (left against the border)."""
    reach = _reachable_unvisited(node, board)
    h, w = board.height, board.width
    n = 0
    for c in range(board.n):
        if node.is_visited(c):
            continue
        i, j = board.rc(c)
        on_edge = i == 0 or j == 0 or i == h - 1 or j == w - 1
        if on_edge and c not in reach:
            n += 1
    return n


def _rectangle_cavity_unvisited(node, board) -> int:
    """Unvisited cells boxed in on 3+ sides by visited cells, walls, or the border."""
    h, w = board.height, board.width
    n = 0
    for c in range(board.n):
        if node.is_visited(c) or c == board.goal:
            continue
        i, j = board.rc(c)
        blocked = 0
        for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ni, nj = i + di, j + dj
            if ni < 0 or nj < 0 or ni >= h or nj >= w:
                blocked += 1
                continue
            nb = board.idx(ni, nj)
            if node.is_visited(nb):
                blocked += 1
                continue
            if nb not in board.adj[c]:
                blocked += 1
        if blocked >= 3:
            n += 1
    return n


class Score:
    name = "bfs_chase_failfast"

    def prune(self, node, board):
        """Hard-drop disconnected or dead-end states before they enter the frontier."""
        remaining = board.n - node.depth
        if unvisited_component_size(node, board) != remaining:
            return True
        if _dead_end_count(node, board):
            return True
        target = next_checkpoint(node, board)
        if target is not None and bfs_distance(board, node.head, target, node) is None:
            return True
        return False

    def score(self, node, board):
        pockets = trapped_unvisited(node, board)
        wall_strip = _wall_strip_unvisited(node, board)
        cavities = _rectangle_cavity_unvisited(node, board)

        s = (
            -pockets * 500_000
            - wall_strip * 250_000
            - cavities * 200_000
        )

        target = next_checkpoint(node, board)
        if target is None:
            return s + node.depth * 10_000

        walk = bfs_distance(board, node.head, target, node)

        # Shortest walk to the next number dominates everything else.
        s -= walk * 5_000_000
        s -= next_manhattan(node, board) * 15_000

        # On-path vs deviation from a BFS-shortest route (parent → child).
        if node.parent is not None:
            prev = bfs_distance(board, node.parent.head, target, node.parent)
            if prev is not None:
                if walk == prev - 1:
                    s += 2_500_000
                elif walk > prev - 1:
                    s -= (walk - (prev - 1)) * 1_500_000

        # Huge reward for sequential checkpoint progress (fail-fast gang).
        s += (node.next_cp - 1) * 8_000_000
        cp = board.cp_number.get(node.head)
        if cp is not None and cp == node.next_cp - 1:
            s += 12_000_000
        if walk == 1:
            s += 8_000_000
        if walk == 0 and cp is not None:
            s += 15_000_000

        return s
