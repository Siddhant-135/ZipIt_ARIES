# Future tasks

## Autograding

- Static check: each folder has exactly `search.py` (`Score`) and `tiebreaker.py` (`TieBreaker`); no extra imports beyond `helpers` and stdlib.
- Sandboxed run: subprocess with timeout, memory cap, and import hook blocking `os`/`subprocess` if needed for an open event.
- Smoke test: solve 1–2 tiny boards (3×3) before accepting a upload.
- Determinism check: two runs on the same board must match expansion counts (already enforced in `zipcomp/eval.py`).

## Submission verification

- Validate scores are finite numbers; reject NaN/inf.
- Optional AST pass: flag obvious infinite loops outside the engine, forbidden modules.
- Tie-breaker keys must be comparable tuples of numbers/strings.
- Version pin: record Python version and `config/engine.json` hash in `results.csv` metadata.

## Ranking: backtracks-first agent

Today the summary table sorts by solved count, then backtracks, then time; in-event rank still uses **wall time** (with probe normalization). A planned shift:

- Primary metric: **total backtracks** (or median per board) among submissions that solve the full set.
- Secondary: expansions, tie-break usage, then time as a tie-break only.
- Requires a separate `ranking/during_event/config.json` mode and post-event interleaving report for backtrack variance.

## Heuristic design space (for participants, not helpers)

Ideas the engine already supports via **per-node score** (no dedicated hooks yet):

| Class | Idea |
| --- | --- |
| **Sequential / checkpoint** | Large bonus when `node.head` is the next checkpoint; penalty for drifting away in Manhattan or BFS distance. |
| **Warnsdorff / degree** | Reward low `free_degree` on the head or penalize moves that create degree-1 traps among unvisited cells. |
| **Connectivity** | Huge negative score if unvisited cells split into multiple components (already in sample `submission_04`). |
| **Lookahead** | Discounted sum of distances to future checkpoints (sample `submission_02`, γ=0.5). |
| **Pruning via score** | No `prune()` hook — use a score floor so dead branches sink in the heap; optional future **hard prune** API if scores are abused for side effects. |
| **Tie-break as policy** | Different `TieBreaker.key` shapes search order without changing score (demonstrated with greater vs smaller `i,j`). |
| **Retroactive preference** | Because score is per-node, not path-sum, you can encode “prefer states that already hit checkpoint k” via `node.next_cp` and depth. |

Possible engine extensions later: optional `prune(node, board) -> bool`, beam width cap, expansion budget per checkpoint segment, or a **backtrack-minimizing** secondary objective in the heap.
