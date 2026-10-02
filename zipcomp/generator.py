"""Puzzle generator: a puzzle is a partially erased Hamiltonian path.

1. Build a Hamiltonian path with randomized Warnsdorff DFS (always step to the
   unvisited neighbour with the fewest onward moves, backtrack when stuck).
   If that fails within the attempt/step budget, fall back to the zigzag
   "snake" path, which always exists.
2. Keep checkpoints 1 and N at the path ends and place N-2 more at random,
   minimum-spaced positions along it.
3. Optionally add walls on grid edges the hidden path never crosses, so every
   board stays solvable.

Adapted from zip-puzzle-game (MIT); see THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import random
import time

from .game import DIRECTIONS, Board


def snake_path(width: int, height: int) -> list[tuple[int, int]]:
    """Zigzag path: row 0 left-to-right, row 1 right-to-left, and so on."""
    return [(i, j if i % 2 == 0 else width - 1 - j) for i in range(height) for j in range(width)]


def hamiltonian_path(width: int, height: int, rng: random.Random, max_tries: int = 100,
                     timeout: float = 5.0) -> list[tuple[int, int]]:
    n = width * height
    deadline = time.perf_counter() + timeout

    def nbrs(c, visited):
        i, j = c
        out = []
        for di, dj in DIRECTIONS:
            ni, nj = i + di, j + dj
            if 0 <= ni < height and 0 <= nj < width and (ni, nj) not in visited:
                out.append((ni, nj))
        return out

    for _ in range(max_tries):
        if time.perf_counter() > deadline:
            break
        start = (rng.randrange(height), rng.randrange(width))
        path, visited = [start], {start}
        budget = [100_000]

        def dfs(c):
            budget[0] -= 1
            if budget[0] < 0:
                return False
            if len(path) == n:
                return True
            cand = nbrs(c, visited)
            rng.shuffle(cand)
            cand.sort(key=lambda x: len(nbrs(x, visited)))
            for nx in cand:
                path.append(nx)
                visited.add(nx)
                if dfs(nx):
                    return True
                path.pop()
                visited.discard(nx)
            return False

        if dfs(start):
            return path
    return snake_path(width, height)


def select_checkpoints(path: list, num_checkpoints: int, rng: random.Random) -> list:
    length = len(path)
    cps = [path[0]]
    min_spacing = length // (num_checkpoints + 1)
    cur = 0
    for k in range(1, num_checkpoints - 1):
        lo = cur + min_spacing
        hi = min(length - (num_checkpoints - k) * min_spacing, length - 2)
        cur = lo + rng.randrange(max(hi - lo + 1, 1))
        cps.append(path[cur])
    cps.append(path[-1])
    return cps


def random_walls(path: list, width: int, height: int, num_walls: int, rng: random.Random) -> list:
    used = {frozenset((a, b)) for a, b in zip(path, path[1:])}
    edges = []
    for i in range(height):
        for j in range(width):
            if j + 1 < width:
                edges.append(((i, j), (i, j + 1)))
            if i + 1 < height:
                edges.append(((i, j), (i + 1, j)))
    free = [e for e in edges if frozenset(e) not in used]
    rng.shuffle(free)
    return free[:num_walls]


def generate_board(seed: int, width: int = 7, height: int = 7, num_checkpoints: int = 8,
                   num_walls: int = 0, board_id: str = "") -> tuple[Board, list]:
    rng = random.Random(seed)
    path = hamiltonian_path(width, height, rng)
    cps = select_checkpoints(path, num_checkpoints, rng)
    walls = random_walls(path, width, height, num_walls, rng)
    return Board(width, height, cps, walls, board_id), path
