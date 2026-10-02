# Zip AI Search Competition

Best Cost Search backend for the Zip puzzle (7x7 grid, 8 checkpoints, optional walls).
Participants upload a `Search` class (and optionally a `TieBreaker` class); the engine
plugs them into a best-first search and reports metrics. Python 3.10+, stdlib only.

```
python3 generate_tests.py                                   # testcases/boards.json (20 boards, fixed seeds)
python3 benchmark.py submissions/example_search.py          # 5 runs/board -> results/<name>.json
python3 benchmark.py my.py --tiebreaker tiebreakers/greater_ij.py --runs 5
python3 record_match.py submissions/example_search.py board_05   # replays/<algo>__<board>.jsonl
python3 server.py                                           # http://localhost:8000
```

## Submission contract

```python
class Search:
    name = "team_alpha"
    def cost(self, node, board): ...      # required; lower cost is expanded first
    def prune(self, node, board): ...     # optional; return True to discard the node

class TieBreaker:                         # separate file
    name = "greater_i_then_j"
    def key(self, node, board): ...       # among equal costs, GREATER key is expanded first
```

See `submissions/example_search.py` for the `node` / `board` helpers available.

## Metrics

| metric | meaning |
|---|---|
| time mean / var / std | wall time of the search over `--runs` runs (sample variance) |
| expansions | nodes popped from the frontier and expanded |
| backtracks | expansions whose node is not a child of the previous expansion |
| tiebreaks | pops where the best cost was shared, so the tie-breaker decided |
| tiebreak_fifo | ties the tie-breaker could not split either (insertion order used) |
| speed_vs_snake | `t_snake / t_submission` (plain backtracking DFS) |
| speed_vs_snake_feedback | `t_snake_feedback / t_submission` (Warnsdorff ordering + connectivity / dead-cell pruning) |

A `>` on a ratio means the baseline hit its 2M-expansion cap, so the ratio is a lower bound.
Baseline timings are cached in `results/_baselines.json`; pass `--fresh-baselines` to re-time.

## Replay format

`replays/*.jsonl`, one JSON event per line: a `header` (board, algorithm, tie-breaker), one
`expand` event per expansion `{e, p, c, f, tie, bt}` (expansion id, parent id, cell entered,
cost, tie flag, backtrack flag), and an `end` event with the solution and stats. The tree is
stored as parent pointers, so each step is O(1) on disk and in the viewer; the snake at any
frame is rebuilt by walking `p` back to the root. The server streams the file over
Server-Sent Events (`/api/replay/stream`).

Uploaded code runs in a subprocess with a timeout. This is not a security sandbox; run the
server inside a container for a public event.
