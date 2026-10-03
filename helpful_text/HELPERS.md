# State and helpers reference

Cells are always `(row, col)` tuples, with `(0, 0)` the top-left corner.

## `state` (read-only, `zipcomp/state.py`)

A state is fully described by which cells are visited plus where the head is.
It deliberately has no parent and no move history, so two paths that end in
the same situation always get the same cost.

| Field | Meaning |
| --- | --- |
| `state.head` | cell the path currently ends on |
| `state.cells_visited`, `state.cells_left` | cells filled / still empty |
| `state.last_number` | highest number reached (1 at the start) |
| `state.next_number` | number to reach next, `None` once the last one is reached |
| `state.numbers_left` | numbers not reached yet (0 when solved) |
| `state.on_number` | head is standing on a number (always `last_number`) |
| `state.is_solved` | every cell filled, ended on the last number |
| `state.rows`, `state.cols`, `state.n_cells`, `state.n_numbers` | board facts |
| `state.is_visited(cell)` | is that cell part of the path |
| `state.number_at(cell)` | number printed on the cell, or `None` |
| `state.cell_of(k)` | where number `k` is |
| `state.neighbours(cell)` | adjacent cells not separated by a wall (visited or not) |

## Helpers (`from helpers import ...`)

The ones in bold are used by the sample ladder; the rest are there to experiment with.

### Distances

| Helper | Returns |
| --- | --- |
| `manhattan(a, b)` | straight-line grid distance between two cells |
| `manhattan_to_number(state, k)` | head to number `k`, straight line |
| **`manhattan_to_next(state, ahead=0)`** | head to the next number (`ahead=1`: the number after, n+2); 0 if none |
| **`bfs_to_next(state)`** | real shortest walk to the next number through empty cells, avoiding walls and numbers you can't touch yet. `None` = unreachable (the state is dead) |
| `detour(state)` | `bfs_to_next - manhattan_to_next`: how much the path or walls are in the way |
| `next_gap(state)` | straight-line distance from the next number to the one after it (how far you'll travel next) |

### Progress

| Helper | Returns |
| --- | --- |
| `last_number_cell(state)` | where the latest number reached is |
| `cells_per_number(state)` | empty cells per number still to reach (how much "filling" each segment needs) |

### Neighbourhood

| Helper | Returns |
| --- | --- |
| `unvisited_neighbours(state, cell=None)` | empty neighbours of a cell (default: head) |
| **`free_degree(state, cell=None)`** | how many of them (0-4). Low = tight spot. Warnsdorff's rule: go where this is smallest |
| `on_border(state, cell=None)` | is the cell on the outer edge |

### Safety: can this state still be finished?

All of these are *necessary* conditions: if they fail, the state is certainly
lost; if they pass, it may still be lost.

| Helper | Lost when |
| --- | --- |
| **`is_hopeless(state)`** | any of: cut-off cells, dead-end cells, next number unreachable |
| `cut_off_cells(state)` | > 0: some empty cells can't be reached from the head |
| `components(state)` | > 1: the empty cells have split into separate regions |
| `dead_end_cells(state)` | > 0: an empty cell (not the last number) has only one way in/out |
| `forced_moves(state)` | > 1: two empty cells next to the head each need to be entered right now (1 = the next move is forced) |
| `reachable_cells(state)` | (count) empty cells reachable from the head |

### Shape extras

| Helper | Returns |
| --- | --- |
| `corridor_cells(state)` | empty cells with exactly two empty neighbours (forced passages; many = fragile) |
| `border_cells_left(state)` | empty cells on the outer edge (edges are easy to strand) |
| `cells_in_box(state)` | empty cells inside the rectangle between head and next number (what a straight run would skip past) |

## Cost of calling helpers

Helpers that scan the board (`bfs_to_next`, `reachable_cells`, `components`,
`dead_end_cells`, `corridor_cells`, `border_cells_left`) are
O(cells) and cached per state, so calling them twice in one `cost` is free,
but every extra scan you add slows every expansion. The arena reports time,
so it shows whether a heuristic earns its cost.
