# Evaluation: difficulty, diversity, and what's reliably better

Reproduce: `python3 cli.py arena --stability --extra 10 --max-expansions 200000 --time-limit 120`
(report in `arena/output/stability.md`, rows in `stability.csv`). Numbers
below: 11 suites x 20 boards (10 committed + 10 from fresh seeds) = 220
boards, a board counts as solved within 200k expansions, 120 s safety clock.
Times in that study come from parallel runs (indicative only); the
leaderboard timings are sequential and interleaved ([LEVELS.md](LEVELS.md)).

## Verdict

- **Difficulty is graded from 6x6 to 10x10.** Beginner suites separate
  entries without a dead-state check, the 7x7/8x8 "guard" suites need one,
  9x9 needs a strong move order, and no sample solves every 10x10 board.
  The locked levels sit in that 10x10 headroom.
- **The big steps are reliable board by board** (exact sign test over 220
  boards; W / L / T = boards the newer one wins / loses / ties):

| Step | Expansions W / L / T | Win rate | Time win rate |
| --- | ---: | ---: | ---: |
| 02 BFS vs 01 Manhattan | 65 / 0 / 155 | 100% | 88% |
| 05 safe walker vs 02 BFS (dead-state check) | 185 / 0 / 35 | 100% | 100% |
| 11 Warnsdorff vs 05 safe walker | 165 / 39 / 16 | 81% | 75% |
| 14 forced moves vs 11 Warnsdorff | 119 / 0 / 101 | 100% | 53% |
| 15 full gates vs 14 forced moves | 166 / 0 / 54 | 100% | **17%** |

  (Ties are mostly boards both fail, or both solve with the same search.)
- **Exact lost-state tests are free in expansions but not in time.** 07 vs
  05 and 15 vs 14 never need more expansions, but each extra flood fill
  slows every state. Levels reward the expansions; the within-level time
  ratio charges for the overhead. That trade-off is the heart of the
  competition.
- **Diversity is real, not just weight tweaks.** Specialists trade wins
  instead of dominating each other: 12 (edges) vs 11 is 78 / 84, 13
  (corridors) vs 11 is 85 / 103, 16 (kitchen sink) vs 15 is 76 / 106 on
  expansions. Yet 16 solves the most hard boards overall, and 10 and 13 are
  near the top on suite_10_6.

## Difficulty: boards solved (of 20) within 200k expansions

| Suite | 01 | 02 | 03 | 04 | 05 | 07 | 10 | 11 | 13 | 14 | 15 | 16 | snake_fb |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6_8 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| 6_4 | 15 | 19 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| 7_10 | 15 | 19 | 20 | 19 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| 7_6 | 2 | 2 | 3 | 8 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| 8_12 | 2 | 5 | 7 | 11 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| 8_8 | 0 | 0 | 0 | 4 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |
| 9_9 | 0 | 0 | 0 | 1 | 17 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 14 |
| 9_6 | 0 | 0 | 0 | 0 | 16 | 16 | 17 | 17 | 19 | 17 | 17 | 20 | 16 |
| 10_12 | 0 | 0 | 0 | 0 | 12 | 12 | 15 | 15 | 16 | 15 | 17 | 18 | 7 |
| 10_8 | 0 | 0 | 0 | 0 | 9 | 11 | 15 | 14 | 16 | 14 | 15 | 16 | 10 |
| 10_6 | 0 | 0 | 0 | 0 | 11 | 11 | 17 | 16 | 18 | 16 | 16 | 18 | 12 |

Solve rates at a fixed generous cap are coarse. The levels use tighter caps
per suite, which separate much more (for example, every dead-state entry
solves all of 9_9 at 200k, but only the Warnsdorff family does it within
30k).

## Is a level threshold stable across board sets?

Levels are decided on the committed boards, which are fixed, and search is
deterministic, so a submission's level never changes between runs or
machines. To check that the thresholds aren't tuned to those particular
boards, the same levels were applied to the 10 fresh boards per suite:

| Board set | 01 | 02 | 03 | 04 | 05-10 | 11 | 12 | 13 | 14 | 15 | 16 | snake_fb |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| committed | 0 | 1 | 1 | 1 | 2 | 3 | 3 | 2 | 3 | 3 | 3 | 2 |
| fresh | 0 | **0** | 1 | 1 | 2 | 3 | **2** | 2 | 3 | 3 | 3 | 2 |

14 of 16 agree. The two borderline entries: 02 fails one fresh 6_4 board
even at 200k, and 12 needs 86k on one fresh 9_9 board (cap 30k). Level 2
was first drafted with 5k caps, but on fresh boards one 8_12 board needs
18k-23k for the plain dead-state entries, so the caps were raised to 30k
(nothing without a dead-state check solves 7_6 even at 200k, so that loses
no separation). The 9_6 part of level 3 is a count (5 of 10), not "all".

## Earlier findings that still hold

- A chessboard-colour parity count can never fail along the search (each
  step changes colour), so it is not a useful check.
- "More cells filled is better" on its own is a coin flip; it pays off only
  together with Warnsdorff's rule (11).
- Time agrees with expansions only when the search effort differs by about
  2x or more. Smaller expansion gains are eaten by the per-state cost of
  the extra measurements.

## Caveats

- 10 committed boards per suite: a level requirement of "all 10" is decided
  by the hardest board. Hard suites therefore use `min_solved`.
- The time numbers in this file are from parallel runs. Use
  `cli.py leaderboard` for real ratios.
- The locked thresholds are "beyond the best sample", not proven
  impossible for a cost function.
