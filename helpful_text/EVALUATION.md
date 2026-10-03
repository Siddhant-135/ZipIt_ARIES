# Is the difficulty right, and is the ladder reliable?

Reproduce with `python3 cli.py arena --stability` (full report in
`arena/output/stability.md`, raw rows in `stability.csv`). Numbers below:
7 suites x 50 boards (10 committed + 40 from fresh seeds) = 350 boards,
budget 200,000 expansions / 10 s per board. Clean timings come from
`python3 cli.py arena --runs 3`.

## Verdict

- **The ladder is monotone and it's not luck.** Each sample beats the one
  below it on expansions on 81-100% of the boards where they differ, with
  sign-test p < 1e-30 over 350 boards and p < 1e-5 on the 70 committed boards
  alone. Scored like a suite (10 boards each), the newer rung wins 124 of
  the 130 groups that aren't a tie; all 6 losses are 04 vs 03.
- **Difficulty is graded rather than flat**: each tier separates a different
  part of the field (table below). 9x9 leaves headroom: the best sample still
  fails 1 in 5 boards.
- **Time is a weaker signal than expansions.** It agrees with expansions
  when the search effort differs by about 2x or more, but small improvements
  (rung 05) are invisible on time because their extra checks cost about as
  much as they save.

## Difficulty: boards solved (of 50) and median expansions

| Suite | 01 | 02 | 03 | 04 | 05 | snake | snake_fb | 05 median exp. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| suite_6_8 | 50 | 50 | 50 | 50 | 50 | 50 | 50 | 37 |
| suite_6_4 | 31 | 43 | 50 | 50 | 50 | 33 | 50 | 40 |
| suite_7_10 | 37 | 46 | 50 | 50 | 50 | 38 | 50 | 59 |
| suite_7_6 | 4 | 5 | 50 | 50 | 50 | 10 | 50 | 54 |
| suite_8_12 | 7 | 13 | 50 | 50 | 50 | 9 | 50 | 77 |
| suite_8_8 | 1 | 2 | 50 | 50 | 50 | 1 | 50 | 114 (p90 3,389) |
| suite_9_6 | 0 | 0 | 33 | 40 | 40 | 2 | 37 | 888 (p90 112,640) |

What this means:

- **The dead-state check is a cliff, not a step.** Without one (01, 02),
  nothing above 7x7 is solvable within budget at any K tried (grid of
  6-9 x 4-12). So the beginner rungs are separated only by 6x6 and
  suite_7_10, which is exactly what the low weights are for.
- **With one, 6x6 and 7x7 are almost free**: a median of about one expansion
  per cell. They still split rungs 03-05 on expansions, but the times are
  1-5 ms, so the time ranking among strong entries there is noise.
- **8x8 K=8 and 9x9 K=6 are the real discriminators** for strong entries
  (heavy tails, timeouts on 9x9). suite_9_6 (weight 6) was added for this
  reason; without it every strong entry scored the maximum points.

## Ladder: board-by-board win rate of each rung over the one below

W / L / T over 350 boards. A win means it solved a board the other didn't,
or needed fewer expansions. T means equal (mostly: both failed, or both
found the path immediately).

| Pair | Expansions | Win rate | Backtracks | Time (parallel) | Time, committed only |
| --- | ---: | ---: | ---: | ---: | ---: |
| 02 bfs vs 01 manhattan | 155 / 3 / 192 | 98% | 98% | 82% | 84% |
| 03 safe vs 02 bfs | 333 / 0 / 17 | 100% | 100% | 99% | 100% |
| 04 warnsdorff vs 03 safe | 266 / 62 / 22 | 81% | 83% | 72% | 70% |
| 05 forced vs 04 warnsdorff | 166 / 0 / 184 | 100% | 100% | 48% | 46% |

How many boards do you need to *detect* the difference (sign test,
80% power, p < 0.05)?

- 02 vs 01 and 03 vs 02: 6-11 boards in any suite where they don't both
  fail. 10 boards per suite is enough.
- 04 vs 03: 10-49 boards per suite (49 on suite_8_8). One 10-board suite can
  flip: it did in 6 of 35 groups. Over all 70 committed boards it's
  reliable (54 / 14, p = 1e-6). So trust the overall ranking, not each
  per-suite table.
- 05 vs 04: 10-28 boards on expansions, but it is never worse. On time it
  can't be detected at any board count, because the effect (median 4% fewer
  expansions where it differs) is the same size as its extra cost.

Backtracks now differ meaningfully: they track expansions almost exactly
(same win rates), and "cells undone" in the arena shows how deep each
retreat goes: about 2-3 cells per backtrack for 04/05 against 3.5-5 for
01-03.

## What changed because of this

- **Old 03 ("commit": more cells filled is better) was removed as a rung.**
  It lost to plain BFS on 63% of boards, and on top of the dead-state check
  it was a coin flip (52%). It only helps together with the fewest-exits
  rule, so it now lives inside 04.
- **New ladder**: 01 manhattan, 02 BFS, 03 BFS + dead-state check, 04 +
  commit + fewest exits (weight raised so exits outrank distance:
  79% to 82%), 05 + forced-move gate.
- **Added suite_9_6** (weight 6) for headroom.
- **Helpers `free_degree`, `unvisited_neighbours`, `forced_moves`** now use
  the board's bitmask directly (faster; same results, self-check passes).
- **Arena**: a board that hits the time limit no longer trips the
  determinism check, and unsolved boards aren't re-timed with `--runs`.

## Caveats

- Times in the stability study come from parallel runs. Use them for
  agreement rates only, not for absolute numbers.
- "Both failed" ties hide the difference between 01 and 02 on big boards.
  That's by design: neither should score there.
- The 04 vs 03 gap is real overall but noisy per suite (Warnsdorff's rule
  misleads on about 1 board in 5). Expect strong entries to swap places
  within a single suite.
- If the official ranking is time-based, improvements smaller than about 10%
  in expansions won't reliably show up. Consider reporting expansions
  alongside time, or weighting the hard suites heavily (as now).
