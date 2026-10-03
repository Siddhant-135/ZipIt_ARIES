"""Measurement primitives for ``cost(state)``. Intentionally not a Zip solver.

Every function takes the read-only ``State`` the engine hands to ``cost`` and
answers one question. Combining them (weights, bonuses, if/else) is the
submission. Cells are ``(row, col)`` tuples. Anything that needs a BFS or a
flood fill is cached on the state, so calling it twice is free.

Full reference with examples: helpful_text/HELPERS.md
"""

from __future__ import annotations

from collections import deque


def _cached(state, key, fn):
    cache = state._cache
    if key not in cache:
        cache[key] = fn()
    return cache[key]


# ---- distances ----------------------------------------------------------------
def manhattan(a: tuple[int, int], b: tuple[int, int]) -> int:
    """Grid distance between two cells, ignoring walls and visited cells."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def manhattan_to_number(state, number: int) -> int:
    """Manhattan distance from the head to the cell carrying ``number``."""
    return manhattan(state.head, state.cell_of(number))


def manhattan_to_next(state, ahead: int = 0) -> int:
    """Manhattan distance from the head to number ``next_number + ahead``.

    ``ahead=0`` is the next number (n+1), ``ahead=1`` the one after (n+2).
    Returns 0 if that number does not exist.
    """
    nxt = state.next_number
    if nxt is None or nxt + ahead > state.n_numbers:
        return 0
    return manhattan_to_number(state, nxt + ahead)


def bfs_to_next(state) -> int | None:
    """Shortest walk from the head to the next number through unvisited cells.

    Respects walls and treats every other unreached number as blocked (you may
    not step on it yet). 0 if there is no next number, None if it can no
    longer be reached.
    """
    def run():
        b, node = state._board, state._node
        if node.next_cp > b.num_checkpoints:
            return 0
        target = b.cp_idx[node.next_cp - 1]
        blocked = node.visited
        for c in b.cp_idx[node.next_cp:]:
            blocked |= 1 << c
        q = deque([(node.head, 0)])
        seen = blocked | (1 << node.head)
        while q:
            c, dist = q.popleft()
            for d in b.adj[c]:
                if d == target:
                    return dist + 1
                if not (seen >> d) & 1:
                    seen |= 1 << d
                    q.append((d, dist + 1))
        return None
    return _cached(state, "bfs_to_next", run)


def detour(state) -> int:
    """Extra steps the real walk needs over the straight line (BFS - Manhattan).

    0 = a straight route is open; large = walls or your own path are in the way.
    Returns 0 if the next number is unreachable (check ``bfs_to_next`` for that).
    """
    walk = bfs_to_next(state)
    return 0 if walk is None else walk - manhattan_to_next(state)


def next_gap(state) -> int:
    """Manhattan distance from the next number to the one after it (n+1 -> n+2).

    Tells you how far you will have to travel right after collecting the next
    number. 0 if there is no number after the next.
    """
    nxt = state.next_number
    if nxt is None or nxt + 1 > state.n_numbers:
        return 0
    return manhattan(state.cell_of(nxt), state.cell_of(nxt + 1))


# ---- progress -------------------------------------------------------------------
def last_number_cell(state) -> tuple[int, int]:
    """Cell of the latest number reached (``state.last_number``)."""
    return state.cell_of(state.last_number)


def cells_per_number(state) -> float:
    """Free cells still to fill per number still to reach (slack per segment)."""
    return state.cells_left / max(1, state.numbers_left)


# ---- neighbourhood ----------------------------------------------------------------
def _free(state, idx: int) -> list[int]:
    b, visited = state._board, state._node.visited
    return [d for d in b.adj[idx] if not (visited >> d) & 1]


def _idx(state, cell) -> int:
    return state._node.head if cell is None else state._board.idx(*cell)


def unvisited_neighbours(state, cell=None) -> list[tuple[int, int]]:
    """Unvisited neighbours of ``cell`` (default: head), walls respected."""
    return [state._board.rc(d) for d in _free(state, _idx(state, cell))]


def free_degree(state, cell=None) -> int:
    """Number of unvisited neighbours of ``cell`` (default: head). Warnsdorff degree."""
    return len(_free(state, _idx(state, cell)))


# ---- safety: is the rest still solvable? ---------------------------------------------
def reachable_cells(state) -> int:
    """Unvisited cells reachable from the head through unvisited cells."""
    def run():
        b, node = state._board, state._node
        stack = [node.head]
        seen = node.visited
        count = 0
        while stack:
            c = stack.pop()
            for d in b.adj[c]:
                if not (seen >> d) & 1:
                    seen |= 1 << d
                    count += 1
                    stack.append(d)
        return count
    return _cached(state, "reachable_cells", run)


def cut_off_cells(state) -> int:
    """Unvisited cells the head can no longer reach. Any > 0 means unsolvable."""
    return state.cells_left - reachable_cells(state)


def components(state) -> int:
    """Separate regions the unvisited cells fall into. More than 1 means unsolvable."""
    def run():
        b, node = state._board, state._node
        seen = node.visited
        count = 0
        for start in range(b.n):
            if (seen >> start) & 1:
                continue
            count += 1
            seen |= 1 << start
            stack = [start]
            while stack:
                c = stack.pop()
                for d in b.adj[c]:
                    if not (seen >> d) & 1:
                        seen |= 1 << d
                        stack.append(d)
        return count
    return _cached(state, "components", run)


def dead_end_cells(state) -> int:
    """Unvisited non-final cells with at most one way in/out (head counts as one).

    Such a cell can be entered but never left, so any > 0 means unsolvable.
    """
    def run():
        b, node = state._board, state._node
        dead = 0
        for c in range(b.n):
            if node.is_visited(c) or c == b.goal:
                continue
            exits = sum(1 for d in b.adj[c] if not node.is_visited(d) or d == node.head)
            if exits <= 1:
                dead += 1
        return dead
    return _cached(state, "dead_end_cells", run)


def corridor_cells(state) -> int:
    """Unvisited cells with exactly two unvisited neighbours: forced one-way passages.

    Not fatal, but many corridors means the remaining area is thin and fragile.
    """
    def run():
        b, node = state._board, state._node
        return sum(1 for c in range(b.n) if not node.is_visited(c)
                   and sum(1 for d in b.adj[c] if not node.is_visited(d)) == 2)
    return _cached(state, "corridor_cells", run)


def forced_moves(state) -> int:
    """Empty cells next to the head that must be entered on the very next move.

    Such a cell (not the last number) has exactly one other empty neighbour,
    so if the head walks away it can never be passed through. 1 = the move is
    forced; 2 or more = the state is lost.
    """
    def run():
        goal = state._board.goal
        return sum(1 for c in _free(state, state._node.head) if c != goal and len(_free(state, c)) == 1)
    return _cached(state, "forced_moves", run)


def is_hopeless(state) -> bool:
    """True if the state provably cannot be completed: a cell is cut off, a
    dead-end cell exists, or the next number is unreachable. Cheap necessary
    checks, not a full proof (see also ``forced_moves``)."""
    if state.is_solved:
        return False
    return cut_off_cells(state) > 0 or dead_end_cells(state) > 0 or bfs_to_next(state) is None


# ---- geometry extras ---------------------------------------------------------------
def on_border(state, cell=None) -> bool:
    """True if ``cell`` (default: head) is on the outer edge of the board."""
    r, c = state.head if cell is None else cell
    return r in (0, state.rows - 1) or c in (0, state.cols - 1)


def border_cells_left(state) -> int:
    """Unvisited cells on the outer edge. Edges are easy to strand, so clearing
    them early is a common strategy."""
    def run():
        return sum(1 for r in range(state.rows) for c in range(state.cols)
                   if (r in (0, state.rows - 1) or c in (0, state.cols - 1))
                   and not state.is_visited((r, c)))
    return _cached(state, "border_cells_left", run)


def cells_in_box(state) -> int:
    """Unvisited cells inside the rectangle spanned by the head and the next number.

    Roughly: how much you would skip past if you ran straight there.
    0 if there is no next number.
    """
    nxt = state.next_number
    if nxt is None:
        return 0
    (r1, c1), (r2, c2) = state.head, state.cell_of(nxt)
    return sum(1 for r in range(min(r1, r2), max(r1, r2) + 1)
               for c in range(min(c1, c2), max(c1, c2) + 1)
               if not state.is_visited((r, c)))
