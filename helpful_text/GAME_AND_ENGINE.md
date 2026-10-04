# Game rules, engine, and why the search is complete

## Rules (`zipcomp/game.py`)

- N x N grid, some numbered cells 1..K, optional walls between neighbouring cells.
- The path starts on 1, moves one cell up/down/left/right at a time, never
  through a wall and never onto a cell it has already used.
- Numbers must be reached in order: you may not step on k+1 before k.
- The path must fill every cell exactly once and end on K.

## Engine (`zipcomp/engine.py`)

Best-first search on your `cost`:

1. Pop the state with the lowest cost (ties: newest first; or the
   `tiebreak` hook if enabled).
2. If it is solved, stop.
3. Generate every legal next move, ask `cost` for each, push them.

Budgets come from `config/engine.json` (`max_expansions`, and `time_limit`, which is only a
120 s safety timeout). The leaderboard uses the per-level expansion caps in `config/levels.json`.
`prune` and `tiebreak` are switched off there.

## Completeness (no repeated states)

- A state is (set of visited cells, head). The next number is implied by the
  visited set, because numbers can only be collected in order, so this pair
  is the whole state.
- The engine keeps a closed set and never expands a state twice.
- The rules never generate a move onto a visited cell, a number out of order,
  or the last number before every other cell is filled.
- The state space is finite.

So with prune off, the search finds a solution whenever one exists, given
enough budget. Submissions don't need to track anything.

`python3 cli.py check --game --suite suite_6_8` checks this on every board:
random legal walks never break a rule; along each board's known solution no
safety helper ever wrongly declares the state lost; a constant-cost search
solves every board without repeating a state; the contract validator rejects
12 broken submissions and accepts the template.

## Metrics

| Metric | Meaning |
| --- | --- |
| `expansions` | states taken off the queue and extended |
| `generated` | children put on the queue |
| `backtracks` | expansions that didn't continue the previous path (the search jumped to another branch) |
| `backtrack_cells` | total path cells undone by those jumps. Undoing 1 cell is cheap and local; undoing 30 means the search went down a long wrong path |
| `dead_ends` | expansions with no legal move |
| `tiebreaks` | pops where the best cost was shared with the next state in the queue |
| `duplicates` | popped states that had already been expanded via another path |
| `pruned` | states dropped by `prune` (0 while prune is off) |

For a strong, committed submission, `backtrack_cells` is close to
`backtracks`: almost every jump undoes one cell. Weak ones undo far more per
jump. Compare both columns in `arena/output/`.

## Baselines

`zipcomp/baselines.py` has two plain depth-first solvers used as speed
references in the arena CSV: `snake` (no heuristic) and `snake_feedback`
(Warnsdorff order + connectivity cuts). They are timed once per board when a
suite is generated and cached in `testcases/suite_N_K/baselines.json`.
