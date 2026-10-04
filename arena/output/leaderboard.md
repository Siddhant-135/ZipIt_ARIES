# Leaderboard

Generated 2026-10-04 00:00:32. A board counts as solved only within the level's expansion cap. Ranked by highest level cleared, then **time ratio** on that level's boards = geometric mean of (submission time / snake_feedback time), median of 3 interleaved runs. **Lower ratio is better.** Expansions / backtracks are totals on the scored level's boards (diagnostics only).

| Rank | Submission | Name | Level | Time ratio | Next level | Expansions | Backtracks | us/exp | Review |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | submission_12 | edge_warnsdorff | 3 | 0.126 | 28/40 | 340486 | 151771 | 103.4 |  |
| 2 | submission_14 | forced_warnsdorff | 3 | 0.205 | 30/40 | 351358 | 152445 | 85.0 |  |
| 3 | submission_11 | warnsdorff_walker | 3 | 0.209 | 30/40 | 367833 | 167429 | 83.6 |  |
| 4 | submission_15 | full_gate_warnsdorff | 3 | 0.283 | 33/40 | 252604 | 71091 | 173.6 |  |
| 5 | submission_16 | kitchen_sink | 3 | 0.701 | 34/40 | 340970 | 89210 | 201.1 |  |
| 6 | submission_10 | pocket_filler | 2 | 0.850 | 24/30 | 7219 | 2021 | 62.4 |  |
| 7 | submission_13 | corridor_warnsdorff | 2 | 1.194 | 23/30 | 6540 | 1777 | 82.7 |  |
| 8 | submission_06 | segment_guard | 2 | 1.300 | 16/30 | 8722 | 2360 | 79.3 |  |
| 9 | submission_08 | pacer | 2 | 1.360 | 20/30 | 12624 | 3465 | 63.4 |  |
| 10 | submission_05 | safe_walker | 2 | 1.363 | 18/30 | 11785 | 3445 | 62.7 |  |
| 11 | submission_09 | body_hugger | 2 | 1.658 | 21/30 | 13113 | 3687 | 64.5 |  |
| 12 | submission_07 | chokepoint_guard | 2 | 1.785 | 21/30 | 8068 | 1955 | 105.8 |  |
| 13 | submission_04 | border_sweeper | 1 | 25.197 | 12/30 | 212232 | 52240 | 16.4 |  |
| 14 | submission_02 | bfs_walker | 1 | 29.637 | 6/30 | 356633 | 88578 | 7.0 |  |
| 15 | submission_03 | lookahead_walker | 1 | 36.074 | 7/30 | 338424 | 83734 | 8.8 |  |
| 16 | submission_01 | manhattan_starter | 0 | - | 17/20 | 757089 | 306333 | 3.6 |  |

## Levels

| Level | Status | Name | Requirements (suite: max expansions per board) | Cleared by |
| ---: | --- | --- | --- | --- |
| 1 | open | Walker | suite_6_8: 50000, suite_6_4: 150000 | 12, 14, 11, 15, 16, 10, 13, 06, 08, 05, 09, 07, 04, 02, 03 |
| 2 | open | Guard | suite_7_10: 30000, suite_7_6: 30000, suite_8_12: 30000 | 12, 14, 11, 15, 16, 10, 13, 06, 08, 05, 09, 07 |
| 3 | open | Navigator | suite_8_8: 45000, suite_9_9: 30000, suite_9_6: 20000 | 12, 14, 11, 15, 16 |
| 4 | locked | Pathfinder | suite_9_6: 100000, suite_10_12: 100000, suite_10_8: 100000, suite_10_6: 100000 | nobody |
| 5 | locked | Oracle | suite_10_12: 20000, suite_10_8: 20000, suite_10_6: 20000 | nobody |
| 6 | locked | Perfect | suite_6_8: 144, suite_6_4: 144, suite_7_10: 196, suite_7_6: 196, suite_8_12: 256, suite_8_8: 256, suite_9_9: 324, suite_9_6: 324, suite_10_12: 400, suite_10_8: 400, suite_10_6: 400 | nobody |

