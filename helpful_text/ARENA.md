# Arena: test submissions against each other locally

```bash
python3 cli.py arena                                   # everything
python3 cli.py arena --suites suite_6_4,suite_8_8      # some suites
python3 cli.py arena --submissions submission_04,submission_05 --boards board_06
python3 cli.py arena --runs 3                          # median of 3 timed runs per board
python3 cli.py arena --time-limit 20                   # per-board budget (default from config/engine.json)
```

Only submissions that pass the contract are run; rejected ones are printed
with the reason.

## Output (`arena/output/`)

| File | Content |
| --- | --- |
| `results.csv` | one row per suite x board x submission |
| `rankings.md` | overall weighted ranking + one table per suite |
| `rankings.json` | same, machine readable |

It also prints the ranking table after each suite finishes, and refreshes the
path replays in `submissions/<id>/logs/` (`<id>__<suite>__<board>__path.jsonl`)
for the visualiser. A full run deletes that submission's old path replays first,
so nothing stale remains.

### `results.csv` columns

| Column | Meaning |
| --- | --- |
| `suite`, `n`, `k`, `board` | which board |
| `submission`, `name` | who |
| `solved`, `status` | `solved` / `time_limit` / `expansion_limit` / `exhausted` |
| `time_ms` | search time (median over `--runs`) |
| `expansions`, `backtracks`, `backtrack_cells`, `generated`, `dead_ends`, `tiebreaks` | see GAME_AND_ENGINE.md |
| `snake_ms`, `snake_feedback_ms` (+ `_solved`) | baseline solvers on the same board, for scale |

## How ranking works

- **Per suite:** more boards solved first; then lower total time, where an
  unsolved board counts as 2 x the time limit (PAR-2, so giving up never pays).
- **Overall:** points = sum over suites of (suite weight x boards solved);
  ties broken by weighted PAR-2 time. Weights are in `testcases/suites.json`.

Timings on a laptop are noisy. Use `--runs 3` before trusting small gaps.
The official timed ranking is done on the Mac mini (`ranking/`, see README).

## Stability study (`--stability`)

```bash
python3 cli.py arena --stability                       # committed + 40 extra boards per suite (~5 min)
python3 cli.py arena --stability --extra 20 --submissions submission_04,submission_06
```

Answers "is A really better than B, or did it get lucky with these boards?".
It runs every submission and both baselines on the committed boards **plus**
fresh boards from new seeds (same N, K and walls; generated in memory, never
saved as suites), in parallel. `arena/output/stability.md` then reports, per
suite: difficulty (solve rate, median/p90/max expansions), how often each
submission beats the one listed before it board by board (with a sign test
and how many boards you'd need to tell them apart), whether the winner holds
in every group of 10 boards, and whether time agrees with expansions.

Pass `--submissions` in the order you want compared (each against the one
before it). Times in this mode are indicative only (parallel runs); use the
normal arena for timings. Findings for the sample ladder:
[EVALUATION.md](EVALUATION.md).

## Stability study (`--stability`)

```bash
python3 cli.py arena --stability                       # committed + 40 extra boards per suite (~5 min)
python3 cli.py arena --stability --extra 20 --submissions submission_04,submission_06
```

Asks "is the newer submission better on almost every board, or did it get
lucky with these 10?". It adds fresh boards per suite (same N, K and walls,
new seeds, never written to `testcases/`), runs all submissions and both
baselines in parallel, and writes `arena/output/stability.md` and
`stability.csv`: difficulty per suite, board-by-board win rates for each
adjacent pair with a sign test, and whether the winner holds on every group
of 10 boards. Results and how to read them: `helpful_text/EVALUATION.md`.
