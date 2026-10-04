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

| Suite | Board | Numbers | Walls | Weight | Used by level |
| --- | --- | --- | --- | --- | --- |
| suite_6_8 | 6x6 | 8 | 0-3 | 1.0 | 1 |
| suite_6_4 | 6x6 | 4 | 0-3 | 1.5 | 1 |
| suite_7_10 | 7x7 | 10 | 0-4 | 2.0 | 2 |
| suite_7_6 | 7x7 | 6 | 0-4 | 3.0 | 2 |
| suite_8_12 | 8x8 | 12 | 0-6 | 3.5 | 2 |
| suite_8_8 | 8x8 | 8 | 0-6 | 4.0 | 3 |
| suite_9_9 | 9x9 | 9 | 0-7 | 5.0 | 3 |
| suite_9_6 | 9x9 | 6 | 0-7 | 6.0 | 3, 4 (locked) |
| suite_10_12 | 10x10 | 12 | 0-8 | 7.0 | 4, 5 (locked) |
| suite_10_8 | 10x10 | 8 | 0-8 | 8.0 | 4, 5 (locked) |
| suite_10_6 | 10x10 | 6 | 0-8 | 9.0 | 4, 5 (locked) |

Weights grow with difficulty and are used by `cli.py arena`'s weighted
ranking. The official ranking is by levels (`helpful_text/LEVELS.md`), which
pick suites and expansion caps directly. Bigger boards are harder, and for
the same size, **fewer numbers is harder**: numbers are signposts, and with
fewer of them the search has more freedom to go wrong.

What each tier separates (boards solved of 20 within 200k expansions;
details in `helpful_text/EVALUATION.md`):

| Tier | Suites | No dead-state check (01-04) | Dead-state check (05-10) | Warnsdorff family (11-16) |
| --- | --- | --- | --- | --- |
| Beginner | 6x6, 7_10 | 15-20 | 20 | 20 |
| Guard | 7_6, 8_12, 8_8 | 0-11 | 20 | 20 |
| Strong | 9_9, 9_6 | 0-1 | 15-20 | 16-20 |
| Frontier | 10x10 | 0 | 8-17 | 14-18 |

No sample solves every 10x10 board within 200k expansions: that's the
headroom the locked levels use.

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

To add a suite, add a line to `suites.json` (e.g. `{"n": 11, "k": 8, ...}`)
and run `generate --suites suite_11_8`. Regenerating replaces the folder, so
never regenerate a suite an open level uses during an event. 10x10 boards
take a few minutes per suite, mostly for the baseline timings
(`--skip-baselines` to skip them).
