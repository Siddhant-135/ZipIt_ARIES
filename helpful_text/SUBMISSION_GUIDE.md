# Submission guide

A submission is one folder, `submissions/submission_NN/`, containing **one file**,
`search.py`, containing **one class**. The engine does the searching; you only
decide which partial path looks most promising.

## Template

```python
"""In plain English: what this does and why."""

from helpers import CostFunction, bfs_to_next, is_hopeless


class Cost(CostFunction):
    name = "my_team"

    def cost(self, state):                    # lower = explored first
        n = state.n_cells
        if state.is_solved:
            return 0
        if is_hopeless(state):                # provably stuck: send to the back
            return n ** 4
        return (state.numbers_left * n * n    # 1. fewer numbers left
                + state.cells_left * n        # 2. more cells filled
                + bfs_to_next(state))         # 3. closer to the next number
```

`state` is described in [HELPERS.md](HELPERS.md), along with every helper you may import.

## How the search uses your cost

- Every time the path can be extended, the engine creates the new state and
  asks your `cost` for a number.
- It always continues from the state with the **lowest** cost anywhere on the
  frontier, not just among the latest moves. A high cost doesn't delete a state; it
  just goes to the back of the queue.
- Equal costs: the newest state goes first (so ties behave depth-first).
- The cost is **per state**, not added up along the path.

## The one rule that matters: progress must beat distance

The moment you collect number k, "distance to the next number" switches to
k+1 and usually jumps **up**. If collecting a number isn't worth more than any
possible distance, the search hovers next to a number and refuses to step on
it. Always weight `numbers_left` by at least `n_cells` (the longest possible
walk), as all the sample submissions do.

The usual layering, strongest term first:

| Layer | Typical term | Why |
| --- | --- | --- |
| Dead or alive | `if is_hopeless(state): return n ** 4` | stop exploring states that can't be finished |
| Numbers | `numbers_left * n * n` | always step onto the next number |
| Cells | `cells_left * n` | keep extending the current path (commit) |
| Shape / distance | `bfs_to_next`, `free_degree`, ... | choose between equally-advanced moves |

Make each layer's weight bigger than everything below it can add up to, or the
layers mix.

## The samples

Sixteen samples, folder order roughly by complexity. Each one is a single
idea on top of a simpler sample, so they double as a catalogue of what to try.
"Level" is the highest launch level it clears ([LEVELS.md](LEVELS.md)).

| # | Name | Idea | Key helpers | Level |
| --- | --- | --- | --- | ---: |
| 01 | manhattan_starter | numbers left + straight-line distance | `manhattan_to_next` | 0 |
| 02 | bfs_walker | real walking distance; dead if next number unreachable | `bfs_to_next` | 1 |
| 03 | lookahead_walker | 02 + walk on to the number after next (n+1 -> n+2) | `bfs_next_to_after` | 1 |
| 04 | border_sweeper | clear the outer edge first | `border_cells_left` | 1 |
| 05 | safe_walker | 02 + drop lost states (cut-off / dead-end cells) | `is_hopeless` | 2 |
| 06 | segment_guard | 05 + the n+1 -> n+2 segment must stay open | `bfs_next_to_after` | 2 |
| 07 | chokepoint_guard | 05 + a door to 3 areas, or the head splitting the area, is fatal | `split_cells`, `head_splits_region` | 2 |
| 08 | pacer | lost-state check + keep an even pace of cells vs numbers | `pace_error` | 2 |
| 09 | body_hugger | lost-state check + hug the path already drawn (wall follower) | `body_contacts` | 2 |
| 10 | pocket_filler | lost-state check + clean up empty cells near the head before moving on | `local_free` | 2 |
| 11 | warnsdorff_walker | 05 + commit (more cells filled) + fewest exits first | `free_degree` | 3 |
| 12 | edge_warnsdorff | 11 + empty edge cells first | `border_cells_left` | 3 |
| 13 | corridor_warnsdorff | 11 + avoid leaving thin corridors | `corridor_cells` | 2 |
| 14 | forced_warnsdorff | 11 + two forced neighbours = lost | `forced_moves` | 3 |
| 15 | full_gate_warnsdorff | 14 + every lost-state test (doors, head split, next segment) | all the safety helpers | 3 |
| 16 | kitchen_sink | 15 + fewer doors, fewer corridors, two-segment walk | everything | 3 |

What the measurements say (220 boards: 11 suites x 20, [EVALUATION.md](EVALUATION.md)):
- The biggest single jump is **any** dead-state check (01-04 vs 05+).
- Warnsdorff's "fewest exits first" is the next big one (11+).
- 15 never needs more expansions than 14 on any board measured. More exact
  lost-state tests are pure gain in expansions (they cost some time).
- Several ideas are **specialists**: 10 (pocket filler) and 13 (corridors)
  solve as many suite_10_6 boards as 16 (17-18 of 20) but miss level 3 on
  9x9; 12 (edges) needs the fewest expansions on suite_9_6 (typical board);
  16 solves the most hard boards overall but spends time on its extra
  measurements.

Tried and dropped: a chessboard-colour parity test (it can never fail along
the search: every step changes colour); a "door count" penalty on top of 11
(changed almost nothing); the region-split test on its own (07 does it and
more).

## Optional hooks (switched off)

Both live on the same `Cost` class and are ignored unless turned on in
`config/engine.json`:

```python
def prune(self, state):      # True = never put this state in the queue
    return is_hopeless(state)

def tiebreak(self, state):   # equal cost: smaller tuple goes first
    return (bfs_to_next(state) or 0,)
```

## What gets a submission rejected

Checked by `python3 cli.py check` and automatically before `arena` / `record`
/ `rank` run anything:

- any `.py` file in the folder other than `search.py`;
- not exactly one class, top-level, named `Cost`, subclassing `CostFunction`, with a non-empty `name`;
- `cost` / `prune` / `tiebreak` not declared exactly as `(self, state)`;
- imports other than `helpers`, `math`, `__future__`;
- touching private attributes (`state._...`) or using `getattr`, `eval`, `exec`, `open`, ...;
- on a small smoke-test board: `cost` doesn't return a finite int/float, or gives
  different answers for the same state; `prune` doesn't return a bool;
  `tiebreak` doesn't return a tuple of numbers.

Non-finite costs (NaN, inf) are also rejected while the search runs.

## Workflow

```bash
python3 cli.py check submission_17                       # does it follow the contract?
python3 cli.py leaderboard --submissions submission_17                # which level? how fast?
python3 cli.py arena --submissions submission_15,submission_17 --suites suite_8_8,suite_9_6
python3 cli.py record submission_17 board_06 --suite suite_8_8    # watch it think
python3 cli.py visualise
```
