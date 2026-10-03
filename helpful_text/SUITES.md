# Test suites

A suite is `testcases/suite_N_K/`: **every** board in it is N x N with exactly K
numbers. All suites are listed in one file, `testcases/suites.json`:

```json
{"n": 8, "k": 8, "walls": [0, 6], "seed": 80008, "weight": 5.0}
```

| Field | Meaning |
| --- | --- |
| `n`, `k` | grid size and number count; the folder name is `suite_{n}_{k}` |
| `walls` | each board gets a random wall count in this range |
| `seed` | makes the suite reproducible |
| `weight` | how much the suite counts in the arena's overall ranking |

`boards_per_suite` (10) and the baseline timing budget are at the top of the file.

## Current suites

| Suite | Board | Numbers | Walls | Weight |
| --- | --- | --- | --- | --- |
| suite_6_8 | 6x6 | 8 | 0-3 | 1.0 |
| suite_6_4 | 6x6 | 4 | 0-3 | 1.5 |
| suite_7_10 | 7x7 | 10 | 0-4 | 2.0 |
| suite_7_6 | 7x7 | 6 | 0-4 | 3.0 |
| suite_8_12 | 8x8 | 12 | 0-6 | 4.0 |
| suite_8_8 | 8x8 | 8 | 0-6 | 5.0 |
| suite_9_6 | 9x9 | 6 | 0-7 | 6.0 |

Weights grow with difficulty. Bigger boards are harder, and for the same size,
**fewer numbers is harder**: numbers are signposts, and with fewer of them
the search has more freedom to go wrong.

Each tier separates a different part of the field (details and numbers in
`helpful_text/EVALUATION.md`):

- **6x6 and suite_7_10** separate the beginner heuristics (01-02): without a
  dead-state check they still solve most of these, just slowly.
- **suite_7_6, the 8x8 suites** are where a dead-state check becomes
  mandatory; strong heuristics still need real search on the hard boards.
- **suite_9_6** is headroom: even the best sample fails some boards, so a
  better idea can win on boards solved, not just on milliseconds.

## How boards are made (`zipcomp/generator.py`)

1. Draw a random Hamiltonian path over the whole grid (randomised Warnsdorff
   walk; zigzag fallback).
2. Put 1 and K on its ends, and K-2 more numbers at spaced positions along it.
3. Add walls only on edges the path never crosses.

So every board is solvable, and its known solution is stored as
`reference_solution` in `boards.json`. That is used by the self-check, never by
submissions.

## Commands

```bash
python3 cli.py generate                         # rebuild every suite in suites.json
python3 cli.py generate --suites suite_8_8      # just one
python3 cli.py generate --skip-baselines        # faster, no baseline timing
python3 cli.py list                             # suites with weights, submissions
```

To add a level, add a line to `suites.json` (e.g. `{"n": 9, "k": 10, ...}`)
and run `generate --suites suite_9_10`. Regenerating replaces the folder.
