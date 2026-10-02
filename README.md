# Zip AI Search Competition

Best-**score** search on the Zip puzzle: orthogonal moves, numbered checkpoints in
order, fill every cell once, optional walls. Python 3.10+, stdlib only.

Each team is a folder `submissions/submission_NN/` with **one** `Score` class and
**one** `TieBreaker` class. All outputs for that team (scores, replays, eval logs)
stay in that folder. Shared infrastructure lives elsewhere and only **reads**
those folders.

## What lives where

| Path | Role |
| --- | --- |
| `cli.py` | Single entry point for generate, run, rank, record, visualise, calibrate, summarize |
| `config/engine.json` | Default expansion/time limits |
| `helpers/` | Small scoring primitives (`manhattan`, `bfs_distance`, …) — not full policies |
| `zipcomp/` | Game rules, generator, baselines, **best-score engine**, eval, replay recorder |
| `testcases/config.json` + `generate.py` | Factory settings; `cli.py generate` writes `testcases/set_NN/` |
| `testcases/set_NN/` | `boards.json` (puzzles + hidden solutions), `baselines.json`, `meta.json` |
| `submissions/submission_NN/` | `search.py`, `tiebreaker.py`, `results.csv`, `logs/*.jsonl` replays, `logs/eval_*.json` |
| `ranking/pre_event/` | Mac mini all-day calibration → `ranking/pre_event/output/` |
| `ranking/during_event/` | In-event timing robot (`timing.txt`, `config.json`) → `ranking/during_event/output/` |
| `ranking/post_event/` | Interleaved final rank → `ranking/post_event/output/` |
| `ranking/summarize.py` | Reads every submission’s `results.csv` → `ranking/output/SUMMARY.md` |
| `visualiser/` | Local UI; lists submissions and streams replays from `submissions/*/logs/` only |
| `schedule_manager/` | **Placeholder** for final-day orchestration (see its README) |
| `FUTURE_TASKS.md` | Autograding, backtrack-based ranking, heuristic ideas |

Optional wrapper: `record_match.py` (same as `cli.py record`).

## How search works

The engine in `zipcomp/engine.py` runs a best-first search:

1. Pop the node with the **highest** `Score.score(node, board)`.
2. Among equal scores, pop the **greater** `TieBreaker.key(node, board)` (default: greater row `i`, then column `j`).
3. Deduplicate on `(visited_bitmask, head_cell)`.
4. Count expansions, backtracks, tie-break events.

**Score is per-node**, not accumulated along the path. Use large positive/negative
values, checkpoint bonuses, and if/else. Optionally define **`prune(node, board) -> bool`**
on the same `Score` class: return `True` to drop a successor before it enters the
frontier (counted in `stats["pruned"]`). Use prune for hard dead-end cuts; use low
scores when you still want the node ranked on the heap.

## Commands

```bash
python3 cli.py generate                    # next testcases/set_NN from testcases/config.json
python3 cli.py run submission_01 --set set_01
python3 cli.py run submission_01 --set set_01 --boards board_01,board_02 --runs 2
python3 cli.py record submission_01 board_01 --set set_01   # replay → submissions/.../logs/
python3 cli.py summarize --set set_01        # ranking/output/SUMMARY.md
python3 cli.py rank --set set_01 --mode in-event
python3 cli.py rank --set set_01 --mode post-event
python3 cli.py visualise                   # http://localhost:8000
python3 cli.py calibrate --set set_01 --hours 8
python3 cli.py list
```

### Typical flows

**Offline eval (development):** `run` → updates `submissions/<id>/results.csv` and `logs/eval_<set>.json` → `summarize`.

**Replay for one match:** `record` → JSONL under `submissions/<id>/logs/` → open `visualise`, pick submission + file, Stream.

**Event day:** paste calibration into `ranking/during_event/config.json`, then `rank --mode in-event`. After deadline, `rank --mode post-event`. Aggregate with `summarize`.

**Tomorrow on the Mac mini (pre-event):**

```bash
caffeinate -i -d python3 cli.py calibrate --set set_01 --hours 8
```

Send back `ranking/pre_event/output/`; set `bref_seconds` and `stability_threshold` in `ranking/during_event/config.json`.

## Submission contract

```python
# submissions/submission_NN/search.py
from helpers import next_manhattan

class Score:
    name = "my_team"
    def score(self, node, board):
        return -next_manhattan(node, board)   # higher → expanded sooner
    # optional:
    # def prune(self, node, board):
    #     return False
```

```python
# submissions/submission_NN/tiebreaker.py
class TieBreaker:
    name = "greater_i_then_j"
    def key(self, node, board):
        i, j = board.rc(node.head)
        return (i, j)
```

See sample folders `submission_01` … `submission_05` and `helpers/__init__.py` for available primitives.

## Testcase factory

Edit `testcases/config.json` (`n_cases`, `board_size`, `checkpoints` as `[lo, hi]`, optional `walls`, `seed`). Each `set_NN` is self-contained; baseline snake times are cached in `baselines.json` inside the set.

## Ranking layers

1. **Summary (`summarize`)** — quick table from stored `results.csv`; sorts by solve count, then backtracks, then time (provisional).
2. **In-event (`rank --mode in-event`)** — probe blocks B1/S/B2 per `ranking/during_event/timing.txt`; may normalize times once calibration is set.
3. **Post-event (`rank --mode post-event`)** — interleaved runs to cancel order bias.

Final-day **scheduling** (heats, what to run when) is intentionally **not** implemented yet; use `schedule_manager/README.md` as the handoff target.

## Sample submissions

| Folder | Idea |
| --- | --- |
| `submission_01` | −Manhattan to next checkpoint |
| `submission_02` | + γ=0.5 discounted later checkpoints |
| `submission_03` | next-Manhattan + low remaining-degree bonus |
| `submission_04` | large penalty if leftovers disconnect or dead-end cells appear |
| `submission_05` | BFS to next label + pocket penalty (chain-first) |
| `submission_06` | safe gates + BFS/Manhattan + toward-next tie-break |
| `submission_07` | fail-fast BFS chaser: path/deviation, checkpoint jackpots, wall/cavity pockets |

## License

Generator adapted from zip-puzzle-game — see `THIRD_PARTY_NOTICES.md`.

## Roadmap

See `FUTURE_TASKS.md` (autograding, submission checks, backtrack-first ranking, heuristic classes).
