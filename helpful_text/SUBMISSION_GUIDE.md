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

## The sample ladder

Each one adds one idea to the previous one, and each one needs fewer
expansions than the one below it on almost every board (measured on 350
boards, see `helpful_text/EVALUATION.md`).

| # | Name | Adds |
| --- | --- | --- |
| 01 | manhattan_starter | numbers left + straight-line distance to the next number |
| 02 | bfs_walker | real walking distance (BFS) instead of straight line; dead if next number unreachable |
| 03 | safe_walker | drops lost states (cut-off cells, dead-end cells) immediately |
| 04 | warnsdorff_walker | more cells filled first, then fewest exits from the head (fills corners first) |
| 05 | forced_warnsdorff | also drops states where two neighbours of the head each need the next move |

Things that were tried and did **not** help (good to know before you try
them): a chessboard-colour parity test (it can never fail: every step
changes colour, so the colour balance is fixed by the depth); "more cells
filled is better" on its own or on top of 03 (a coin flip board by board:
it only pays off together with the fewest-exits rule); corridor / border /
bounding-box penalties; detour penalties.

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
python3 cli.py check submission_06                       # does it follow the contract?
python3 cli.py arena --submissions submission_05,submission_06 --suites suite_6_4,suite_8_8
python3 cli.py record submission_06 board_06 --suite suite_8_8    # watch it think
python3 cli.py visualise
```
